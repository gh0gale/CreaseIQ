"""Adaptive matching (I3). Builds a typed historical context from the backend replay state and, per analysis, an
ordered list of candidate (scope, params) pairs from most to least specific.

Hard constraints are never relaxed: the cutoff (replay match start date, matches ending strictly before), format,
metric data-quality eligibility, player identity (both players for a matchup) and exclusion of the replay match.
Flexible constraints (venue, era / opposition class, competition pooling where allowed, bands, entry position) are
relaxed in a fixed per-analysis order. Selection depends on sample tiers only, never on the values.
"""
from __future__ import annotations

import datetime as dt
from dataclasses import asdict, dataclass

from shared.cricket.state import replay
from shared.history import policy
from shared.history.metrics import METRICS
from shared.history.scope import Scope, era_of, is_full_member_match


@dataclass(frozen=True)
class HistoricalContext:
    match_id: str
    format: str
    competition: str
    cutoff: dt.date                 # replay match start date; history must have ended strictly before it
    venue_id: str | None
    era: str | None                 # IPL only
    opposition_class: str | None    # T20I only
    last_over: int                  # scheduled overs
    innings: int | None = None
    batting_team_id: str | None = None
    runs: int | None = None
    wickets: int | None = None
    legal_balls: int | None = None
    balls_remaining: int | None = None
    runs_required: int | None = None
    over: int | None = None         # 1-based current (or last staged) over
    checkpoint_over: int | None = None    # last fully completed recorded over (1-based) and the score at its end
    checkpoint_runs: int | None = None
    checkpoint_wickets: int | None = None
    phase: str | None = None
    striker_id: str | None = None
    striker_position: int | None = None
    bowler_id: str | None = None
    closed: bool = False

    def to_dict(self) -> dict:
        d = asdict(self)
        d["cutoff"] = self.cutoff.isoformat()
        return d


def build_context(tl, position: int) -> HistoricalContext:
    """Context at a replay position, from backend state only (the browser cannot supply cutoff or match facts)."""
    return context_from_state(tl, replay(tl.data, list(tl.events), position))


def context_from_state(tl, st) -> HistoricalContext:
    """Context from an already reduced MatchState (the intelligence trace reuses one reducer pass)."""
    m = tl.data.match
    start = m["start_date"]
    base = dict(match_id=m["match_id"], format=m["format"], competition=m["competition_id"], cutoff=start,
                venue_id=m["venue_id"], era=era_of(m["competition_id"], start),
                opposition_class=None if m["competition_id"] != "t20i" else
                ("fm_v_fm" if is_full_member_match(m["team1_id"], m["team2_id"], start) else "other"),
                last_over=m["scheduled_overs"])
    i = st.cur
    if i is None:
        return HistoricalContext(**base)
    bpo = m["balls_per_over"]
    over = None if i.current_over is None else i.current_over + 1
    done = [o for idx, o in sorted(i.overs.items()) if idx < (i.current_over or 0) or o["legal_balls"] >= bpo]
    striker = i.striker or (st.last_delivery or {}).get("batter_id")
    return HistoricalContext(
        **base, innings=i.number, batting_team_id=i.batting_team_id, runs=i.runs, wickets=i.wickets,
        legal_balls=i.legal_balls, balls_remaining=max(0, i.max_legal_balls - i.legal_balls),
        runs_required=None if i.target_runs is None else max(0, i.target_runs - i.runs),
        over=over, checkpoint_over=len(done) or None, checkpoint_runs=sum(o["runs"] for o in done),
        checkpoint_wickets=sum(o["wickets"] for o in done),
        phase=None if over is None else st.cfg.phase_for_over(over - 1).key,
        striker_id=striker, striker_position=i.batters[striker].position if striker in i.batters else None,
        bowler_id=i.bowler, closed=i.closed)


@dataclass(frozen=True)
class Candidate:
    label: str
    scope: Scope
    params: dict
    relaxed: tuple[str, ...]


def _scopes(ctx: HistoricalContext, exclude: tuple[str, ...], venue: bool, pooled: bool) -> list[tuple[str, Scope, tuple]]:
    """Scope ladder: [venue] -> era / opposition class -> competition -> [IPL + T20I pooled, individual metrics only]."""
    comp = (ctx.competition,)
    mk = lambda comps, **kw: Scope(ctx.format, comps, ctx.cutoff, ctx.match_id, exclude, **kw)  # noqa: E731
    name = ctx.competition.upper()
    out = []
    if venue and ctx.venue_id:
        out.append((f"{name} at this venue", mk(comp, venue_id=ctx.venue_id), ()))
    if ctx.era:
        era = "2023 onwards" if ctx.era == "2023+" else "before 2023"
        out.append((f"IPL {era}", mk(comp, era=ctx.era), ("venue",)))
    if ctx.opposition_class:
        cls = "between Full Members" if ctx.opposition_class == "fm_v_fm" else "not between two Full Members"
        out.append((f"T20Is {cls}", mk(comp, opposition_class=ctx.opposition_class), ("venue",)))
    out.append((f"All {name}", mk(comp), ("venue", "era / opposition class")))
    if pooled and ctx.format == "t20":
        out.append(("IPL + T20I combined", mk(("ipl", "t20i")), ("venue", "era / opposition class", "competition")))
    return out


def _ladder(ctx, metric_id: str, params: dict, venue: bool) -> list[Candidate]:
    m = METRICS[metric_id]
    p = m.validate(params)
    return [Candidate(label, scope, p, relaxed)
            for label, scope, relaxed in _scopes(ctx, m.exclude, venue, m.pooling == "t20_individual")]


