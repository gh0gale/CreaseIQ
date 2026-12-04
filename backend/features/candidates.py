"""Shared intelligence-candidate contract for F3 (match) and F4 (player) intelligence.

Every F3/F4 builder receives an `Env` (replay timeline, trigger trace, history service, cursor) and returns one
candidate built by `make()`: verified live facts from the replay state, evidence references summarised by `compare()`
(HistoryService, never raw SQL here), deterministic fallback wording, limitations, relevance and significance signals,
lifecycle and validity. Withheld (insufficient) evidence never contributes numbers to the wording.

Order in this file: Env -> wording helpers -> make() -> evidence references -> phase benchmark helpers.
"""
from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass

from features import policy as ip
from features.triggers import Group, Trace
from shared.cricket.config import balls_to_overs_display
from shared.history import matching
from shared.history.metrics import METRICS
from shared.history.service import EvidenceNotFound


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


def fmt_value(v, d: int = 1) -> str:
    if v is None:
        return "n/a"
    return f"{v:.{d}f}" if isinstance(v, float) else str(v)


def phase_label(env: Env, key: str | None) -> str:
    p = next((p for p in env.st.cfg.phases if p.key == key), None)
    return f"{p.key} phase ({p.label.lower()})" if p else "unknown phase"


def fact(label: str, val, kind: str = "live") -> dict:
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


def team_subject(env: Env, n: int | None, label: str) -> dict:
    i = env.st.innings[n - 1] if n else None
    teams = [i.batting_team_id, i.bowling_team_id] if i else [env.tl.data.match["team1_id"], env.tl.data.match["team2_id"]]
    return {"kind": "team", "label": label, "team_ids": teams, "player_ids": []}


def player_subject(env: Env, pid: str, team: str | None) -> dict:
    return {"kind": "player", "label": env.name(pid), "player_ids": [pid], "team_ids": [team] if team else []}


def spread_text(ref: dict, unit: str = "") -> str:
    return (f"median {pct(ref, 'p50')}{unit} (middle half {pct(ref, 'p25')}–{pct(ref, 'p75')}{unit}, "
            f"p10–p90 {pct(ref, 'p10')}–{pct(ref, 'p90')}{unit})")


# ---- evidence references --------------------------------------------------------------------------------
# The ordinary payload carries the selected evidence only (values withheld unless the tier is usable); the full
# ladder stays available through /api/replay/{id}/analysis and the evidence id.
PCTS = ("p10", "p25", "p50", "p75", "p90")


def _summary(ev: dict, label: str, relaxed: list[str], role: str, title: str, considered: int, usable: bool) -> dict:
    c = ev.get("combined") or {}
    parts = ev.get("by_competition") or {}
    return {
        "evidence_id": ev["id"], "metric_id": ev["metric_id"], "analysis": title, "role": role,
        "status": "selected" if usable else "insufficient", "selected_label": label if usable else None,
        "candidates_considered": considered, "tier": ev["tier"] if usable else "insufficient",
        "subject": ev["subject"], "scope": ev["scope_text"], "competitions": ev["competitions"], "relaxed": relaxed,
        "observations": c.get("observations", 0), "observation_unit": c.get("observation_unit"),
        "distinct_matches": c.get("distinct_matches", 0), "date_range": c.get("date_range"),
        "by_competition": ({k: {"tier": b["tier"], "observations": b["observations"],
                                "distinct_matches": b["distinct_matches"]} for k, b in parts.items()}
                           if len(parts) > 1 else {}),
        "values": c.get("values") if usable else None,
        "distribution": (c.get("distribution") or {}).get("percentiles") if usable else None,
        "uncertainty": c.get("uncertainty") if usable else None,
        "matched_ranges": c.get("matched_ranges") if usable else None,
        "binary_label": ev.get("binary_label"),
        "limitations": ev["limitations"], "recovery": ev.get("recovery"),
    }


def compare(hist, title: str, metric_id: str, candidates: list, role: str = "primary") -> dict | None:
    """Selected evidence (most specific usable candidate), or the broadest candidate's counts when none is usable."""
    if not candidates:
        return None
    idx, evs = hist.compare(metric_id, candidates)
    if idx is not None:
        c = candidates[idx]
        return _summary(evs[idx], c.label, list(c.relaxed), role, title, len(candidates), True)
    valid = [i for i, e in enumerate(evs) if e["tier"] != "invalid"]
    i = valid[-1] if valid else len(evs) - 1
    return _summary(evs[i], candidates[i].label, list(candidates[i].relaxed), role, title, len(candidates), False)


def usable(ref: dict | None) -> bool:
    return bool(ref) and ref["status"] == "selected" and ref["tier"] in ip.USABLE_TIERS


def sample_text(ref: dict) -> str:
    """'95 balls, 16 matches, IPL, matches completed before 2025-04-07 (standard)'."""
    unit = ref["observation_unit"] or "observations"
    s = f"{ref['observations']} {unit}"
    if unit not in ("matches",):
        s += f", {ref['distinct_matches']} matches"
    return f"{s}; {ref['scope']} ({ref['tier']} evidence)"


def caution(ref: dict) -> str:
    return " Limited sample: descriptive only." if ref and ref["tier"] == "limited" else ""


def value(ref: dict | None, key: str):
    return None if not usable(ref) else (ref["values"] or {}).get(key)


def pct(ref: dict | None, key: str):
    return None if not usable(ref) or not ref["distribution"] else ref["distribution"].get(key)


def ai_evidence(e: dict, hist) -> dict:
    """One evidence reference prepared for an AI evidence package (F5 explanations, F6 summaries): eligibility per
    metric, exact values, sample, scope, uncertainty and the numerator/denominator from the evidence record."""
    if not usable(e):                                 # per-metric eligibility: withheld evidence carries no values
        return {"evidence_id": e["evidence_id"], "status": "withheld", "reason": "sample below the reliability minimum",
                "analysis": e["analysis"]}
    m = METRICS.get(e["metric_id"])
    out = {"evidence_id": e["evidence_id"], "subject": e.get("subject"), "metric": m.label if m else e["metric_id"],
           "observation_unit": e["observation_unit"], "analysis": e["analysis"], "role": e["role"],
           "selected_comparison": e["selected_label"], "scope": e["scope"], "competitions": e["competitions"],
           "broadened_filters": e["relaxed"], "observations": e["observations"],
           "distinct_matches": e["distinct_matches"],
           "date_range": [str(d) for d in e["date_range"]] if e["date_range"] else None, "tier": e["tier"],
           "values": _round(e["values"]), "percentiles": _round(e["distribution"]), "uncertainty": e["uncertainty"],
           "matched_ranges": e["matched_ranges"]}
    try:
        block = (hist.cached(e["evidence_id"]).get("combined") or {})
        out["totals"] = block.get("totals")
        if block.get("denominator") is not None:
            out["numerator"], out["denominator"] = block.get("numerator"), block.get("denominator")
    except EvidenceNotFound:
        pass                                          # evicted: the summary values above remain authoritative
    return out


def _round(d):
    return None if d is None else {k: (round(v, 3) if isinstance(v, float) else v) for k, v in d.items()}


# ---- phase benchmarks (F4 contribution: batting and bowling) ------------------------------------------
def exposure_by_phase(env: Env, innings: int, pick) -> dict[str, list[int]]:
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


def phase_benchmarks(env: Env, n: int, phases) -> dict[str, dict]:
    return {ph: compare(env.hist, f"All players, {ph} phase", "phase.benchmark",
                        env.ladder("phase.benchmark", {"phase": ph, "innings": n}, venue=False), role="benchmark")
            for ph in phases}
