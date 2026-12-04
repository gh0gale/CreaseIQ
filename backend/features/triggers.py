"""Trigger detection and lifecycle (M4.7) from one deterministic reducer pass.

The replay reducer is applied event by event up to the requested position. After every event, `observe` lists the
intelligence groups the revealed state supports, each with a coarse analytical context key. A group appears when its
trigger first holds, gets a new revision when its context key changes materially, and ends when it no longer holds.
Because the trace is a pure function of (timeline, position), direct seek and sequential playback give identical
groups, and seeking backwards drops everything derived from later positions. Nothing here queries history.
"""
from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field

from features.policy import FORMAT_POLICY
from shared.cricket import conventions as cv
from shared.cricket.state import MatchState
from shared.history.matching import HistoricalContext, context_from_state


@dataclass
class Group:
    key: str
    category: str
    innings: int | None
    ctx: tuple
    snapshot: dict
    why: str
    first_position: int
    trigger_position: int
    trigger_event: str
    revision: int = 1
    superseded: list[dict] = field(default_factory=list)
    ended_position: int | None = None
    end_status: str | None = None     # historical | completed


@dataclass(frozen=True)
class Obs:
    category: str
    innings: int | None
    ctx: tuple
    snap: Callable[[], dict]
    why: str


@dataclass
class Trace:
    state: MatchState
    context: HistoricalContext
    active: dict[str, Group]
    ended: list[Group]
    encounters: set[tuple[int, str, str]]
    revealed_seq: dict[int, int]


def _cum(i, upto_over: int) -> tuple[int, int, int]:
    """(runs, legal balls, wickets) over recorded overs with index < upto_over."""
    r = lb = w = 0
    for idx, o in i.overs.items():
        if idx < upto_over:
            r, lb, w = r + o["runs"], lb + o["legal_balls"], w + o["wickets"]
    return r, lb, w


def _rr(runs: int, balls: int) -> float | None:
    return cv.run_rate(runs, balls, 6)


def spell_of(overs: list[int], o: int) -> tuple[int, int]:
    """(first over index of the spell containing over o, spell number). A spell is a run of overs by one bowler with
    one over between consecutive overs (o, o+2, ...); any longer gap starts a new spell."""
    done = sorted(x for x in overs if x <= o)
    start, number = done[0], 1
    for prev, cur in zip(done, done[1:], strict=False):
        if cur - prev > 2:
            start, number = cur, number + 1
    return start, number


def _progression(i, ctx: HistoricalContext, fp) -> dict[str, Obs]:
    out: dict[str, Obs] = {}
    k, n, w = ctx.checkpoint_over, i.number, fp.window_overs
    if not k or k < 2 * w:
        return out
    r_now, b_now, w_now = _cum(i, k)
    r_win0, b_win0, w_win0 = _cum(i, k - w)
    win = dict(runs=r_now - r_win0, balls=b_now - b_win0, wickets=w_now - w_win0)
    before = dict(runs=r_win0, balls=b_win0, wickets=w_win0)
    win_rr, before_rr = _rr(win["runs"], win["balls"]), _rr(before["runs"], before["balls"])
    base = dict(checkpoint_over=k, window_overs=w, window=win, before=before, window_rr=win_rr, before_rr=before_rr,
                from_over=k - w + 1)
    if win_rr is not None and before_rr is not None:
        if win_rr - before_rr >= fp.rapid_delta_rpo:
            out[f"inn{n}:prog:rapid"] = Obs("match.progression.rapid_scoring", n, (k,), lambda: base, "over completed")
        elif before_rr - win_rr >= fp.restrict_delta_rpo:
            out[f"inn{n}:prog:restriction"] = Obs("match.progression.scoring_restriction", n, (k,), lambda: base,
                                                  "over completed")
    if win["wickets"] >= fp.wicket_cluster:
        out[f"inn{n}:prog:wickets"] = Obs("match.progression.wicket_cluster", n, (w_now,), lambda: base, "wicket")
    if n == 2 and i.target_runs is not None:
        need_now, need_then = i.target_runs - r_now, i.target_runs - r_win0
        left_now, left_then = i.max_legal_balls - b_now, i.max_legal_balls - b_win0
        rrr_now, rrr_then = _rr(need_now, left_now), _rr(need_then, left_then)
        if need_now > 0 and rrr_now is not None and rrr_then is not None and abs(rrr_now - rrr_then) >= fp.rrr_delta:
            snap = dict(base, rrr_now=rrr_now, rrr_then=rrr_then, need_now=need_now, need_then=need_then,
                        left_now=left_now, left_then=left_then)
            out[f"inn{n}:prog:rrr"] = Obs("match.progression.required_rate_change", n, (k,), lambda: snap,
                                          "over completed")
    return out


