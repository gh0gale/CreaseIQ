"""M3 historical engine against the pinned build: cutoff and leakage, format separation, identity, reliability,
withholding, outcome de-duplication, data-quality eligibility, numerator/denominator consistency, determinism, cache."""
import datetime as dt

import pytest
from fastapi.testclient import TestClient

from app.main import create_app
from shared.cricket.replay import ReplayService
from shared.db import Database, default_db_path
from shared.history import matching, policy
from shared.history.evaluate import evaluate, evidence_id, sources, tier_for, wilson
from shared.history.metrics import METRICS, InvalidParams
from shared.history.scope import InvalidScope, Scope, matches_cte
from shared.history.service import HistoryService

pytestmark = pytest.mark.skipif(not default_db_path().exists(), reason="data build not present")
IPL = "1473458"            # RCB v MI, IPL 2025-04-07
KOHLI, BUMRAH = "ba607b88", "462411b3"
BAD_SOURCE = "1457218"     # T20I flagged source_inconsistency


@pytest.fixture(scope="module")
def db():
    d = Database(default_db_path())
    d.open()
    yield d
    d.close()


def ev(db, metric_id, params, comps=("ipl",), cutoff=dt.date(2025, 4, 7), excl=IPL, fmt="t20", **kw):
    m = METRICS[metric_id]
    return evaluate(db, "test", m, Scope(fmt, comps, cutoff, excl, m.exclude, **kw), m.validate(params))


def hm_ids(db, scope):
    sql, p = matches_cte(scope)
    return {r["match_id"] for r in db.query(f"WITH {sql} SELECT match_id FROM hm", p)}


def test_wilson_and_tiers():
    lo, hi = wilson(5, 10)
    assert round(lo, 4) == 0.2366 and round(hi, 4) == 0.7634
    assert wilson(0, 0) is None
    m = METRICS["matchup"]
    assert tier_for(m, 11, 5) == "insufficient" and tier_for(m, 12, 2) == "limited"
    assert tier_for(m, 500, 3) == "limited"          # concentrated in 3 matches: capped by distinct matches
    assert tier_for(m, 500, 10) == "stronger"
    assert tier_for(METRICS["chase.state"], 99, 99) == "standard"
    assert matching.select(["invalid", "insufficient", "limited", "standard"]) == 3
    assert matching.select(["insufficient", "limited", "limited"]) == 1
    assert matching.select(["invalid", "insufficient"]) is None


def test_cutoff_excludes_same_day_future_and_replay_match(db):
    day = dt.date(2025, 4, 7)
    same_day = {r["match_id"] for r in db.query("SELECT match_id FROM matches WHERE end_date >= ?", [day])}
    assert IPL in same_day
    ids = hm_ids(db, Scope("t20", ("ipl", "t20i"), day, IPL))
    assert ids and not ids & same_day
    full = hm_ids(db, Scope("t20", ("ipl",), None, IPL))
    assert IPL not in full
    m = METRICS["team.innings_total"]
    src = sources(db, m, Scope("t20", ("ipl",), day, IPL), m.validate({"innings": 1}), 1, 5)
    assert all(s["start_date"] < day for s in src["items"])


def test_odi_and_t20_never_pooled_and_team_metrics_never_pooled(db):
    with pytest.raises(InvalidScope):
        Scope("t20", ("ipl", "odi"), None, None)
    with pytest.raises(InvalidScope):
        Scope("odi", ("t20i",), None, None)
    e = ev(db, "chase.state", {"runs_required": 40, "balls_remaining": 24, "wickets_in_hand": 6, "runs_band": 5,
                               "balls_band": 6, "wickets_band": 1}, comps=("ipl", "t20i"))
    assert e["tier"] == "invalid" and e["combined"] is None
    odi = hm_ids(db, Scope("odi", ("odi",), None, None))
    t20 = {r["match_id"] for r in db.query("SELECT match_id FROM matches WHERE format = 't20'")}
    assert odi and not odi & t20


def test_outcome_metrics_one_observation_per_match_and_quality_exclusion(db):
    e = ev(db, "chase.state", {"runs_required": 40, "balls_remaining": 24, "wickets_in_hand": 6, "runs_band": 5,
                               "balls_band": 6, "wickets_band": 1})
    c = e["combined"]
    assert c["rows"] == c["distinct_matches"] == c["observations"]
    assert c["denominator"] == c["totals"]["success"] + c["totals"]["fail"]
    assert c["totals"]["success"] + c["totals"]["tie"] + c["totals"]["fail"] == c["rows"]
    assert BAD_SOURCE not in hm_ids(db, Scope("t20", ("t20i",), None, None, policy.OUTCOME_EXCLUDE))
    assert BAD_SOURCE in hm_ids(db, Scope("t20", ("t20i",), None, None, policy.DELIVERY_EXCLUDE))
    assert e["exclusions"]["matches_excluded_for_data_quality"] > 0


