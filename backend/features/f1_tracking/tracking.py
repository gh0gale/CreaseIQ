"""F1 — tracking and preferences.

Validated persona preferences, the preset personas, and the persona as seen by one replay match at the cursor: who is
tracked, each tracked player's live involvement and how strongly a subject relates to the persona. Personas are
preference inputs only; nothing here selects or writes output text. The backend keeps no persona state: the browser
sends the preferences with every personalised request.

Entry points (in processing order):
  Preferences                         validated input contract (Pydantic) for every personalised request
  resolve(prefs, tl, st) -> UserContext   the persona against one match at the replay cursor
  UserContext.relevance(...)          direct / indirect / general / low relevance of a subject, with reasons
  recommend(db, prefs)                replay-eligible matches by actual participants (inferred XI) and teams
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from shared.catalogue import MATCH_COLUMNS, MATCH_FROM, _match_summary

PlayerId = Annotated[str, Field(pattern=r"^[0-9a-f]{8}$")]
TeamId = Annotated[str, Field(pattern=r"^[a-z0-9][a-z0-9-]{1,59}$")]
Interest = Literal["batting", "bowling", "matchups", "pressure", "team_performance", "historical_records",
                   "player_performance"]
Depth = Literal["simple", "balanced", "advanced"]
AlertMode = Literal["minimal", "balanced", "detailed", "silent"]
# F2 event types a persona can explicitly switch on or off (they override the alert mode, except Silent).
EventType = Literal["match_start", "innings_start", "innings_end", "result", "phase_change", "final_over",
                    "batter_arrival", "opening_over", "bowler_introduction", "bowler_return", "wicket",
                    "batting_milestone", "approaching_milestone", "bowling_milestone", "partnership", "big_over",
                    "wicket_over", "quota_complete", "substitution", "situation"]
RELEVANCE = ("low", "general", "indirect", "direct")
RECOMMENDATIONS = 10


class Preferences(BaseModel):
    """One persona's preferences. Defaults are the approved onboarding defaults: no follows, general intelligence,
    Balanced depth, important alerts, empty temporary watchlist."""
    model_config = ConfigDict(extra="forbid")

    persona_id: str = Field("custom", pattern=r"^[a-z0-9_-]{1,32}$")
    label: str = Field("Custom", min_length=1, max_length=40)
    players: list[PlayerId] = Field(default_factory=list, max_length=20)
    teams: list[TeamId] = Field(default_factory=list, max_length=10)
    watchlist: list[PlayerId] = Field(default_factory=list, max_length=22)   # temporary, for the requested match
    interests: list[Interest] = Field(default_factory=list, max_length=7)
    depth: Depth = "balanced"
    alerts: AlertMode = "balanced"
    event_alerts: dict[EventType, bool] = Field(default_factory=dict)

    @field_validator("players", "teams", "watchlist", "interests")
    @classmethod
    def _unique(cls, v: list) -> list:
        return list(dict.fromkeys(v))


BUMRAH, KOHLI, JADEJA = "462411b3", "ba607b88", "fe93fd9d"
# Fictional behavioural examples (showcase_requirements.md). They are inputs to the same engine as custom personas.
PRESETS: dict[str, Preferences] = {p.persona_id: p for p in (
    Preferences(persona_id="aarav", label="Aarav", players=[BUMRAH, KOHLI],
                interests=["pressure", "matchups", "bowling", "historical_records"], depth="advanced", alerts="detailed"),
    Preferences(persona_id="rajesh", label="Rajesh", teams=["mumbai-indians"], interests=["team_performance"],
                depth="simple", alerts="minimal"),
    Preferences(persona_id="neha", label="Neha", players=[JADEJA], interests=["batting", "player_performance"],
                depth="balanced", alerts="balanced"),
    Preferences(persona_id="neutral", label="Neutral"),
)}


@dataclass(frozen=True)
class UserContext:
    persona_id: str
    label: str
    depth: str
    alerts: str
    interests: frozenset[str]
    event_alerts: dict[str, bool]
    tracked: dict[str, dict]          # player_id -> {name, source, team_id, status}; only players revealed in this match
    teams: frozenset[str]             # followed teams that play in this match
    unmatched: dict[str, list[str]]   # follows that do not appear in this match (so far)
    watchlist_expired: bool
    team_names: dict[str, str]

    @property
    def neutral(self) -> bool:
        return not self.tracked and not self.teams

    def relevance(self, player_ids, team_ids, team_level: bool) -> tuple[str, list[str]]:
        """direct: a tracked player, or a followed team for a team-level subject; indirect: a player of a followed
        team, or the team of a tracked player; general / low are assigned by the caller's significance."""
        players = [p for p in player_ids if p in self.tracked]
        if players:
            return "direct", [f"{'On your watchlist' if self.tracked[p]['source'] == 'watchlist' else 'You follow'} "
                              f"{self.tracked[p]['name']}" for p in players]
        teams = [t for t in team_ids if t in self.teams]
        if teams:
            return ("direct" if team_level else "indirect"), [f"You follow {self.team_names.get(t, t)}" for t in teams]
        mates = {v["team_id"] for v in self.tracked.values()} & set(team_ids)
        if mates and team_level:
            return "indirect", [f"Involves the team of {v['name']}" for v in self.tracked.values() if v["team_id"] in mates][:2]
        return "low", []


