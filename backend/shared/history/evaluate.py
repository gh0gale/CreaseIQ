"""Evaluate one metric over one scope: per-competition and combined aggregates, reliability tier, uncertainty and the
evidence record (I4 + evidence contract). All numbers come from DuckDB aggregation of summed numerators/denominators.
"""
from __future__ import annotations

import hashlib
import json
import math
import re

from shared.history import policy
from shared.history.metrics import Metric
from shared.history.scope import Scope, matches_cte

PERCENTILES = (0.1, 0.25, 0.5, 0.75, 0.9)
_PARAM = re.compile(r"\$(\w+)")


def bind(sql: str, params: dict) -> dict:
    """Only the named parameters the statement uses (DuckDB rejects unused names)."""
    used = set(_PARAM.findall(sql))
    return {k: v for k, v in params.items() if k in used}


def statement(metric: Metric, scope: Scope, params: dict, select: str) -> tuple[str, dict]:
    hm, hp = matches_cte(scope)
    sql = f"WITH {hm}, obs AS ({metric.obs_sql}) {select}"
    return sql, bind(sql, {**hp, **params})


def wilson(successes: int, n: int, z: float = policy.Z95) -> tuple[float, float] | None:
    if n <= 0:
        return None
    p = successes / n
    den = 1 + z * z / n
    centre = (p + z * z / (2 * n)) / den
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return max(0.0, centre - half), min(1.0, centre + half)


def tier_for(metric: Metric, count: int, matches: int) -> str:
    (lo, std, strong), _unit = policy.THRESHOLDS[metric.family]
    tier = sum(count >= t for t in (lo, std, strong))
    if metric.unit in ("delivery", "over"):  # clustered observations: distinct matches cap the tier
        tier = min(tier, sum(matches >= t for t in policy.MIN_DISTINCT_MATCHES))
    return policy.TIERS[tier]


def evidence_id(dataset_version: str, metric: Metric, scope: Scope, params: dict) -> str:
    key = {"dataset": dataset_version, "metric": metric.id, "metric_version": metric.version,
           "policy": policy.POLICY_VERSION, "scope": scope.key(), "params": params}
    return "ev_" + hashlib.sha256(json.dumps(key, sort_keys=True, default=str).encode()).hexdigest()[:24]


def _aggregate(db, metric: Metric, scope: Scope, params: dict) -> dict[str | None, dict]:
    """Rows keyed by competition_id; key None = combined. GROUPING SETS keeps distinct matches exact for both."""
    cols = [f"coalesce(sum({f}), 0)::BIGINT AS {f}" for f in metric.sums]
    cols += [f"min({f}) AS {f}__min, max({f}) AS {f}__max" for f in metric.ranges]
    # Distinct matches count only matches with observations in the denominator (e.g. balls faced, not non-striker rows).
    eligible = f" FILTER (WHERE {metric.count_field} > 0)" if metric.count_field else ""
    sql, bound = statement(metric, scope, params, f"""
        SELECT competition_id, grouping(competition_id) AS g, count(*) AS n_rows,
               count(DISTINCT match_id){eligible} AS matches,
               min(start_date){eligible} AS first_date, max(start_date){eligible} AS last_date{''.join(', ' + c for c in cols)}
        FROM obs GROUP BY GROUPING SETS ((competition_id), ())""")
    out = {}
    for r in db.query(sql, bound):
        out[None if r.pop("g") else r["competition_id"]] = r
    return out


def _distribution(db, metric: Metric, scope: Scope, params: dict) -> dict[str | None, dict]:
    f = metric.dist_field
    sql, bound = statement(metric, scope, params, f"""
        SELECT competition_id, grouping(competition_id) AS g, quantile_disc({f}, {list(PERCENTILES)}) AS q,
               min({f}) AS min, max({f}) AS max, avg({f}) AS mean
        FROM obs GROUP BY GROUPING SETS ((competition_id), ())""")
    out = {}
    for r in db.query(sql, bound):
        if r["q"] is None:      # every observation has a null value (e.g. no innings reached a checkpoint)
            out[None if r["g"] else r["competition_id"]] = None
            continue
        out[None if r["g"] else r["competition_id"]] = {
            "percentiles": {f"p{int(p * 100)}": v for p, v in zip(PERCENTILES, r["q"], strict=True)},
            "min": r["min"], "max": r["max"], "mean": round(r["mean"], 2) if r["mean"] is not None else None,
            "note": "Spread of past outcomes (percentiles), not a confidence interval."}
    return out