ladder = _ladder  # public name used by the intelligence layer


def chase_ladder(ctx, runs_required: int, balls_remaining: int, wickets: int, phase: str | None) -> list[Candidate]:
    """Exact remaining balls first (narrow runs band), then the broadened band, which must also keep the required rate
    within chase_rate_pct of the current one and the same analytical phase (40 from 24 is not 50 from 12).
    No venue level: venue plus exact balls is too sparse to be useful."""
    b = policy.BANDS[ctx.format]
    base = {"runs_required": runs_required, "balls_remaining": balls_remaining,
            "wickets_in_hand": max(1, 10 - wickets), "wickets_band": b.wickets}
    exact = [c for c in _ladder(ctx, "chase.state", {**base, "runs_band": b.chase_exact_runs, "balls_band": 0},
                                venue=False)]
    broad = [Candidate(c.label + ", broadened band", c.scope, c.params, (*c.relaxed, "balls remaining band"))
             for c in _ladder(ctx, "chase.state", {**base, "runs_band": b.chase_runs, "balls_band": b.chase_balls,
                                                   "rate_band_pct": b.chase_rate_pct, "phase": phase}, venue=False)]
    exact = [Candidate(c.label + ", exact balls remaining", c.scope, c.params, c.relaxed) for c in exact]
    return exact + broad


def analyses(ctx: HistoricalContext) -> dict[str, tuple[str, str, list[Candidate]]]:
    """analysis key -> (title, metric id, ordered candidates). Only analyses the current state supports."""
    if ctx.innings is None or ctx.closed:
        return {}
    bands = policy.BANDS[ctx.format]
    out: dict[str, tuple[str, str, list[Candidate]]] = {}
    if ctx.striker_id and ctx.bowler_id:
        out["matchup"] = ("Striker v current bowler", "matchup",
                          _ladder(ctx, "matchup", {"batter": ctx.striker_id, "bowler": ctx.bowler_id}, venue=False))
    if ctx.striker_id and ctx.phase:
        out["striker_phase"] = ("Striker in this phase", "batting.phase",
                                _ladder(ctx, "batting.phase", {"player": ctx.striker_id, "phase": ctx.phase}, venue=True))
    if ctx.striker_id and ctx.striker_position:
        exact = _ladder(ctx, "batting.entry", {"player": ctx.striker_id, "position": ctx.striker_position}, venue=False)
        near = [Candidate(c.label + f", position {ctx.striker_position}±1", c.scope, {**c.params, "position_band": 1},
                          (*c.relaxed, "batting position ±1")) for c in exact]
        out["striker_entry"] = ("Striker at this batting position", "batting.entry",
                                [c for pair in zip(exact, near, strict=True) for c in pair])
    if ctx.bowler_id and ctx.phase:
        out["bowler_phase"] = ("Bowler in this phase", "bowling.phase",
                               _ladder(ctx, "bowling.phase", {"player": ctx.bowler_id, "phase": ctx.phase}, venue=True))
    if ctx.bowler_id and ctx.over:
        out["bowler_over"] = ("Bowler in this over number", "bowling.over",
                              _ladder(ctx, "bowling.over", {"player": ctx.bowler_id, "over": ctx.over}, venue=False))
        out["over_benchmark"] = ("All bowlers in this over number", "bowling.over",
                                 _ladder(ctx, "bowling.over", {"over": ctx.over, "innings": ctx.innings}, venue=True))
    if ctx.checkpoint_over:
        out["checkpoint"] = ("Team score at the last completed over", "team.checkpoint",
                             _ladder(ctx, "team.checkpoint", {"innings": ctx.innings, "over": ctx.checkpoint_over,
                                                              "score": ctx.checkpoint_runs}, venue=True))
    if ctx.innings == 1 and ctx.checkpoint_over and ctx.checkpoint_over < ctx.last_over:
        out["remaining_runs"] = ("Runs added after the last completed over (first innings)", "team.remaining_runs",
                                 _ladder(ctx, "team.remaining_runs", {"over": ctx.checkpoint_over,
                                                                      "wickets": ctx.checkpoint_wickets,
                                                                      "wickets_band": bands.checkpoint_wickets}, venue=True))
    if ctx.innings == 2 and ctx.runs_required and ctx.balls_remaining:
        out["chase"] = ("Comparable chase states", "chase.state",
                        chase_ladder(ctx, ctx.runs_required, ctx.balls_remaining, ctx.wickets, ctx.phase))
        if ctx.over == ctx.last_over and ctx.balls_remaining <= 6 and ctx.runs_required <= 60:
            fo = {"runs_required": ctx.runs_required, "balls_remaining": ctx.balls_remaining,
                  "runs_band": bands.final_over_runs, "last_over": ctx.last_over}
            out["final_over"] = ("Final over: defending side, comparable requirement", "final_over.defence",
                                 _ladder(ctx, "final_over.defence", fo, venue=True))
            if ctx.bowler_id:
                out["final_over_bowler"] = ("Final over: this bowler defending", "final_over.defence",
                                            _ladder(ctx, "final_over.defence", {**fo, "player": ctx.bowler_id,
                                                                                  "bowler_role": "first_qualifying"},
                                                    venue=False))
    return out


def select(tiers: list[str]) -> int | None:
    """First candidate at standard or stronger; else the first limited; else None (insufficient everywhere).
    Invalid candidates are never eligible."""
    for wanted in (("standard", "stronger"), ("limited",)):
        for i, t in enumerate(tiers):
            if t in wanted:
                return i
    return None
