"""Evidence references for intelligence candidates. Wraps HistoryService.compare: the ordinary payload carries the
selected evidence only (values withheld unless the tier is usable); the full ladder stays available through
/api/replay/{id}/analysis and the evidence id."""
from __future__ import annotations

from intel.policy import USABLE_TIERS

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
    return bool(ref) and ref["status"] == "selected" and ref["tier"] in USABLE_TIERS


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