def _histogram(db, metric: Metric, scope: Scope, params: dict) -> list[dict]:
    weight = f"sum({metric.count_field})" if metric.count_field else "count(*)"
    sql, bound = statement(metric, scope, params,
                           f"SELECT category, {weight}::BIGINT AS n FROM obs GROUP BY category ORDER BY category")
    rows = db.query(sql, bound)
    total = sum(r["n"] for r in rows)
    return [{"category": r["category"], "count": r["n"], "pct": round(100 * r["n"] / total, 1) if total else None}
            for r in rows]


def _excluded_by_quality(db, scope: Scope) -> tuple[int, dict[str, int]]:
    """(matches excluded, matches per reason). A match can carry several reasons, so the counts may overlap."""
    if not scope.exclude_reasons:
        return 0, {}
    base = Scope(**{**scope.__dict__, "exclude_reasons": ()})
    hm, hp = matches_cte(base)
    sql = f"""WITH {hm} SELECT r, grouping(r) AS g, count(DISTINCT hm.match_id) AS n
              FROM hm JOIN matches m USING (match_id), unnest(m.replay_ineligibility_reasons) AS t(r)
              WHERE list_contains($q_reasons, r) GROUP BY GROUPING SETS ((r), ())"""
    rows = db.query(sql, bind(sql, {**hp, "q_reasons": list(scope.exclude_reasons)}))
    total = next((x["n"] for x in rows if x["g"]), 0)
    return total, {x["r"]: x["n"] for x in rows if not x["g"]}


def recovery_query(metric: Metric, scope: Scope, params: dict) -> dict | None:
    """The typed POST /api/history/query body that recomputes this evidence (same id) after cache eviction."""
    if scope.cutoff is None or not scope.exclude_match_id:
        return None
    return {"metric_id": metric.id, "params": {k: v for k, v in params.items() if v is not None},
            "anchor_match_id": scope.exclude_match_id, "competitions": list(scope.competitions), "era": scope.era,
            "opposition_class": scope.opposition_class, "at_anchor_venue": scope.venue_id is not None}


def _block(metric: Metric, row: dict | None, params: dict, dist: dict | None) -> dict:
    """Counts, tier, values and uncertainty for one aggregate row. Values are withheld when insufficient."""
    row = row or {"n_rows": 0, "matches": 0, "first_date": None, "last_date": None, **{f: 0 for f in metric.sums}}
    count = row[metric.count_field] if metric.count_field else row["n_rows"]
    tier = tier_for(metric, count, row["matches"])
    block = {"observations": count, "observation_unit": policy.THRESHOLDS[metric.family][1],
             "rows": row["n_rows"], "distinct_matches": row["matches"],
             "date_range": [row["first_date"], row["last_date"]] if row["first_date"] else None,
             "totals": {f: row[f] for f in metric.sums}, "tier": tier, "values": None, "distribution": None,
             "uncertainty": None}
    if tier == "insufficient":
        return block
    block["values"] = metric.values(row, params)
    block["distribution"] = dist
    if metric.ranges:
        block["matched_ranges"] = {f: [row[f"{f}__min"], row[f"{f}__max"]] for f in metric.ranges}
    if metric.binary:
        s, t, f = (row[x] for x in metric.binary)
        ci = wilson(s, s + f)
        block["numerator"], block["denominator"] = s, s + f
        block["uncertainty"] = None if ci is None else {
            "method": "Wilson score interval, 95%", "lower_pct": round(100 * ci[0], 1), "upper_pct": round(100 * ci[1], 1),
            "excluded_ties": t, "outcome": metric.binary_label,
            "denominator": f"decisive results: {s} {metric.binary_label} + {f} not = {s + f} ({t} ties excluded)",
            "note": "Uncertainty of a past frequency; not a probability for the current match."}
    elif metric.unit in ("delivery", "over"):
        block["uncertainty"] = {"method": "none", "note": "No interval: observations are clustered within matches; "
                                                         "the tier reflects sample size and distinct matches."}
    else:
        block["uncertainty"] = {"method": "none", "note": "No interval is given; the tier reflects sample size."}
    return block