def observe(st: MatchState, ctx: HistoricalContext, encounters: set) -> dict[str, Obs]:
    """Groups supported by the revealed state, keyed by stable group identity."""
    fmt = st.data.match["format"]
    fp = FORMAT_POLICY[fmt]
    out: dict[str, Obs] = {}
    if st.status == "pre_match":
        out["match:preview"] = Obs("match.preview", None, (), dict, "match start")
        return out
    if st.status == "complete":
        out["match:complete"] = Obs("match.complete", None, (), dict, "match completed")
    i = st.cur
    if i is None:
        return out
    n = i.number
    if i.closed:
        out[f"inn{n}:complete"] = Obs("match.innings_complete", n, (), dict, "innings completed")
        return out
    if n == 2 and i.target_runs is not None:
        out["inn2:target"] = Obs("match.target", 2, (), dict, "innings start")
    if ctx.checkpoint_over:
        cp = dict(over=ctx.checkpoint_over, runs=ctx.checkpoint_runs, wickets=ctx.checkpoint_wickets)
        out[f"inn{n}:checkpoint"] = Obs("match.checkpoint", n, (ctx.checkpoint_over,), lambda: cp, "over completed")
        if n == 1 and ctx.checkpoint_over < ctx.last_over:
            out["inn1:outlook"] = Obs("match.first_innings_outlook", 1, (ctx.checkpoint_over,), lambda: cp, "over completed")
    if i.legal_balls > 0 or i.current_over is not None:
        exhausted = sum(b.legal_balls >= st.cfg.bowler_quota_balls for b in i.bowlers.values())
        out[f"inn{n}:resources"] = Obs("match.resources", n, (i.wickets, exhausted), dict,
                                       "resource change")
    if ctx.phase:
        prev = {k: dict(v) for k, v in i.phases.items()}
        out[f"inn{n}:phase"] = Obs("match.phase", n, (ctx.phase,), lambda: dict(phase=ctx.phase, phases=prev),
                                   "phase transition")
    if n == 2 and ctx.runs_required and ctx.balls_remaining:
        snap = dict(runs_required=ctx.runs_required, balls_remaining=ctx.balls_remaining, wickets=ctx.wickets,
                    phase=ctx.phase, over=ctx.over, legal_balls=ctx.legal_balls,
                    rrr=_rr(ctx.runs_required, ctx.balls_remaining))
        out["inn2:chase"] = Obs("match.chase", 2, (ctx.checkpoint_over, ctx.wickets), lambda: snap,
                                "over completed or wicket")
        if ctx.over == ctx.last_over and ctx.balls_remaining <= st.bpo and ctx.runs_required <= 60:
            out["inn2:final_over"] = Obs("match.final_over", 2, (ctx.legal_balls,), lambda: snap, "final over delivery")
    out.update(_progression(i, ctx, fp))
    p = i.partnership
    if p and p["runs"] >= fp.partnership_first:
        level = fp.partnership_first + (p["runs"] - fp.partnership_first) // fp.partnership_step * fp.partnership_step
        out[f"inn{n}:partnership:{p['wicket']}"] = Obs("match.progression.partnership", n, (level,),
                                                       lambda: dict(
            batters=list(p["batters"]), runs=p["runs"], legal_balls=p["legal_balls"], wicket=p["wicket"],
            contributions=dict(p["contributions"]), milestone=level), "partnership milestone")
    _players(st, i, ctx, fp, encounters, out)
    return out


