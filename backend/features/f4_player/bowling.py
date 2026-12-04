"""F4 — situational bowling intelligence (M4.4): opening over, spell start, phase record with benchmark-relative
runs, and pressure overs in a chase. Final-over evidence is labelled as a team outcome, not a personal success rate."""
from __future__ import annotations

from features.candidates import (
    Env,
    caution,
    compare,
    exposure_by_phase,
    fact,
    fmt_value,
    make,
    phase_benchmarks,
    phase_label,
    player_subject,
    sample_text,
    usable,
    value,
)
from features.f4_player.roles import role_evidence
from features.triggers import Group
from shared.cricket import conventions as cv
from shared.history import policy as hp


def _bowl_line(ref: dict) -> str:
    v = ref["values"]
    return (f"economy {v['economy']}, {v['wickets']} credited wickets (strike rate {fmt_value(v['strike_rate'])}), "
            f"dot balls {v['dot_pct']}%, boundaries {v['boundary_pct']}% of legal balls ({v['legal_balls']} balls)")


def _over_line(ref: dict) -> str:
    v = ref["values"]
    return (f"{v['runs_per_over']} runs per over, a wicket in {v['wicket_over_pct']}% of overs, dot balls "
            f"{v['dot_pct']}%, {v['boundaries_per_over']} boundaries per over ({v['overs']} overs)")


def _figures(env: Env, pid: str) -> str:
    w = env.st.cur.bowlers[pid]
    return f"{env.overs(w.legal_balls)} overs, {w.runs} runs, {w.wickets} wickets"


def b_opening(env: Env, g: Group) -> dict:
    pid, n = g.key.split(":")[2], g.innings
    ref = compare(env.hist, "Bowler in over 1", "bowling.over", env.ladder("bowling.over", {"player": pid, "over": 1},
                                                                           venue=False))
    bench = compare(env.hist, "All bowlers in over 1 of this innings", "bowling.over",
                    env.ladder("bowling.over", {"over": 1, "innings": n}, venue=True), role="benchmark")
    usage, _roles = role_evidence(env, pid, batting=False)
    if usage:
        usage = {**usage, "role": "supporting"}
    head = f"{env.name(pid)} bowls the first over."
    expl = []
    if usable(usage):
        head += f" Opened in {value(usage, 'opened_pct')}% of {value(usage, 'bowling_innings')} past bowling innings."
    if usable(ref):
        head += f" In over 1: {_over_line(ref)}."
        expl.append(f"{sample_text(ref)}.{caution(ref)}")
    else:
        expl.append(f"Too few past first overs by {env.name(pid)} for a personal comparison"
                    + (f" ({ref['observations']} overs)." if ref else "."))
    if usable(bench):
        expl.append(f"All bowlers in over 1 of innings {n}: {_over_line(bench)} ({bench['scope']}).")
    return make(env, g, subject=player_subject(env, pid, env.st.cur.bowling_team_id), headline=head,
                explanation=" ".join(expl), facts=[fact("Over", 1)], evidence=[ref, bench, usage],
                signals=["new_ball"], involvement={pid: "bowler"}, validity=["during over 1"])


def b_spell(env: Env, g: Group) -> dict:
    pid = g.key.split(":")[2]
    s = g.snapshot
    ph = env.st.cfg.phase_for_over(s["start"])
    ref = compare(env.hist, "Bowler in this phase", "bowling.phase",
                  env.ladder("bowling.phase", {"player": pid, "phase": ph.key}, venue=True)) if ph else None
    head = f"{env.name(pid)} starts spell {s['number']} at over {s['start'] + 1} ({phase_label(env, ph.key if ph else None)})."
    expl = ("Spell = consecutive overs by one bowler with one over between them; any longer gap starts a new spell. "
            "Derived from the recorded overs; says nothing about the captain's intentions.")
    if usable(ref):
        head += f" Historical {ph.key}-phase record: {_bowl_line(ref)}."
        expl += f" {sample_text(ref)}.{caution(ref)}"
    return make(env, g, subject=player_subject(env, pid, env.st.cur.bowling_team_id), headline=head,
                explanation=expl, facts=[fact("Spell", s["number"]), fact("Figures so far", _figures(env, pid))],
                evidence=[ref], signals=["spell_start"], involvement={pid: "bowler"},
                validity=[f"during over {s['start'] + 1}"])


