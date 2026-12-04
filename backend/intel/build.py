"""Candidate builders for match (I5) and player (I6) intelligence.

Each builder turns one trace group into one intelligence candidate: verified live facts from the replay state, an
analytical observation from selected historical evidence (HistoryService, never raw SQL here), deterministic
fallback wording, evidence references, limitations, relevance and significance signals, lifecycle and validity.
Withheld (insufficient) evidence never contributes numbers to the wording.
"""
from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass

from engine import conventions as cv
from engine.config import balls_to_overs_display
from history import matching
from intel import policy as ip
from intel.evidence import caution, compare, pct, sample_text, usable, value
from intel.trace import Group, Trace


@dataclass
class Env:
    tl: object
    tr: Trace
    hist: object
    position: int
    event_id: str

    @property
    def st(self):
        return self.tr.state

    @property
    def ctx(self):
        return self.tr.context

    @property
    def fmt(self) -> str:
        return self.tl.data.match["format"]

    @property
    def fp(self) -> ip.FormatPolicy:
        return ip.FORMAT_POLICY[self.fmt]

    def name(self, pid: str | None) -> str:
        return self.st.name(pid) or "unknown"

    def ladder(self, metric_id: str, params: dict, venue: bool) -> list:
        return matching.ladder(self.ctx, metric_id, params, venue)

    def delivered(self, innings: int) -> list[dict]:
        """Deliveries of an innings revealed up to the cursor (never later ones)."""
        return self.tl.data.deliveries.get(innings, [])[: self.tr.revealed_seq.get(innings, 0)]

    def overs(self, balls: int) -> str:
        return balls_to_overs_display(balls, self.st.bpo)


def _fmt(v, d: int = 1) -> str:
    if v is None:
        return "n/a"
    return f"{v:.{d}f}" if isinstance(v, float) else str(v)


def _phase_label(env: Env, key: str | None) -> str:
    p = next((p for p in env.st.cfg.phases if p.key == key), None)
    return f"{p.key} phase ({p.label.lower()})" if p else "unknown phase"


def _fact(label: str, val, kind: str = "live") -> dict:
    return {"label": label, "value": val, "kind": kind}


def make(env: Env, g: Group, *, subject: dict, headline: str, explanation: str, facts: list[dict],
         evidence: list[dict | None], limitations: list[str] = (), signals: list[str] = (),
         involvement: dict | None = None, validity: list[str] = ()) -> dict:
    m = env.tl.data.match
    evidence = [e for e in evidence if e]
    primary = [e for e in evidence if e["role"] == "primary"] or [e for e in evidence if e["role"] == "benchmark"]
    tiers = [e["tier"] for e in primary if usable(e)]
    order = ("limited", "standard", "stronger")
    quality = max(tiers, key=order.index) if tiers else ("insufficient" if primary else "factual")
    key = json.dumps([m["match_id"], g.key, g.revision, list(g.ctx), ip.INTEL_POLICY_VERSION,
                      env.hist.dataset_version], default=str)
    lims = list(dict.fromkeys([*limitations, *(lim for e in evidence for lim in e["limitations"])]))
    sig = list(dict.fromkeys(signals))
    i = env.st.cur
    return {
        "id": "ic_" + hashlib.sha256(key.encode()).hexdigest()[:20],
        "match_id": m["match_id"], "position": env.position, "cutoff": env.ctx.cutoff.isoformat(),
        "category": g.category, "subject": subject,
        "trigger": {"type": g.why, "position": g.trigger_position, "event_id": g.trigger_event,
                    "first_position": g.first_position},
        "facts": facts, "headline": headline, "explanation": explanation,
        "evidence": evidence, "quality": quality,
        "scope": next((e["scope"] for e in primary if usable(e)), None),
        "limitations": lims,
        "related": {"player_ids": subject.get("player_ids", []), "team_ids": subject.get("team_ids", [])},
        "relevance": {"innings": g.innings, "phase": env.ctx.phase, "format": env.fmt,
                      "competition": env.ctx.competition, "involvement": involvement or {}},
        "significance": {"signals": sig, "level": "high" if set(sig) & ip.HIGH_SIGNALS else "medium" if sig else "low"},
        "lifecycle": {"status": "updated" if g.revision > 1 else "active", "group_key": g.key,
                      "revision": g.revision, "context_key": list(g.ctx)},
        "dedupe_key": f"{g.key}#{g.revision}",
        "validity": {"innings": g.innings, "conditions": list(validity),
                     "facts_as_of": {"position": env.position, "event_id": env.event_id,
                                     "score": None if i is None else f"{i.runs}/{i.wickets}",
                                     "overs": None if i is None else env.overs(i.legal_balls)}},
        "deterministic_text": True,
    }


