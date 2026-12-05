"""Replay service: loads one match's normalised data (cached), builds its event timeline, navigates positions and
renders the state view for the API.

The backend holds no replay sessions. A replay is a (match_id, position) pair kept by the browser; every request
recomputes the state for that position deterministically, so browsers and personas never interfere.
"""
from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from functools import lru_cache

from shared.cricket import conventions as cv
from shared.cricket.config import balls_to_overs_display
from shared.cricket.state import Event, MatchData, MatchState, build_events, replay

CACHE_MATCHES = 64
UNITS = ("event", "delivery", "over", "innings")

STANDARD_LIMITATIONS = (
    "Starting players are inferred from the source participant list minus recorded incoming replacements; "
    "Cricsheet holds no official playing-XI announcement.",
    "Playback timing is synthetic. Cricsheet records the order of deliveries, not when they were bowled.",
    "Totals are calculated from available Cricsheet ball-by-ball data.",
)


class ReplayUnavailable(Exception):
    """Match exists but is not supported for replay (reasons are not disclosed: they can imply the outcome)."""


@dataclass(frozen=True)
class Timeline:
    data: MatchData
    events: tuple[Event, ...]


class ReplayService:
    def __init__(self, db):  # shared.db.Database (anything with .query(sql, params) -> list[dict])
        self.db = db
        self.timeline = lru_cache(maxsize=CACHE_MATCHES)(self._load)

    # ---- loading -------------------------------------------------------------------------------------------------
    def _load(self, match_id: str, require_eligible: bool = True) -> Timeline | None:
        q = self.db.query
        rows = q("""SELECT m.*, t1.name AS team1_name, t2.name AS team2_name FROM matches m
                    JOIN teams t1 ON t1.team_id = m.team1_id JOIN teams t2 ON t2.team_id = m.team2_id
                    WHERE match_id = ?""", [match_id])
        if not rows:
            return None
        m = rows[0]
        if require_eligible and not m["replay_eligible"]:
            raise ReplayUnavailable(match_id)
        m["team_names"] = {m["team1_id"]: m["team1_name"], m["team2_id"]: m["team2_name"]}
        innings = q("SELECT * FROM innings WHERE match_id = ? AND NOT is_super_over ORDER BY innings_number", [match_id])
        deliveries: dict[int, list[dict]] = defaultdict(list)
        for d in q("SELECT * FROM deliveries WHERE match_id = ? ORDER BY innings_number, delivery_seq", [match_id]):
            deliveries[d["innings_number"]].append(d)
        dismissals: dict[tuple[int, int], list[dict]] = defaultdict(list)
        for w in q("SELECT * FROM dismissals WHERE match_id = ? ORDER BY innings_number, delivery_seq, wicket_index",
                   [match_id]):
            dismissals[(w["innings_number"], w["delivery_seq"])].append(w)
        replacements: dict[tuple[int, int], list[dict]] = defaultdict(list)
        for r in q("SELECT * FROM replacements WHERE match_id = ? ORDER BY innings_number, delivery_seq, seq", [match_id]):
            replacements[(r["innings_number"], r["delivery_seq"])].append(r)
        players = q("""SELECT a.*, p.name FROM player_appearances a JOIN players p USING (player_id)
                       WHERE a.match_id = ?""", [match_id])
        names = {r["player_id"]: r["name"] for r in q("""
            SELECT player_id, name FROM players WHERE player_id IN (
                SELECT player_id FROM match_players WHERE match_id = ?
                UNION SELECT unnest(fielder_ids) FROM dismissals WHERE match_id = ?
                UNION SELECT batter_id FROM deliveries WHERE match_id = ?
                UNION SELECT non_striker_id FROM deliveries WHERE match_id = ?
                UNION SELECT bowler_id FROM deliveries WHERE match_id = ?)""", [match_id] * 5)}
        outcome = (q("SELECT * FROM match_outcomes WHERE match_id = ?", [match_id]) or [{}])[0]
        limitations = list(STANDARD_LIMITATIONS)
        if m["has_miscounted_overs"]:
            limitations.append("This match contains umpire-miscounted overs; overs follow the recorded over boundaries "
                               "(Law 17.5), so some overs have more or fewer than six legal balls.")
        data = MatchData(m, innings, dict(deliveries), dict(dismissals), dict(replacements), players, names, outcome,
                         tuple(limitations))
        return Timeline(data, tuple(build_events(data)))

    def get(self, match_id: str) -> Timeline | None:
        return self.timeline(match_id)

    # ---- navigation ----------------------------------------------------------------------------------------------
    @staticmethod
    def _over_key(events: tuple[Event, ...], p: int) -> tuple[int, int]:
        """(innings, over_index) of the latest over-bearing event at or before p; (innings, -1) before any ball."""
        for ev in reversed(events[: p + 1]):
            if ev.over_index is not None:
                return ev.innings, ev.over_index
            if ev.kind in ("innings_start", "innings_end"):
                return ev.innings, -1 if ev.kind == "innings_start" else 10_000
        return 0, -1

    def step(self, tl: Timeline, position: int, unit: str, forward: bool, count: int = 1) -> int:
        """`count` applies to unit "event": fast playback may advance several recorded events in one update."""
        ev, last = tl.events, len(tl.events) - 1
        if unit == "event":
            return min(last, position + count) if forward else max(0, position - count)
        rng = range(position + 1, last + 1) if forward else range(position - 1, -1, -1)
        if unit == "delivery":
            return next((i for i in rng if ev[i].kind == "delivery"), last if forward else 0)
        if unit == "innings":
            return next((i for i in rng if ev[i].kind in ("innings_start", "end", "start")), last if forward else 0)
        # over: forward -> stage of the first ball of the next recorded over; back -> start of this/previous over
        if forward:
            cur = self._over_key(ev, position)
            return next((i for i in rng if ev[i].kind == "stage" and (ev[i].innings, ev[i].over_index) > cur
                         or ev[i].kind == "end"), last)
        starts = [i for i in range(position) if ev[i].kind == "stage" and (i == 0 or ev[i - 1].over_index != ev[i].over_index
                                                                         or ev[i - 1].innings != ev[i].innings)]
        return starts[-1] if starts else 0

    @staticmethod
    def seek_over(tl: Timeline, innings: int, over: int) -> int | None:
        """Position of the stage event of the first delivery of recorded over `over` (1-based) in `innings`."""
        return next((i for i, e in enumerate(tl.events)
                     if e.kind == "stage" and e.innings == innings and e.over_index == over - 1), None)

    # ---- state ---------------------------------------------------------------------------------------------------
    def state(self, tl: Timeline, position: int) -> dict:
        st = replay(tl.data, list(tl.events), position)
        return render(st, tl, position)