def player_status(st, pid: str) -> str:
    """F1.1 involvement from the revealed state only (never from later deliveries)."""
    if st.status == "pre_match":
        return "awaiting_xi"
    r = st.roster.get(pid)
    if r is None:
        return "not_playing"
    if st.status == "complete":
        return "match_completed"
    i = st.cur
    if i is not None and not i.closed:
        b, bw = i.batters.get(pid), i.bowlers.get(pid)
        if pid == i.striker:
            return "on_strike"
        if pid in i.crease:
            return "batting"
        if pid == i.bowler:
            return "bowling"
        if b is not None and b.status == "out":
            return "dismissed"
        if bw is not None and bw.legal_balls >= st.cfg.bowler_quota_balls:
            return "quota_completed"
        if r["team_id"] == i.batting_team_id and b is None:
            return "yet_to_bat"
        if r["team_id"] == i.bowling_team_id:
            return "fielding"
    return "in_xi" if r.get("inferred_starter") else "substitute"


def resolve(prefs: Preferences, tl, st) -> UserContext:
    """The persona against one match at the cursor. Only players already revealed (inferred XI at the start event,
    substitutes when they appear) can be tracked; a follow that is not revealed is reported as unmatched."""
    m = tl.data.match
    in_match = {m["team1_id"], m["team2_id"]}
    sources = {p: "follow" for p in prefs.players} | {p: "watchlist" for p in prefs.watchlist if p not in prefs.players}
    tracked, unmatched = {}, []
    for pid, src in sources.items():
        r = st.roster.get(pid)
        if r is None:
            unmatched.append(pid)
            continue
        tracked[pid] = {"name": st.name(pid), "source": src, "team_id": r["team_id"], "status": player_status(st, pid)}
    complete = st.status == "complete"
    return UserContext(
        persona_id=prefs.persona_id, label=prefs.label, depth=prefs.depth, alerts=prefs.alerts,
        interests=frozenset(prefs.interests), event_alerts=dict(prefs.event_alerts), tracked=tracked,
        teams=frozenset(t for t in prefs.teams if t in in_match),
        unmatched={"players": unmatched, "teams": [t for t in prefs.teams if t not in in_match]},
        watchlist_expired=complete and bool(prefs.watchlist), team_names=dict(m["team_names"]))


def recommend(db, prefs: Preferences) -> dict:
    """Replay-eligible matches where followed players were in the inferred XI (recorded substitutes excluded, so no
    in-match substitution is revealed) or followed teams played; most follows first, then most recent."""
    players = list(dict.fromkeys([*prefs.players, *prefs.watchlist]))
    if not players and not prefs.teams:
        return {"items": [], "unmatched": {"players": [], "teams": []},
                "note": "No follows: any replay-eligible match suits neutral intelligence."}
    rows = db.query(f"""
        WITH xi AS (
            SELECT mp.match_id, list(mp.player_id ORDER BY mp.list_position) AS followed_players FROM match_players mp
            WHERE list_contains(?::VARCHAR[], mp.player_id) AND NOT EXISTS (
                SELECT 1 FROM replacements r WHERE r.match_id = mp.match_id AND r.replacement_type = 'match'
                  AND r.player_in_id = mp.player_id)
            GROUP BY mp.match_id)
        SELECT {MATCH_COLUMNS}, coalesce(xi.followed_players, []) AS followed_players,
               list_filter([m.team1_id, m.team2_id], lambda t: list_contains(?::VARCHAR[], t)) AS followed_teams
        {MATCH_FROM} LEFT JOIN xi ON xi.match_id = m.match_id
        WHERE m.replay_eligible AND (xi.match_id IS NOT NULL OR list_contains(?::VARCHAR[], m.team1_id)
                                     OR list_contains(?::VARCHAR[], m.team2_id))
        ORDER BY len(followed_players) + len(followed_teams) DESC, m.start_date DESC, m.match_id DESC
        LIMIT ?""", [players, prefs.teams, prefs.teams, prefs.teams, RECOMMENDATIONS])
    seen_p = {p for r in rows for p in r["followed_players"]}
    seen_t = {t for r in rows for t in r["followed_teams"]}
    items = [{**_match_summary(r), "reason": _reason(r)} for r in rows]
    return {"items": items, "unmatched": {"players": [p for p in players if p not in seen_p],
                                          "teams": [t for t in prefs.teams if t not in seen_t]},
            "note": "Ranked by followed players in the inferred XI and followed teams, then by date. Players and teams "
                    "listed as unmatched do not appear in the top recommendations."}


def _reason(r: dict) -> str:
    parts = []
    if r["followed_players"]:
        parts.append(f"{len(r['followed_players'])} followed player(s) in the inferred XI")
    if r["followed_teams"]:
        parts.append(f"followed team(s): {', '.join(r['followed_teams'])}")
    return "; ".join(parts)


def player_names(db, ids: list[str]) -> dict[str, str]:
    if not ids:
        return {}
    return {r["player_id"]: r["name"] for r in db.query("SELECT player_id, name FROM players WHERE list_contains(?, player_id)",
                                                         [sorted(set(ids))])}