def _team_subject(env: Env, n: int | None, label: str) -> dict:
    i = env.st.innings[n - 1] if n else None
    teams = [i.batting_team_id, i.bowling_team_id] if i else [env.tl.data.match["team1_id"], env.tl.data.match["team2_id"]]
    return {"kind": "team", "label": label, "team_ids": teams, "player_ids": []}


def _player_subject(env: Env, pid: str, team: str | None) -> dict:
    return {"kind": "player", "label": env.name(pid), "player_ids": [pid], "team_ids": [team] if team else []}


def _spread(ref: dict, unit: str = "") -> str:
    return (f"median {pct(ref, 'p50')}{unit} (middle half {pct(ref, 'p25')}–{pct(ref, 'p75')}{unit}, "
            f"p10–p90 {pct(ref, 'p10')}–{pct(ref, 'p90')}{unit})")


# ============================================================================================================
# I5 — match intelligence
# ============================================================================================================
def b_preview(env: Env, g: Group) -> dict:
    m = env.tl.data.match
    t = m["team_names"]
    ref = compare(env.hist, "First-innings totals", "team.innings_total",
                  env.ladder("team.innings_total", {"innings": 1}, venue=True))
    toss = (f"{t.get(m['toss_winner_team_id'])} won the toss and chose to {m['toss_decision']}"
            if m["toss_winner_team_id"] else "toss not recorded")
    head = f"{t[m['team1_id']]} v {t[m['team2_id']]}: {toss}."
    expl = "Pre-match facts only."
    if usable(ref):
        head += f" Historical first-innings totals: {_spread(ref)}."
        expl = f"Venue and competition history, not today's pitch: {sample_text(ref)}.{caution(ref)}"
    return make(env, g, subject=_team_subject(env, None, "Match"), headline=head, explanation=expl,
                facts=[_fact("Toss", toss), _fact("Venue", m.get("venue_source_name"))], evidence=[ref],
                signals=["match_start"], validity=["before the first ball"])


def b_target(env: Env, g: Group) -> dict:
    total, i = env.st.innings[0].runs, env.st.cur
    ref = compare(env.hist, "First-innings totals compared with this total", "team.innings_total",
                  env.ladder("team.innings_total", {"innings": 1, "score": total}, venue=True))
    head = f"Target {i.target_runs} from {env.overs(i.max_legal_balls)} overs."
    expl = "The target is a live fact."
    if usable(ref):
        head += (f" {value(ref, 'share_at_or_below_score_pct')}% of {value(ref, 'innings')} eligible first innings "
                 f"finished at or below {total}; {_spread(ref)}.")
        expl = f"Historical first-innings totals ({sample_text(ref)}).{caution(ref)} Not a prediction of the chase."
    return make(env, g, subject=_team_subject(env, 2, "Chase target"), headline=head, explanation=expl,
                facts=[_fact("First-innings total", total), _fact("Target", i.target_runs)], evidence=[ref],
                signals=["innings_start"], validity=["second innings in progress"])


