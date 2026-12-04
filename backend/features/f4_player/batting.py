"""F4 — situational batting intelligence (M4.5): entry context (position, phase, first balls), phase record and
benchmark-relative current performance. Individual batting evidence only; never linked to team outcomes."""
from __future__ import annotations

from features.candidates import (
    Env,
    caution,
    compare,
    exposure_by_phase,
    fact,
    fmt_value,
    make,
    pct,
    phase_benchmarks,
    phase_label,
    player_subject,
    sample_text,
    usable,
    value,
)
from features.triggers import Group
from shared.cricket import conventions as cv
from shared.history.matching import Candidate


def _bat_line(ref: dict) -> str:
    v = ref["values"]
    return (f"strike rate {v['strike_rate']}, average {fmt_value(v['average'], 2)}, dot balls {v['dot_pct']}%, "
            f"boundaries {v['boundary_pct']}% of balls ({v['runs']} runs, {v['balls_faced']} balls, "
            f"{v['dismissals']} dismissals)")


def _entry_ladder(env: Env, pid: str, pos: int) -> list:
    exact = env.ladder("batting.entry", {"player": pid, "position": pos}, venue=False)
    near = [Candidate(c.label + f", position {pos}±1", c.scope, {**c.params, "position_band": 1},
                      (*c.relaxed, "batting position ±1")) for c in exact]
    return [c for pair in zip(exact, near, strict=True) for c in pair]


def b_entry(env: Env, g: Group) -> dict:
    pid = g.key.split(":")[2]
    i = env.st.cur
    b = i.batters[pid]
    e = b.entry
    ph = env.st.cfg.phase_for_over(e["over_index"] or 0)
    left = i.max_legal_balls - e["legal_balls"]
    chase = ""
    facts = [fact("Batting position", b.position), fact("Entry score", f"{e['team_runs']}/{e['team_wickets']}"),
             fact("Entry overs", env.overs(e["legal_balls"])), fact("Entry phase", ph.key if ph else None),
             fact("Balls remaining at entry", left), fact("Innings", i.number)]
    if i.target_runs is not None:
        need = i.target_runs - e["team_runs"]
        chase = f", needing {need} from {left} balls"
        facts.append(fact("Required rate at entry", cv.run_rate(need, max(1, left), env.st.bpo)))
    ref = compare(env.hist, "At this batting position", "batting.entry", _entry_ladder(env, pid, b.position))
    refp = compare(env.hist, "Entering in this phase", "batting.entry",
                   env.ladder("batting.entry", {"player": pid, "entry_phase": ph.key}, venue=False) if ph else [],
                   role="supporting")
    win = env.fp.first_ball_windows[0]
    reff = compare(env.hist, f"First {win} balls of an innings", "batting.first_balls",
                   env.ladder("batting.first_balls", {"player": pid, "balls": win}, venue=False), role="supporting")
    opener = b.position <= 2
    head = (f"{env.name(pid)} {'opens' if opener else 'comes in'} at {b.position}, {e['team_runs']}/{e['team_wickets']} "
            f"after {env.overs(e['legal_balls'])} overs ({phase_label(env, ph.key if ph else None)}{chase}).")
    expl = []
    if usable(ref):
        head += (f" Historically ({ref['selected_label']}): average {fmt_value(value(ref, 'average'), 2)}, strike rate "
                 f"{value(ref, 'strike_rate')}, median {pct(ref, 'p50')} runs per innings.")
        expl.append(f"Position evidence: {sample_text(ref)}.{caution(ref)}")
    else:
        expl.append("No usable history at this batting position.")
    if usable(refp):
        expl.append(f"Entering in the {ph.key} phase: average {fmt_value(value(refp, 'average'), 2)}, strike rate "
                    f"{value(refp, 'strike_rate')} ({sample_text(refp)}).{caution(refp)}")
    if usable(reff):
        expl.append(f"First {win} balls of an innings: strike rate {value(reff, 'strike_rate')}, dismissed within "
                    f"them in {value(reff, 'dismissed_within_window_pct')}% of {value(reff, 'innings')} innings "
                    f"({sample_text(reff)}).{caution(reff)}")
    return make(env, g, subject=player_subject(env, pid, i.batting_team_id), headline=head, explanation=" ".join(expl),
                facts=facts, evidence=[ref, refp, reff], signals=["batter_arrival"] + (["opening"] if opener else []),
                involvement={pid: "batter"},
                validity=[f"until {env.name(pid)} has faced {env.fp.entry_window_balls} balls or is dismissed"])