def _players(st, i, ctx, fp, encounters, out: dict[str, Obs]) -> None:
    n = i.number
    for pid in i.crease:
        b = i.batters.get(pid)
        if b is None or b.status != "batting":
            continue
        out[f"role:{pid}"] = Obs("player.role", n, (), dict, "batter arrival")
        if b.balls < fp.entry_window_balls:
            out[f"inn{n}:bat:{pid}:entry"] = Obs("player.batting.entry", n, (), dict, "batter arrival")
        elif ctx.phase:
            out[f"inn{n}:bat:{pid}:phase"] = Obs("player.batting.phase", n, (ctx.phase,), dict, "phase transition")
        if b.balls >= fp.current_min_balls:
            out[f"inn{n}:bat:{pid}:current"] = Obs("player.batting.current", n, (b.balls // fp.current_step_balls,
                                                                                 b.runs >= 50, b.runs >= 100),
                                                   dict, "balls-faced checkpoint or milestone")
        if i.bowler and (n, pid, i.bowler) in encounters:
            out[f"inn{n}:matchup:{pid}:{i.bowler}"] = Obs("player.matchup", n, (ctx.phase,), dict,
                                                          "new batter-bowler encounter")
    w = i.bowler
    if w is None or i.current_over is None:
        return
    bw = i.bowlers[w]
    out[f"role:{w}"] = Obs("player.role", n, (), dict, "bowler arrival")
    o = i.current_over
    if o == 0:
        out[f"inn{n}:bowl:{w}:opening"] = Obs("player.bowling.opening_over", n, (), dict, "bowler confirmed for over 1")
    else:
        start, number = spell_of(bw.overs, o)
        if start == o and start != 0:
            out[f"inn{n}:bowl:{w}:spell:{start}"] = Obs("player.bowling.spell", n, (),
                                                        lambda: dict(start=start, number=number), "spell start")
    if ctx.phase:
        out[f"inn{n}:bowl:{w}:phase"] = Obs("player.bowling.phase", n, (ctx.phase,), dict, "bowler in phase")
    if n == 2 and ctx.runs_required and ctx.balls_remaining:
        rrr = _rr(ctx.runs_required, ctx.balls_remaining)
        if ctx.balls_remaining <= fp.pressure_balls or (rrr is not None and rrr >= fp.pressure_rrr):
            snap = dict(runs_required=ctx.runs_required, balls_remaining=ctx.balls_remaining, wickets=ctx.wickets,
                        rrr=rrr, over=ctx.over, phase=ctx.phase)
            out[f"inn{n}:bowl:{w}:pressure"] = Obs("player.bowling.pressure", n, (o,), lambda: snap,
                                                   "bowler in a demanding chase situation")


def trace(tl, position: int) -> Trace:
    st = MatchState(tl.data)
    active: dict[str, Group] = {}
    ended: list[Group] = []
    encounters: set[tuple[int, str, str]] = set()
    revealed: dict[int, int] = {}
    ctx = None
    for pos, ev in enumerate(tl.events[: position + 1]):
        st.apply(ev)
        if ev.kind == "stage":
            encounters.add((ev.innings, st.cur.striker, st.cur.bowler))
        elif ev.kind == "delivery":
            revealed[ev.innings] = ev.seq
        ctx = context_from_state(tl, st)
        seen = observe(st, ctx, encounters)
        for key, ob in seen.items():
            g = active.get(key)
            if g is None:
                active[key] = Group(key, ob.category, ob.innings, ob.ctx, ob.snap(), ob.why, pos, pos, ev.id)
            elif g.ctx != ob.ctx:
                g.superseded.append(dict(revision=g.revision, ctx=list(g.ctx), from_position=g.trigger_position,
                                         to_position=pos))
                g.ctx, g.snapshot, g.trigger_position, g.trigger_event = ob.ctx, ob.snap(), pos, ev.id
                g.revision += 1
        for key in [k for k in active if k not in seen]:
            g = active.pop(key)
            g.ended_position = pos
            closed = g.innings is not None and len(st.innings) >= g.innings and st.innings[g.innings - 1].closed
            g.end_status = "completed" if closed or st.status == "complete" else "historical"
            ended.append(g)
    return Trace(st, ctx, active, ended, encounters, revealed)
