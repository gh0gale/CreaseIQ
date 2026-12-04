"""I6 — situational player intelligence: roles, batting entry / phase / current performance, bowling opening over /
spell / phase / pressure, and automatic matchups. Player evidence is kept separate from team outcomes."""
from __future__ import annotations

from engine import conventions as cv
from history import policy as hp
from history.matching import Candidate
from intel import policy as ip
from intel.build import Env, _fact, _fmt, _phase_label, _player_subject, make
from intel.evidence import caution, compare, pct, sample_text, usable, value
from intel.trace import Group


def _team_of(env: Env, pid: str) -> str | None:
    r = env.st.roster.get(pid)
    return r["team_id"] if r else None


def _bat_line(ref: dict) -> str:
    v = ref["values"]
    return (f"strike rate {v['strike_rate']}, average {_fmt(v['average'], 2)}, dot balls {v['dot_pct']}%, "
            f"boundaries {v['boundary_pct']}% of balls ({v['runs']} runs, {v['balls_faced']} balls, "
            f"{v['dismissals']} dismissals)")


def _bowl_line(ref: dict) -> str:
    v = ref["values"]
    return (f"economy {v['economy']}, {v['wickets']} credited wickets (strike rate {_fmt(v['strike_rate'])}), "
            f"dot balls {v['dot_pct']}%, boundaries {v['boundary_pct']}% of legal balls ({v['legal_balls']} balls)")


def _over_line(ref: dict) -> str:
    v = ref["values"]
    return (f"{v['runs_per_over']} runs per over, a wicket in {v['wicket_over_pct']}% of overs, dot balls "
            f"{v['dot_pct']}%, {v['boundaries_per_over']} boundaries per over ({v['overs']} overs)")


# ---- roles (M4.3) ------------------------------------------------------------------------------------------------
def derive_roles(ref: dict | None, rules) -> list[dict]:
    if not usable(ref):
        return []
    v = ref["values"]
    return [{"role": role, "basis": f"{field.removesuffix('_pct').replace('_', ' ')}: {v[field]}% (rule ≥ {lo:.0f}%)"}
            for role, field, lo in rules if v.get(field) is not None and v[field] >= lo]


def role_evidence(env: Env, pid: str, batting: bool) -> tuple[dict | None, list[dict]]:
    metric = "player.batting_usage" if batting else "player.bowling_usage"
    ref = compare(env.hist, "Historical batting usage" if batting else "Historical bowling usage", metric,
                  env.ladder(metric, {"player": pid}, venue=False))
    return ref, derive_roles(ref, ip.BATTING_ROLES if batting else ip.BOWLING_ROLES)


def b_role(env: Env, g: Group) -> dict:
    pid = g.key.split(":", 1)[1]
    i = env.st.cur
    batting = pid in i.batters
    ref, roles = role_evidence(env, pid, batting)
    kind = "batting" if batting else "bowling"
    head = f"{env.name(pid)}: historical {kind} role evidence unavailable (too few eligible innings)."
    expl = "Roles are derived only from eligible past usage before the replay cutoff."
    if usable(ref):
        n = value(ref, "innings") or value(ref, "bowling_innings")
        rl = ", ".join(r["role"] for r in roles) or "no dominant role under the documented rules"
        head = f"{env.name(pid)} — {kind} roles from {n} past innings: {rl}."
        expl = (f"{'; '.join(r['basis'] for r in roles) or 'No usage share met a role threshold'}. {sample_text(ref)}."
                f"{caution(ref)} Describes past usage, not reputation or current plans.")
    sub = _player_subject(env, pid, _team_of(env, pid))
    sub["roles"] = roles
    return make(env, g, subject=sub, headline=head, explanation=expl, facts=[], evidence=[ref],
                involvement={pid: "batter" if batting else "bowler"},
                validity=[f"while {env.name(pid)} is {'at the crease' if batting else 'bowling'}"])