def test_numerators_denominators_and_competition_contributions(db):
    e = ev(db, "batting.phase", {"player": KOHLI, "phase": "death"}, comps=("ipl", "t20i"))
    c, parts = e["combined"], e["by_competition"]
    assert set(parts) == {"ipl", "t20i"}
    for f in c["totals"]:
        assert c["totals"][f] == sum(p["totals"][f] for p in parts.values())
    t = c["totals"]
    assert c["values"]["strike_rate"] == round(100 * t["runs"] / t["balls"], 2)
    assert c["values"]["dot_pct"] == round(100 * t["dots"] / t["balls"], 1)
    assert c["distinct_matches"] <= sum(p["distinct_matches"] for p in parts.values())


def test_insufficient_sample_withholds_values(db):
    e = ev(db, "matchup", {"batter": KOHLI, "bowler": BUMRAH}, cutoff=dt.date(2014, 1, 1))
    assert e["tier"] == "insufficient"
    assert e["combined"]["values"] is None and e["combined"]["uncertainty"] is None
    assert e["combined"]["observations"] < policy.THRESHOLDS["matchup"][0][0]


def test_identity_never_relaxed_and_scope_labels(db):
    svc = HistoryService(db)
    tl = ReplayService(db).get(IPL)
    pos = next(i for i, e in enumerate(tl.events) if e.kind == "delivery" and e.innings == 2 and e.over_index == 5)
    ctx = matching.build_context(tl, pos)
    assert ctx.cutoff == dt.date(2025, 4, 7) and ctx.era == "2023+"
    for key, (_t, _m, cands) in matching.analyses(ctx).items():
        assert all(c.scope.cutoff == ctx.cutoff and c.scope.exclude_match_id == IPL for c in cands), key
        for name in ("player", "batter", "bowler"):
            assert len({c.params.get(name) for c in cands}) == 1, key
    out = svc.analyse(tl, pos, {"matchup"})
    for cand in out["analyses"][0]["candidates"]:
        e = cand["evidence"]
        assert "matches completed before 2025-04-07" in e["scope_text"]
        assert ("T20I" in e["scope_text"]) == ("t20i" in e["competitions"])


def test_invalid_params_rejected():
    with pytest.raises(InvalidParams):
        METRICS["matchup"].validate({"batter": KOHLI})
    with pytest.raises(InvalidParams):
        METRICS["matchup"].validate({"batter": "x'; DROP", "bowler": BUMRAH})
    with pytest.raises(InvalidParams):
        METRICS["bowling.over"].validate({"over": 99})
    with pytest.raises(InvalidParams):
        METRICS["bowling.over"].validate({"surprise": 1})


def test_determinism_evidence_ids_and_cache(db):
    a = ev(db, "matchup", {"batter": KOHLI, "bowler": BUMRAH})
    b = ev(db, "matchup", {"batter": KOHLI, "bowler": BUMRAH})
    assert a == b
    m = METRICS["matchup"]
    s1 = Scope("t20", ("ipl",), dt.date(2025, 4, 7), IPL)
    s2 = Scope("t20", ("ipl",), dt.date(2025, 4, 8), IPL)
    p = {"batter": KOHLI, "bowler": BUMRAH, "phase": None}
    assert len({evidence_id("d", m, s1, p), evidence_id("d", m, s2, p), evidence_id("d2", m, s1, p),
                evidence_id("d", m, s1, {**p, "phase": "death"})}) == 4
    svc = HistoryService(db)
    first = svc.evidence(m, s1, p)
    again = svc.evidence(m, s1, p)
    assert first is again and svc.hits == 1 and svc.misses == 1
    assert svc.evidence(m, s2, p)["id"] != first["id"]


def test_history_api_validation_and_sources():
    with TestClient(create_app()) as c:
        body = {"metric_id": "matchup", "params": {"batter": KOHLI, "bowler": BUMRAH}, "anchor_match_id": IPL}
        r = c.post("/api/history/query", json=body)
        assert r.status_code == 200, r.text
        e = r.json()
        assert e["cutoff"] == "2025-04-07" and e["tier"] in ("standard", "stronger")
        s = c.get(f"/api/history/evidence/{e['id']}/sources", params={"page": 1, "page_size": 5}).json()
        assert s["total"] == e["combined"]["distinct_matches"] and len(s["items"]) == 5
        assert c.post("/api/history/query", json={**body, "competitions": ["ipl", "odi"]}).status_code == 422
        assert c.post("/api/history/query", json={**body, "competitions": ["odi"]}).status_code == 422
        assert c.post("/api/history/query", json={**body, "cutoff": "2030-01-01"}).status_code == 422
        assert c.post("/api/history/query", json={**body, "params": {"batter": KOHLI}}).status_code == 422
        assert c.get("/api/history/evidence/ev_000000000000000000000000/sources").status_code == 404
        assert c.get(f"/api/replay/{IPL}/analysis", params={"position": 0}).json()["analyses"] == []