def _pref(st: MatchState, pid: str | None) -> dict | None:
    return None if pid is None else {"player_id": pid, "name": st.name(pid)}


def _team(st: MatchState, tid: str) -> dict:
    return {"team_id": tid, "name": st.data.match["team_names"].get(tid, tid)}


def _innings_view(st: MatchState, i) -> dict:
    bpo, cfg = st.bpo, st.cfg
    balls_remaining = max(0, i.max_legal_balls - i.legal_balls)
    runs_required = None if i.target_runs is None else max(0, i.target_runs - i.runs)
    phase = cfg.phase_for_over(max(i.current_over or 0, 0)) if not i.closed else None
    p = i.partnership
    return {
        "number": i.number,
        "batting_team": _team(st, i.batting_team_id),
        "bowling_team": _team(st, i.bowling_team_id),
        "runs": i.runs, "wickets": i.wickets, "legal_balls": i.legal_balls,
        "overs": balls_to_overs_display(i.legal_balls, bpo),
        "extras": dict(i.extras, total=sum(i.extras.values())),
        "max_legal_balls": i.max_legal_balls,
        "balls_remaining": balls_remaining,
        "wickets_remaining": max(0, 10 - i.wickets),
        "target_runs": i.target_runs,
        "runs_required": runs_required,
        "current_run_rate": cv.run_rate(i.runs, i.legal_balls, bpo),
        "required_run_rate": None if runs_required is None or i.closed else cv.run_rate(runs_required, balls_remaining, bpo),
        "phase": None if phase is None else {"key": phase.key, "label": phase.label},
        "closed": i.closed, "end_reason": i.end_reason,
        "striker": _pref(st, i.striker), "non_striker": _pref(st, i.non_striker),
        "crease": [_pref(st, x) for x in i.crease],
        "bowler": _pref(st, i.bowler),
        "previous_over_bowler": _pref(st, i.previous_over_bowler),
        "partnership": None if p is None or i.closed else {
            "batters": [_pref(st, x) for x in p["batters"]], "runs": p["runs"], "legal_balls": p["legal_balls"],
            "for_wicket": p["wicket"],
            "contributions": [{"player": _pref(st, k), "runs": v} for k, v in p["contributions"].items()]},
        "batting": [{
            "player": _pref(st, b.player_id), "position": b.position, "status": b.status,
            "runs": b.runs, "balls": b.balls, "fours": b.fours, "sixes": b.sixes, "dots": b.dots,
            "strike_rate": cv.strike_rate(b.runs, b.balls),
            "dismissal": None if b.dismissal is None else {
                "kind": b.dismissal["kind"], "text": st._dismissal_text(b.dismissal),
                "bowler": _pref(st, b.dismissal["bowler_id"])},
            "entry": {**b.entry, "overs": balls_to_overs_display(b.entry["legal_balls"], bpo)},
        } for b in sorted(i.batters.values(), key=lambda b: b.position)],
        "bowling": [{
            "player": _pref(st, w.player_id), "legal_balls": w.legal_balls,
            "overs": balls_to_overs_display(w.legal_balls, bpo), "overs_involved": len(w.overs),
            "runs": w.runs, "wickets": w.wickets, "dots": w.dots, "fours": w.fours, "sixes": w.sixes,
            "wides": w.wides, "noballs": w.noballs,
            "economy": cv.economy(w.runs, w.legal_balls, bpo),
            "average": cv.bowling_average(w.runs, w.wickets),
            "strike_rate": cv.bowling_strike_rate(w.legal_balls, w.wickets),
            "quota_legal_balls": cfg.bowler_quota_balls,
            "quota_remaining_legal_balls": max(0, cfg.bowler_quota_balls - w.legal_balls),
        } for w in sorted(i.bowlers.values(), key=lambda w: w.order)],
        "fall_of_wickets": [dict(f, player=_pref(st, f["player_id"])) for f in i.fall_of_wickets],
        "overs_summary": [dict(o, over=o["over_index"] + 1, bowler=_pref(st, o["bowler_id"]))
                          for o in sorted(i.overs.values(), key=lambda o: o["over_index"])],
        "phases": [dict(ph, run_rate=cv.run_rate(ph["runs"], ph["legal_balls"], bpo))
                   for ph in sorted(i.phases.values(), key=lambda ph: ("early", "middle", "death").index(ph["phase"]))],
        "recent": [dict(r, over=r["over_index"] + 1) for r in i.recent],
    }