# ---- batting (M4.5) ----------------------------------------------------------------------------------------------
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
    facts = [_fact("Batting position", b.position), _fact("Entry score", f"{e['team_runs']}/{e['team_wickets']}"),
             _fact("Entry overs", env.overs(e["legal_balls"])), _fact("Entry phase", ph.key if ph else None),
             _fact("Balls remaining at entry", left), _fact("Innings", i.number)]
    if i.target_runs is not None:
        need = i.target_runs - e["team_runs"]
        chase = f", needing {need} from {left} balls"
        facts.append(_fact("Required rate at entry", cv.run_rate(need, max(1, left), env.st.bpo)))
    ref = compare(env.hist, "At this batting position", "batting.entry", _entry_ladder(env, pid, b.position))
    refp = compare(env.hist, "Entering in this phase", "batting.entry",
                   env.ladder("batting.entry", {"player": pid, "entry_phase": ph.key}, venue=False) if ph else [],
                   role="supporting")
    win = env.fp.first_ball_windows[0]
    reff = compare(env.hist, f"First {win} balls of an innings", "batting.first_balls",
                   env.ladder("batting.first_balls", {"player": pid, "balls": win}, venue=False), role="supporting")
    opener = b.position <= 2
    head = (f"{env.name(pid)} {'opens' if opener else 'comes in'} at {b.position}, {e['team_runs']}/{e['team_wickets']} "
            f"after {env.overs(e['legal_balls'])} overs ({_phase_label(env, ph.key if ph else None)}{chase}).")
    expl = []
    if usable(ref):
        head += (f" Historically ({ref['selected_label']}): average {_fmt(value(ref, 'average'), 2)}, strike rate "
                 f"{value(ref, 'strike_rate')}, median {pct(ref, 'p50')} runs per innings.")
        expl.append(f"Position evidence: {sample_text(ref)}.{caution(ref)}")
    else:
        expl.append("No usable history at this batting position.")
    if usable(refp):
        expl.append(f"Entering in the {ph.key} phase: average {_fmt(value(refp, 'average'), 2)}, strike rate "
                    f"{value(refp, 'strike_rate')} ({sample_text(refp)}).{caution(refp)}")
    if usable(reff):
        expl.append(f"First {win} balls of an innings: strike rate {value(reff, 'strike_rate')}, dismissed within "
                    f"them in {value(reff, 'dismissed_within_window_pct')}% of {value(reff, 'innings')} innings "
                    f"({sample_text(reff)}).{caution(reff)}")
    return make(env, g, subject=_player_subject(env, pid, i.batting_team_id), headline=head, explanation=" ".join(expl),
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
    head = f"{env.name(pid)} in the {_phase_label(env, phase)}: no usable phase history."
    expl = "Individual scoring and dismissals only; not linked to team outcomes."
    if usable(ref):
        head = f"{env.name(pid)} in the {_phase_label(env, phase)}: {_bat_line(ref)}."
        expl = f"{sample_text(ref)}.{caution(ref)} " + expl
    if usable(refc):
        expl += f" While chasing in this phase: {_bat_line(refc)} ({sample_text(refc)}).{caution(refc)}"
    return make(env, g, subject=_player_subject(env, pid, env.st.cur.batting_team_id), headline=head,
                explanation=expl, facts=[_fact("This innings", f"{b.runs} ({b.balls})")], evidence=[ref, refc],
                signals=["phase_transition"] + (["death_phase"] if phase == "death" else []),
                involvement={pid: "batter"}, validity=[f"while {env.name(pid)} bats in this phase"])


def _by_phase(env: Env, innings: int, pick) -> dict[str, list[int]]:
    """phase -> [exposure, runs] over revealed deliveries selected by pick(d) -> (exposure, runs) | None."""
    out: dict[str, list[int]] = {}
    for d in env.delivered(innings):
        r = pick(d)
        ph = env.st.cfg.phase_for_over(d["over_index"])
        if r and ph:
            acc = out.setdefault(ph.key, [0, 0])
            acc[0] += r[0]
            acc[1] += r[1]
    return out


def _benchmarks(env: Env, n: int, phases) -> dict[str, dict]:
    return {ph: compare(env.hist, f"All players, {ph} phase", "phase.benchmark",
                        env.ladder("phase.benchmark", {"phase": ph, "innings": n}, venue=False), role="benchmark")
            for ph in phases}


def b_bat_current(env: Env, g: Group) -> dict:
    pid, n = g.key.split(":")[2], g.innings
    b = env.st.cur.batters[pid]
    exp = _by_phase(env, n, lambda d: (int(cv.is_ball_faced(d)), d["runs_batter"]) if d["batter_id"] == pid else None)
    bench = _benchmarks(env, n, exp)
    head = f"{env.name(pid)}: {b.runs} off {b.balls} (strike rate {_fmt(cv.strike_rate(b.runs, b.balls), 2)})."
    expl = "Benchmark-relative contribution unavailable (benchmark evidence not usable)."
    if exp and all(usable(r) for r in bench.values()):
        expected = sum(balls * value(bench[ph], "batting_strike_rate") / 100 for ph, (balls, _r) in exp.items())
        diff = b.runs - expected
        head += f" {diff:+.1f} runs against the population benchmark for the same balls and phases."
        expl = ("Contribution = runs scored − runs expected at the historical strike rate of all batters for the "
                "same number of balls in each phase (" + "; ".join(
                    f"{ph}: {balls} balls at {value(bench[ph], 'batting_strike_rate')}" for ph, (balls, _r) in exp.items())
                + f"; {next(iter(bench.values()))['scope']}). Not an impact score.")
    facts = [_fact("Runs", b.runs), _fact("Balls", b.balls), _fact("Fours", b.fours), _fact("Sixes", b.sixes),
             _fact("Dots", b.dots)]
    sig = ["milestone"] if b.runs >= 50 else []
    if b.runs >= 100:
        sig.append("century")
    return make(env, g, subject=_player_subject(env, pid, env.st.cur.batting_team_id), headline=head, explanation=expl,
                facts=facts, evidence=list(bench.values()), signals=sig, involvement={pid: "batter"},
                limitations=["Early-innings numbers are volatile; no comparison is made before "
                             f"{env.fp.current_min_balls} balls faced."],
                validity=[f"until {env.name(pid)} reaches the next {env.fp.current_step_balls}-ball checkpoint"])


# ---- bowling (M4.4) ----------------------------------------------------------------------------------------------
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
    return make(env, g, subject=_player_subject(env, pid, env.st.cur.bowling_team_id), headline=head,
                explanation=" ".join(expl), facts=[_fact("Over", 1)], evidence=[ref, bench, usage],
                signals=["new_ball"], involvement={pid: "bowler"}, validity=["during over 1"])


def b_spell(env: Env, g: Group) -> dict:
    pid = g.key.split(":")[2]
    s = g.snapshot
    ph = env.st.cfg.phase_for_over(s["start"])
    ref = compare(env.hist, "Bowler in this phase", "bowling.phase",
                  env.ladder("bowling.phase", {"player": pid, "phase": ph.key}, venue=True)) if ph else None
    head = f"{env.name(pid)} starts spell {s['number']} at over {s['start'] + 1} ({_phase_label(env, ph.key if ph else None)})."
    expl = ("Spell = consecutive overs by one bowler with one over between them; any longer gap starts a new spell. "
            "Derived from the recorded overs; says nothing about the captain's intentions.")
    if usable(ref):
        head += f" Historical {ph.key}-phase record: {_bowl_line(ref)}."
        expl += f" {sample_text(ref)}.{caution(ref)}"
    return make(env, g, subject=_player_subject(env, pid, env.st.cur.bowling_team_id), headline=head,
                explanation=expl, facts=[_fact("Spell", s["number"]), _fact("Figures so far", _figures(env, pid))],
                evidence=[ref], signals=["spell_start"], involvement={pid: "bowler"},
                validity=[f"during over {s['start'] + 1}"])


def b_bowl_phase(env: Env, g: Group) -> dict:
    pid, phase, n = g.key.split(":")[2], g.ctx[0], g.innings
    ref = compare(env.hist, "Bowler in this phase", "bowling.phase",
                  env.ladder("bowling.phase", {"player": pid, "phase": phase}, venue=True))
    exp = _by_phase(env, n, lambda d: (int(cv.is_legal(d)), cv.bowler_runs(d)) if d["bowler_id"] == pid else None)
    bench = _benchmarks(env, n, exp)
    head = f"{env.name(pid)} in the {_phase_label(env, phase)}: no usable phase history."
    expl = ""
    if usable(ref):
        head = f"{env.name(pid)} in the {_phase_label(env, phase)}: {_bowl_line(ref)}."
        expl = f"{sample_text(ref)}.{caution(ref)}"
    if exp and all(usable(r) for r in bench.values()):
        legal = sum(x[0] for x in exp.values())
        runs = sum(x[1] for x in exp.values())
        expected = sum(lb * value(bench[ph], "economy") / env.st.bpo for ph, (lb, _r) in exp.items())
        expl += (f" This match: {runs} runs from {legal} legal balls, {expected - runs:+.1f} runs against the "
                 f"population economy for the same balls and phases (benchmark − actual; not an impact score).")
    return make(env, g, subject=_player_subject(env, pid, env.st.cur.bowling_team_id), headline=head,
                explanation=expl.strip(), facts=[_fact("Figures so far", _figures(env, pid))],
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
            f"(required rate {_fmt(s['rrr'], 2)}).")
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
    return make(env, g, subject=_player_subject(env, pid, env.st.cur.bowling_team_id), headline=head,
                explanation=" ".join(expl), facts=[_fact("Runs required", s["runs_required"]),
                                                   _fact("Balls remaining", s["balls_remaining"]),
                                                   _fact("Figures so far", _figures(env, pid))],
                evidence=[ref, broad, *refs], signals=["chase_pressure"] + (["final_over"] if final else []),
                involvement={pid: "bowler"}, validity=[f"during over {s['over']}"])


# ---- matchups (M4.6) ---------------------------------------------------------------------------------------------
def b_matchup(env: Env, g: Group) -> dict:
    _, _, bat, bowl = g.key.split(":")
    n, phase = g.innings, g.ctx[0]
    lad = env.ladder("matchup", {"batter": bat, "bowler": bowl}, venue=False)
    ref = compare(env.hist, "Direct matchup", "matchup", lad)
    pooled = lad[-1] if len(lad[-1].scope.competitions) > 1 else None
    combined = None
    if pooled and (ref is None or len(ref["competitions"]) == 1):
        combined = compare(env.hist, "Direct matchup, IPL + T20I combined", "matchup", [pooled], role="supporting")
    balls = runs = outs = 0
    for d in env.delivered(n):
        if d["batter_id"] == bat and d["bowler_id"] == bowl:
            balls += cv.is_ball_faced(d)
            runs += d["runs_batter"]
            outs += sum(w["bowler_credited"] and w["player_out_id"] == bat
                        for w in env.tl.data.dismissals.get((n, d["delivery_seq"]), []))
    facts = [_fact("This match: balls", balls), _fact("This match: runs", runs), _fact("This match: dismissals", outs)]
    evidence = [ref, combined]
    head = f"{env.name(bat)} v {env.name(bowl)}: "
    if usable(ref):
        v = ref["values"]
        head += (f"{v['runs']} runs off {v['balls_faced']} balls, {v['dismissals']} dismissals, strike rate "
                 f"{v['strike_rate']}, dot balls {v['dot_pct']}%, {v['fours']} fours and {v['sixes']} sixes.")
        expl = f"{ref['selected_label']}: {sample_text(ref)}.{caution(ref)}"
        if ref["by_competition"]:
            expl += " By competition: " + "; ".join(f"{k.upper()} {b['observations']} balls ({b['tier']})"
                                                     for k, b in ref["by_competition"].items()) + "."
        if usable(combined):
            v2 = combined["values"]
            expl += (f" IPL + T20I combined: {v2['runs']} runs off {v2['balls_faced']} balls, {v2['dismissals']} "
                     f"dismissals, strike rate {v2['strike_rate']} (" + "; ".join(
                         f"{k.upper()} {b['observations']} balls" for k, b in combined["by_competition"].items()) + ").")
    else:
        obs = ref["observations"] if ref else 0
        head += f"no usable head-to-head history ({obs} balls before the cutoff)."
        expl = "Broader evidence below is separate (not head-to-head)."
        evidence += [compare(env.hist, "Broader: batter in this phase (not head-to-head)", "batting.phase",
                             env.ladder("batting.phase", {"player": bat, "phase": phase}, venue=False), role="broader"),
                     compare(env.hist, "Broader: bowler in this phase (not head-to-head)", "bowling.phase",
                             env.ladder("bowling.phase", {"player": bowl, "phase": phase}, venue=False), role="broader")]
    sub = {"kind": "matchup", "label": f"{env.name(bat)} v {env.name(bowl)}", "player_ids": [bat, bowl],
           "team_ids": [env.st.cur.batting_team_id, env.st.cur.bowling_team_id]}
    return make(env, g, subject=sub, headline=head, explanation=expl, facts=facts, evidence=evidence,
                signals=["new_encounter"] if g.revision == 1 else ["matchup_context_change"],
                involvement={bat: "batter", bowl: "bowler"},
                validity=[f"while {env.name(bat)} is at the crease and {env.name(bowl)} is bowling"])