def b_checkpoint(env: Env, g: Group) -> dict:
    s, n = g.snapshot, g.innings
    k, runs, wk = s["over"], s["runs"], s["wickets"]
    ph = env.st.cfg.phase_for_over(k - 1)
    ref = compare(env.hist, "Score at this checkpoint", "team.checkpoint",
                  env.ladder("team.checkpoint", {"innings": n, "over": k, "score": runs}, venue=True))
    refw = compare(env.hist, "Score at this checkpoint, comparable wickets", "team.checkpoint",
                   env.ladder("team.checkpoint", {"innings": n, "over": k, "score": runs, "wickets": wk,
                                                  "wickets_band": 1}, venue=False), role="supporting")
    bench = compare(env.hist, "Team run rate in this phase", "phase.benchmark",
                    env.ladder("phase.benchmark", {"phase": ph.key, "innings": n}, venue=False), role="supporting")
    i = env.st.innings[n - 1]
    cur_ph = i.phases.get(ph.key)
    head = f"After {k} overs: {runs}/{wk}."
    expl = f"Checkpoint = end of over {k}; the live score is {i.runs}/{i.wickets} ({env.overs(i.legal_balls)} ov)."
    if usable(ref):
        head += (f" In {value(ref, 'reached_checkpoint')} innings that reached over {k}, {_spread(ref)}; "
                 f"{value(ref, 'share_at_or_below_current_pct')}% were at or below {runs}.")
        expl += (f" {sample_text(ref)}.{caution(ref)} {value(ref, 'ended_before_checkpoint')} innings ended before "
                 f"over {k} and are not in the distribution. Above or below the median is a position in past "
                 f"innings, not a verdict on this score.")
    if usable(refw):
        expl += (f" With {wk}±1 wickets down: {value(refw, 'share_at_or_below_current_pct')}% of "
                 f"{value(refw, 'comparable_innings')} innings at or below {runs} (median {pct(refw, 'p50')}; "
                 f"{refw['scope']}).")
    if usable(bench) and cur_ph:
        rr = cv.run_rate(cur_ph["runs"], cur_ph["legal_balls"], env.st.bpo)
        expl += (f" {_phase_label(env, ph.key).capitalize()} so far: {_fmt(rr, 2)} runs per over; historical "
                 f"team rate in this phase {value(bench, 'team_run_rate')} ({bench['scope']}).")
    return make(env, g, subject=_team_subject(env, n, f"Innings {n} scoring"), headline=head, explanation=expl,
                facts=[_fact(f"Score after over {k}", f"{runs}/{wk}", "live"),
                       _fact("Live score", f"{i.runs}/{i.wickets} ({env.overs(i.legal_balls)} ov)")],
                evidence=[ref, refw, bench], signals=["over_completed"],
                validity=[f"until over {k + 1} completes"])


def b_outlook(env: Env, g: Group) -> dict:
    s = g.snapshot
    k, runs, wk = s["over"], s["runs"], s["wickets"]
    ref = compare(env.hist, "Runs added after this checkpoint (first innings)", "team.remaining_runs",
                  env.ladder("team.remaining_runs", {"over": k, "wickets": wk, "wickets_band": 1}, venue=True))
    left = env.ctx.last_over * env.st.bpo - k * env.st.bpo
    head = f"First-innings outlook from {runs}/{wk} after {k} overs ({left} balls left)."
    expl = "No comparable historical innings with enough data; no scenario is shown."
    if usable(ref):
        sc = {p: runs + pct(ref, p) for p in ("p10", "p25", "p50", "p75", "p90")}
        head += (f" Comparable innings added a median {pct(ref, 'p50')} more runs: historical scenarios "
                 f"{sc['p25']}–{sc['p75']} (middle half), {sc['p10']}–{sc['p90']} (p10–p90).")
        expl = (f"Descriptive historical scenarios, not a prediction or a calibrated interval: {sample_text(ref)}."
                f"{caution(ref)} {value(ref, 'all_out')} of those innings were later bowled out (included).")
    return make(env, g, subject=_team_subject(env, 1, "First-innings outlook"), headline=head, explanation=expl,
                facts=[_fact(f"Score after over {k}", f"{runs}/{wk}")], evidence=[ref], signals=["over_completed"],
                validity=[f"until over {k + 1} completes", "first innings"])