def render(st: MatchState, tl: Timeline, position: int) -> dict:
    m, ev = st.data.match, tl.events[position]
    squads = defaultdict(list)
    for pid, r in st.roster.items():
        squads[r["team_id"]].append({"player": _pref(st, pid), "inferred_starter": r["inferred_starter"],
                                     "substitute": r["substitute"], "replaced": r["replaced"]})
    return {
        "match_id": m["match_id"], "position": position, "first_position": 0,
        "event": {"id": ev.id, "kind": ev.kind, "innings": ev.innings or None,
                  "over": None if ev.over_index is None else ev.over_index + 1},
        "status": st.status, "is_final": position == len(tl.events) - 1,
        "format": m["format"], "competition_id": m["competition_id"],
        "teams": [_team(st, m["team1_id"]), _team(st, m["team2_id"])],
        "toss": {"team": _team(st, m["toss_winner_team_id"]) if m["toss_winner_team_id"] else None,
                 "decision": m["toss_decision"]},
        "notes": [{"type": n["type"], "text": n["text"], "player_id": n.get("player_id")} for n in st.notes],
        "last_delivery": None if ev.kind != "delivery" else dict(
            st.last_delivery, batter=_pref(st, st.last_delivery["batter_id"]), bowler=_pref(st, st.last_delivery["bowler_id"]),
            over=st.last_delivery["over_index"] + 1),
        "innings": [_innings_view(st, i) for i in st.innings],
        "squads": [{"team": _team(st, tid), "players": sorted(ps, key=lambda p: p["player"]["name"])}
                   for tid, ps in sorted(squads.items())],
        "substitutions": [{"reason": s["reason"], "team": _team(st, s["team_id"]) if s["team_id"] else None,
                           "player_in": _pref(st, s["player_in"]), "player_out": _pref(st, s["player_out"]),
                           "text": s["text"]} for s in st.substitutions],
        "result": st.result,
        "limitations": list(st.data.limitations),
    }