def b_bowl_phase(env: Env, g: Group) -> dict:
    pid, phase, n = g.key.split(":")[2], g.ctx[0], g.innings
    ref = compare(env.hist, "Bowler in this phase", "bowling.phase",
                  env.ladder("bowling.phase", {"player": pid, "phase": phase}, venue=True))
    exp = exposure_by_phase(env, n, lambda d: (int(cv.is_legal(d)), cv.bowler_runs(d)) if d["bowler_id"] == pid else None)
    bench = phase_benchmarks(env, n, exp)
    head = f"{env.name(pid)} in the {phase_label(env, phase)}: no usable phase history."
    expl = ""
    if usable(ref):
        head = f"{env.name(pid)} in the {phase_label(env, phase)}: {_bowl_line(ref)}."
        expl = f"{sample_text(ref)}.{caution(ref)}"
    if exp and all(usable(r) for r in bench.values()):
        legal = sum(x[0] for x in exp.values())
        runs = sum(x[1] for x in exp.values())
        expected = sum(lb * value(bench[ph], "economy") / env.st.bpo for ph, (lb, _r) in exp.items())
        expl += (f" This match: {runs} runs from {legal} legal balls, {expected - runs:+.1f} runs against the "
                 f"population economy for the same balls and phases (benchmark − actual; not an impact score).")
    return make(env, g, subject=player_subject(env, pid, env.st.cur.bowling_team_id), headline=head,
                explanation=expl.strip(), facts=[fact("Figures so far", _figures(env, pid))],
                evidence=[ref, *bench.values()], signals=["death_phase"] if phase == "death" else [],
                involvement={pid: "bowler"}, validity=[f"while {env.name(pid)} bowls in this phase"])


def b_pressure(env: Env, g: Group) -> dict:
    pid, s = g.key.split(":")[2], g.snapshot
    final = s["over"] == env.ctx.last_over and s["balls_remaining"] <= env.st.bpo
    refs = []
    if final:
        fo = {"runs_required": s["runs_required"], "balls_remaining": s["balls_remaining"], "player": pid,
              "runs_band": hp.BANDS[env.fmt].final_over_runs, "last_over": env.ctx.last_over,
              "bowler_role": "first_qualifying"}
        refs.append(compare(env.hist, "This bowler, final over, comparable requirement (team outcome)",
                            "final_over.defence", env.ladder("final_over.defence", fo, venue=False), role="context"))
    ref = compare(env.hist, "This bowler's overs in this phase while defending a target", "bowling.over",
                  env.ladder("bowling.over", {"player": pid, "phase": s["phase"], "innings": 2}, venue=False))
    broad = compare(env.hist, "This bowler in this phase (all innings)", "bowling.phase",
                    env.ladder("bowling.phase", {"player": pid, "phase": s["phase"]}, venue=False), role="supporting")
    head = (f"{env.name(pid)} bowls with {s['runs_required']} needed from {s['balls_remaining']} balls "
            f"(required rate {fmt_value(s['rrr'], 2)}).")
    expl = []
    if usable(ref):
        head += f" Their {s['phase']}-phase overs defending a target: {_over_line(ref)}."
        expl.append(f"{sample_text(ref)}.{caution(ref)}")
    elif usable(broad):
        head += f" Narrow evidence insufficient; {s['phase']}-phase record in all innings: {_bowl_line(broad)}."
    if usable(broad):
        expl.append(f"All-innings {s['phase']}-phase record: {sample_text(broad)}.")
    for r in refs:
        if usable(r):
            v = r["values"]
            expl.append(f"Team outcome when {env.name(pid)} bowled the first delivery of a comparable final over: defending "
                        f"side won {v['successes']} of {v['decisive_results']} decisive results — a team result, not "
                        f"the bowler's personal success rate.")
        elif r:
            expl.append(f"Too few final overs by {env.name(pid)} with this requirement ({r['observations']} matches); "
                        "see the general final-over evidence.")
    return make(env, g, subject=player_subject(env, pid, env.st.cur.bowling_team_id), headline=head,
                explanation=" ".join(expl), facts=[fact("Runs required", s["runs_required"]),
                                                   fact("Balls remaining", s["balls_remaining"]),
                                                   fact("Figures so far", _figures(env, pid))],
                evidence=[ref, broad, *refs], signals=["chase_pressure"] + (["final_over"] if final else []),
                involvement={pid: "bowler"}, validity=[f"during over {s['over']}"])