def classify(ref: dict | None) -> tuple[str, str]:
    """(class, rule applied). 'uncertain' unless the evidence is Standard+ and its interval is narrow enough."""
    if not usable(ref) or ref["tier"] not in ip.CLASSIFY_MIN_TIERS:
        return "uncertain", "evidence below Standard"
    u, p = ref["uncertainty"] or {}, value(ref, "success_pct")
    if p is None or u.get("lower_pct") is None:
        return "uncertain", "no decisive results"
    if u["upper_pct"] - u["lower_pct"] > ip.CLASSIFY_MAX_INTERVAL_WIDTH:
        return "uncertain", f"interval wider than {ip.CLASSIFY_MAX_INTERVAL_WIDTH:.0f} points"
    label = next(lab for lo, lab in ip.CHASE_CLASSES if p >= lo)
    return label, "historical share of decisive results, uncalibrated bands (intel/policy.py)"


def _outcome_text(ref: dict, side: str) -> str:
    v, u = ref["values"], ref["uncertainty"] or {}
    return (f"the {side} won {v['successes']} of {v['decisive_results']} decisive results ({v['success_pct']}%, "
            f"95% Wilson interval {u.get('lower_pct')}–{u.get('upper_pct')}%), with {v['ties']} ties "
            f"({v['success_pct_of_all']}% of all {v['matches']})")


def _ranges(ref: dict) -> str:
    r = ref.get("matched_ranges") or {}
    names = {"rr": "runs required", "br": "balls remaining", "wih": "wickets in hand"}
    return "; ".join(f"{names[k]} {a}–{b}" for k, (a, b) in r.items() if a is not None)


def _resources(env: Env) -> tuple[list[str], list[tuple[str, int]]]:
    """(known batters yet to bat, [(bowler, quota balls left)]) from facts revealed so far."""
    st, i = env.st, env.st.cur
    yet = [pid for pid, r in st.roster.items()
           if r["team_id"] == i.batting_team_id and not r["replaced"] and pid not in i.batters]
    quota = [(pid, st.cfg.bowler_quota_balls - b.legal_balls) for pid, b in i.bowlers.items()]
    return yet, quota


def b_chase(env: Env, g: Group) -> dict:
    s, i = g.snapshot, env.st.cur
    ref = compare(env.hist, "Comparable chase states", "chase.state",
                  matching.chase_ladder(env.ctx, s["runs_required"], s["balls_remaining"], s["wickets"], s["phase"]))
    bench = compare(env.hist, "Historical chasing run rate in this phase", "phase.benchmark",
                    env.ladder("phase.benchmark", {"phase": s["phase"], "innings": 2}, venue=False), role="supporting")
    label, rule = classify(ref)
    wih = 10 - s["wickets"]
    asof = "" if s["legal_balls"] == i.legal_balls and s["wickets"] == i.wickets else \
        f" (comparison as at {env.overs(s['legal_balls'])} overs)"
    head = f"Needing {s['runs_required']} from {s['balls_remaining']} balls (required rate {_fmt(s['rrr'], 2)}) " \
           f"with {wih} wickets in hand{asof}."
    expl = "Historical comparison unavailable: too few comparable chases."
    if usable(ref):
        head += f" In comparable chases, {_outcome_text(ref, 'chasing side')}."
        if label != "uncertain":
            head += f" Historically {label}."
        expl = (f"{ref['selected_label']}: {sample_text(ref)}.{caution(ref)} Matched states: {_ranges(ref)}. "
                f"Classification: {label} ({rule}). A past frequency, not a win probability.")
    if usable(bench):
        expl += f" Chasing sides historically scored {value(bench, 'team_run_rate')} per over in this phase."
    fp = env.fp
    done = sorted(i.overs.items())[-fp.window_overs:] if i.overs else []
    recent = sum(o["runs"] for _, o in done)
    yet, quota = _resources(env)
    facts = [_fact("Runs required", i.target_runs - i.runs if i.target_runs else None),
             _fact("Balls remaining", max(0, i.max_legal_balls - i.legal_balls)),
             _fact("Required rate", cv.run_rate(max(0, i.target_runs - i.runs), max(1, i.max_legal_balls - i.legal_balls),
                                                env.st.bpo)),
             _fact("Wickets in hand", 10 - i.wickets),
             _fact(f"Runs in the last {len(done)} recorded overs", recent),
             _fact("Known XI players yet to bat", len(yet)),
             _fact("Bowlers with quota left (quota is a limit, not a plan)",
                   ", ".join(f"{env.name(p)} {env.overs(q)}" for p, q in quota if q > 0) or "none known")]
    sig = ["chase_pressure"] if s["balls_remaining"] <= fp.pressure_balls or (s["rrr"] or 0) >= fp.pressure_rrr else []
    return make(env, g, subject=_team_subject(env, 2, "Chase"), headline=head, explanation=expl, facts=facts,
                evidence=[ref, bench], signals=["chase_update", *sig],
                limitations=["Bowling quota remaining does not confirm who will bowl.",
                             "Batting order of players yet to bat is not known before they arrive."],
                validity=["until the next completed over or wicket"])