def evaluate(db, dataset_version: str, metric: Metric, scope: Scope, params: dict) -> dict:
    """Evidence record for metric x scope x params (params already validated by Metric.validate)."""
    ev = {"id": evidence_id(dataset_version, metric, scope, params), "metric_id": metric.id,
          "metric_version": metric.version, "metric_label": metric.label, "policy_version": policy.POLICY_VERSION,
          "dataset_version": dataset_version, "subject": metric.subject(params), "params": params,
          "unit": metric.unit, "cutoff": scope.cutoff.isoformat() if scope.cutoff else None,
          "competitions": list(scope.competitions), "filters": scope.key(), "scope_text": scope.describe(),
          "relaxed": [], "limitations": list(metric.limitations), "binary_label": metric.binary_label or None,
          "recovery": recovery_query(metric, scope, params)}
    if len(scope.competitions) > 1 and metric.pooling != "t20_individual":
        ev.update(tier="invalid", combined=None, by_competition={}, histogram=None, exclusions={},
                  invalid_reason="This metric depends on team, venue or match context and is never pooled across "
                                 "competitions.")
        return ev
    agg = _aggregate(db, metric, scope, params)
    dist = _distribution(db, metric, scope, params) if metric.dist_field else {}
    combined = _block(metric, agg.get(None), params, dist.get(None))
    ev["by_competition"] = {c: _block(metric, agg.get(c), params, dist.get(c)) for c in scope.competitions}
    ev["combined"] = combined
    ev["tier"] = combined["tier"]
    ev["histogram"] = _histogram(db, metric, scope, params) if metric.hist_field and combined["tier"] != "insufficient" \
        else None
    excluded, by_reason = _excluded_by_quality(db, scope)
    ev["exclusions"] = {
        "replay_match": scope.exclude_match_id,
        "rule": "Only matches that ended strictly before the cutoff date (same-day matches excluded).",
        "data_quality_reasons": list(scope.exclude_reasons),
        "matches_excluded_for_data_quality": excluded, "excluded_by_reason": by_reason}
    if len(scope.competitions) > 1:
        ev["limitations"].append("IPL and T20I observations are combined; per-competition contributions are shown.")
    if combined["tier"] == "limited":
        ev["limitations"].append("Limited sample: treat as indicative only.")
    if combined["tier"] == "insufficient":
        ev["limitations"].append("Insufficient sample: values are withheld.")
    return ev


def sources(db, metric: Metric, scope: Scope, params: dict, page: int, size: int) -> dict:
    """Paginated source matches behind an evidence record (most recent first)."""
    size = max(1, min(size, policy.MAX_SOURCE_PAGE))
    count = f"sum({metric.count_field})" if metric.count_field else "count(*)"
    sql, bound = statement(metric, scope, params, f"""
        , src AS (SELECT match_id, {count} AS observations FROM obs GROUP BY match_id HAVING {count} > 0)
        SELECT hm.match_id, hm.competition_id, hm.start_date, v.name AS venue, t1.name AS team1, t2.name AS team2,
               src.observations, count(*) OVER () AS total
        FROM src JOIN hm USING (match_id) LEFT JOIN venues v ON v.venue_id = hm.venue_id
        JOIN teams t1 ON t1.team_id = hm.team1_id JOIN teams t2 ON t2.team_id = hm.team2_id
        ORDER BY hm.start_date DESC, hm.match_id LIMIT $s_limit OFFSET $s_offset""")
    rows = db.query(sql, {**bound, "s_limit": size, "s_offset": (page - 1) * size})
    total = rows[0]["total"] if rows else 0
    for r in rows:
        r.pop("total")
    return {"page": page, "page_size": size, "total": total, "items": rows}