def b_bat_phase(env: Env, g: Group) -> dict:
    pid, phase, n = g.key.split(":")[2], g.ctx[0], g.innings
    ref = compare(env.hist, "Batter in this phase", "batting.phase",
                  env.ladder("batting.phase", {"player": pid, "phase": phase}, venue=True))
    refc = compare(env.hist, "Batter in this phase while chasing", "batting.phase",
                   env.ladder("batting.phase", {"player": pid, "phase": phase, "innings": 2}, venue=False),
                   role="supporting") if n == 2 else None
    b = env.st.cur.batters[pid]
    head = f"{env.name(pid)} in the {phase_label(env, phase)}: no usable phase history."
    expl = "Individual scoring and dismissals only; not linked to team outcomes."
    if usable(ref):
        head = f"{env.name(pid)} in the {phase_label(env, phase)}: {_bat_line(ref)}."
        expl = f"{sample_text(ref)}.{caution(ref)} " + expl
    if usable(refc):
        expl += f" While chasing in this phase: {_bat_line(refc)} ({sample_text(refc)}).{caution(refc)}"
    return make(env, g, subject=player_subject(env, pid, env.st.cur.batting_team_id), headline=head,
                explanation=expl, facts=[fact("This innings", f"{b.runs} ({b.balls})")], evidence=[ref, refc],
                signals=["phase_transition"] + (["death_phase"] if phase == "death" else []),
                involvement={pid: "batter"}, validity=[f"while {env.name(pid)} bats in this phase"])


def b_bat_current(env: Env, g: Group) -> dict:
    pid, n = g.key.split(":")[2], g.innings
    b = env.st.cur.batters[pid]
    exp = exposure_by_phase(env, n, lambda d: (int(cv.is_ball_faced(d)), d["runs_batter"]) if d["batter_id"] == pid else None)
    bench = phase_benchmarks(env, n, exp)
    head = f"{env.name(pid)}: {b.runs} off {b.balls} (strike rate {fmt_value(cv.strike_rate(b.runs, b.balls), 2)})."
    expl = "Benchmark-relative contribution unavailable (benchmark evidence not usable)."
    if exp and all(usable(r) for r in bench.values()):
        expected = sum(balls * value(bench[ph], "batting_strike_rate") / 100 for ph, (balls, _r) in exp.items())
        diff = b.runs - expected
        head += f" {diff:+.1f} runs against the population benchmark for the same balls and phases."
        expl = ("Contribution = runs scored − runs expected at the historical strike rate of all batters for the "
                "same number of balls in each phase (" + "; ".join(
                    f"{ph}: {balls} balls at {value(bench[ph], 'batting_strike_rate')}" for ph, (balls, _r) in exp.items())
                + f"; {next(iter(bench.values()))['scope']}). Not an impact score.")
    facts = [fact("Runs", b.runs), fact("Balls", b.balls), fact("Fours", b.fours), fact("Sixes", b.sixes),
             fact("Dots", b.dots)]
    sig = ["milestone"] if b.runs >= 50 else []
    if b.runs >= 100:
        sig.append("century")
    return make(env, g, subject=player_subject(env, pid, env.st.cur.batting_team_id), headline=head, explanation=expl,
                facts=facts, evidence=list(bench.values()), signals=sig, involvement={pid: "batter"},
                limitations=["Early-innings numbers are volatile; no comparison is made before "
                             f"{env.fp.current_min_balls} balls faced."],
                validity=[f"until {env.name(pid)} reaches the next {env.fp.current_step_balls}-ball checkpoint"])