def b_final_over(env: Env, g: Group) -> dict:
    s = g.snapshot
    fo = {"runs_required": s["runs_required"], "balls_remaining": s["balls_remaining"],
          "runs_band": matching.policy.BANDS[env.fmt].final_over_runs, "last_over": env.ctx.last_over}
    ref = compare(env.hist, "Final over: defending side, comparable requirement", "final_over.defence",
                  env.ladder("final_over.defence", fo, venue=True))
    head = f"Final over: {s['runs_required']} needed from {s['balls_remaining']} balls."
    expl = "Too few comparable final overs for a historical comparison."
    if usable(ref):
        head += f" Defending sides in comparable final overs: {_outcome_text(ref, 'defending side')}."
        expl = f"Team outcomes ({sample_text(ref)}).{caution(ref)} Matched: {_ranges(ref)}. Not a win probability."
    return make(env, g, subject=_team_subject(env, 2, "Final over"), headline=head, explanation=expl,
                facts=[_fact("Runs required", s["runs_required"]), _fact("Balls remaining", s["balls_remaining"])],
                evidence=[ref], signals=["final_over"], validity=["final over, until the next delivery"])


def b_progression(env: Env, g: Group) -> dict:
    s, n, cat = g.snapshot, g.innings, g.category
    sig = [cat.rsplit(".", 1)[-1]]
    if cat.endswith("partnership"):
        a, b = (env.name(x) for x in s["batters"])
        head = f"Partnership of {s['runs']} off {s['legal_balls']} balls for wicket {s['wicket']} ({a}, {b})."
        expl = "Contributions: " + ", ".join(f"{env.name(k)} {v}" for k, v in s["contributions"].items()) + "."
        if s["milestone"] >= 100:
            sig.append("century")
    elif cat.endswith("required_rate_change"):
        head = (f"Required rate moved from {_fmt(s['rrr_then'], 2)} to {_fmt(s['rrr_now'], 2)} over overs "
                f"{s['from_over']}–{s['checkpoint_over']}.")
        expl = (f"Needed {s['need_then']} from {s['left_then']} balls; then {s['need_now']} from {s['left_now']} "
                f"(window {s['window']['runs']} runs, {s['window']['wickets']} wickets).")
    else:
        w, bf = s["window"], s["before"]
        span = f"overs {s['from_over']}–{s['checkpoint_over']}"
        if cat.endswith("wicket_cluster"):
            head = f"{w['wickets']} wickets in {span}."
        elif cat.endswith("rapid_scoring"):
            head = f"Scoring accelerated: {w['runs']} runs in {span} ({_fmt(s['window_rr'], 2)} per over)."
        else:
            head = f"Scoring slowed: {w['runs']} runs in {span} ({_fmt(s['window_rr'], 2)} per over)."
        expl = (f"Before: {bf['runs']}/{bf['wickets']} in {s['checkpoint_over'] - s['window_overs']} overs "
                f"({_fmt(s['before_rr'], 2)} per over); window: {w['runs']}/{w['wickets']}. A before-and-after "
                f"comparison, not a momentum score or a cause.")
    return make(env, g, subject=_team_subject(env, n, "Match progression"), headline=head, explanation=expl,
                facts=[_fact("Window (overs)", s.get("window_overs"))] if "window_overs" in s else [],
                evidence=[], signals=sig, validity=["while the condition holds at completed overs"])


def b_phase(env: Env, g: Group) -> dict:
    s, n = g.snapshot, g.innings
    prev = [p for k, p in s["phases"].items() if k != s["phase"]]
    head = f"{_phase_label(env, s['phase']).capitalize()} under way."
    expl = "; ".join(f"{p['label']}: {p['runs']}/{p['wickets']} "
                     f"({_fmt(cv.run_rate(p['runs'], p['legal_balls'], env.st.bpo), 2)} per over)" for p in prev) \
        or "First phase of the innings."
    return make(env, g, subject=_team_subject(env, n, "Phase"), headline=head, explanation=expl, facts=[],
                evidence=[], signals=["phase_transition"] + (["death_phase"] if s["phase"] == "death" else []),
                validity=["until the phase ends"])


def b_resources(env: Env, g: Group) -> dict:
    i = env.st.cur
    yet, quota = _resources(env)
    left = max(0, i.max_legal_balls - i.legal_balls)
    used = [f"{env.name(p)} {env.overs(q)}" for p, q in quota if q > 0]
    done = [env.name(p) for p, q in quota if q <= 0]
    head = f"{10 - i.wickets} wickets in hand; {left} balls left."
    expl = (f"Known players yet to bat ({len(yet)}): {', '.join(env.name(p) for p in yet) or 'none known'}. "
            f"Bowlers used with quota left: {', '.join(used) or 'none'}"
            + (f"; quota complete: {', '.join(done)}" if done else "") + ".")
    lims = ["Players yet to bat come from the inferred starting XI and replacements revealed so far; the batting "
            "order is not known in advance."]
    if env.ctx.competition == "ipl":
        lims.append("IPL substitutes (Impact Player) may still be introduced; they appear only when revealed.")
    lims.append("Quota remaining is a limit, not confirmation that a bowler will bowl again; unused bowlers are not "
                "listed because future bowling involvement is unknown.")
    return make(env, g, subject=_team_subject(env, i.number, "Resources"), headline=head, explanation=expl,
                facts=[_fact("Wickets in hand", 10 - i.wickets), _fact("Balls left", left),
                       _fact("Known yet to bat", len(yet))],
                evidence=[], limitations=lims, signals=["resource_change"] if g.revision > 1 else [],
                validity=["until the next wicket or a bowler completes their quota"])


def b_innings_complete(env: Env, g: Group) -> dict:
    n = g.innings
    i = env.st.innings[n - 1]
    ref = None
    head = f"Innings {n} complete: {i.runs}/{i.wickets} ({env.overs(i.legal_balls)} ov), " \
           f"{(i.end_reason or '').replace('_', ' ')}."
    expl = "Final innings facts."
    if n == 1:
        ref = compare(env.hist, "First-innings totals", "team.innings_total",
                      env.ladder("team.innings_total", {"innings": 1, "score": i.runs}, venue=True))
        if usable(ref):
            expl = (f"{value(ref, 'share_at_or_below_score_pct')}% of eligible first innings finished at or below "
                    f"{i.runs} ({sample_text(ref)}; {_spread(ref)}).{caution(ref)}")
    return make(env, g, subject=_team_subject(env, n, f"Innings {n}"), headline=head, explanation=expl,
                facts=[_fact("Total", f"{i.runs}/{i.wickets}")], evidence=[ref], signals=["innings_complete"],
                validity=["innings closed"])


def b_match_complete(env: Env, g: Group) -> dict:
    r = env.st.result or {}
    return make(env, g, subject=_team_subject(env, None, "Result"), headline=r.get("text", "Match complete."),
                explanation="Result revealed at the final event.", facts=[_fact("Result", r.get("text"))],
                evidence=[], signals=["match_complete"], validity=["match complete"])
