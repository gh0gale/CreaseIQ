"""M4 intelligence and the M3 analytical corrections: trigger/lifecycle determinism, seek consistency, leakage,
reliability gating, format separation, selective pooling, matchup detection, roles, chase matching, final-over
attribution, checkpoint survivorship, phase-batting distinct matches and evidence recovery."""
import datetime as dt

import pytest
from fastapi.testclient import TestClient

from app.main import create_app
from features import policy as ip
from features.f3_match.match import classify
from features.f4_player.roles import derive_roles
from features.flow import IntelligenceService
from shared.cricket.replay import ReplayService
from shared.db import Database, default_db_path
from shared.history import matching
from shared.history.evaluate import evaluate
from shared.history.metrics import METRICS
from shared.history.scope import Scope
from shared.history.service import HistoryService

pytestmark = pytest.mark.skipif(not default_db_path().exists(), reason="data build not present")
IPL, T20I, ODI = "1473458", "1512772", "1466426"
KOHLI, BUMRAH = "ba607b88", "462411b3"
INDIVIDUAL = {m.id for m in METRICS.values() if m.pooling == "t20_individual"}


@pytest.fixture(scope="module")
def env():
    d = Database(default_db_path())
    d.open()
    rs = ReplayService(d)
    hs = HistoryService(d)
    yield d, rs, hs, IntelligenceService(hs)
    d.close()


def ev(db, mid, params, comps=("ipl",), cut=dt.date(2025, 4, 7), excl=IPL):
    m = METRICS[mid]
    return evaluate(db, "t", m, Scope("t20", comps, cut, excl, m.exclude), m.validate(params))


def _pos(rs, mid, innings, over, extra=0):
    tl = rs.get(mid)
    return tl, rs.seek_over(tl, innings, over) + extra


def test_seek_and_sequential_give_identical_intelligence(env):
    _d, rs, hs, svc = env
    tl, end = _pos(rs, IPL, 1, 8)
    seq = IntelligenceService(hs)
    for p in range(end - 12, end + 1):
        last = seq.generate(tl, p)
    direct = IntelligenceService(hs).generate(tl, end)
    strip = lambda r: [(c["id"], c["headline"], c["lifecycle"]) for c in r["candidates"]]  # noqa: E731
    assert strip(last) == strip(direct) and last["lifecycle"] == direct["lifecycle"]


def test_seek_back_drops_future_and_no_leakage(env):
    _d, rs, _hs, svc = env
    tl, late = _pos(rs, IPL, 2, 16)
    svc.generate(tl, late)
    early = svc.generate(tl, 40)
    assert early["cutoff"] == "2025-04-07"
    for c in early["candidates"]:
        assert c["trigger"]["position"] <= 40 and c["position"] == 40
        assert all(e["date_range"] is None or e["date_range"][1] < dt.date(2025, 4, 7) for e in c["evidence"])
    assert all(x["to_position"] <= 40 for x in early["lifecycle"])
    assert not any(c["relevance"]["innings"] == 2 for c in early["candidates"])


def test_matchup_detected_stable_and_deduplicated(env):
    _d, rs, _hs, svc = env
    tl = rs.get(IPL)
    r = svc.generate(tl, 40)
    mu = [c for c in r["candidates"] if c["category"] == "player.matchup" and KOHLI in c["related"]["player_ids"]]
    assert len(mu) == 1
    ref = mu[0]["evidence"][0]
    assert ref["status"] == "selected" and ref["values"]["balls_faced"] == 95 and ref["observations"] == 95
    # strike rotates / routine deliveries: same group, same candidate id while the context is unchanged
    later = svc.generate(tl, 41)
    same = [c for c in later["candidates"] if c["lifecycle"]["group_key"] == mu[0]["lifecycle"]["group_key"]]
    assert same and same[0]["id"] == mu[0]["id"]
    assert svc.generate(tl, 40)["cached"] is True


def test_reliability_gating_and_format_separation(env):
    _d, rs, _hs, svc = env
    for mid, pos in ((ODI, 868), (T20I, 468), (IPL, 501)):
        r = svc.generate(rs.get(mid), pos)
        fmt_comps = {"odi"} if mid == ODI else {"ipl", "t20i"}
        for c in r["candidates"]:
            for e in c["evidence"]:
                assert set(e["competitions"]) <= fmt_comps
                if len(e["competitions"]) > 1:
                    assert e["metric_id"] in INDIVIDUAL
                if e["status"] == "insufficient":
                    assert e["values"] is None and e["distribution"] is None and e["uncertainty"] is None
                assert e["tier"] != "invalid"
            assert c["quality"] in ("factual", "insufficient", *ip.USABLE_TIERS)


def test_classification_requires_standard_evidence():
    ref = {"status": "selected", "tier": "limited", "values": {"success_pct": 90.0},
           "uncertainty": {"lower_pct": 80.0, "upper_pct": 95.0}}
    assert classify(ref)[0] == "uncertain"
    ref["tier"] = "standard"
    assert classify(ref)[0] == "relatively comfortable"
    ref["uncertainty"] = {"lower_pct": 40.0, "upper_pct": 95.0}
    assert classify(ref)[0] == "uncertain"


def test_roles_from_usage_rules():
    ref = {"status": "selected", "tier": "standard", "values": {"opened_pct": 10.0, "early_pct": 90.0,
                                                                "middle_pct": 20.0, "death_pct": 70.0,
                                                                "multi_phase_pct": 80.0}}
    roles = [r["role"] for r in derive_roles(ref, ip.BOWLING_ROLES)]
    assert roles == ["early-phase bowler", "death-overs bowler", "multi-phase bowler"]
    assert derive_roles({**ref, "status": "insufficient"}, ip.BOWLING_ROLES) == []


def test_chase_matching_exact_first_and_rate_band(env):
    d, rs, _hs, _svc = env
    ctx = matching.build_context(rs.get(IPL), 300)
    lad = matching.chase_ladder(ctx, 40, 24, 4, "death")
    assert all(c.params["balls_band"] == 0 for c in lad[:2]) and all(c.params["rate_band_pct"] for c in lad[2:])
    base = {"wickets_in_hand": 6, "wickets_band": 1, "runs_band": 5, "balls_band": 12}
    wide = ev(d, "chase.state", {**base, "runs_required": 45, "balls_remaining": 18})
    rated = ev(d, "chase.state", {**base, "runs_required": 45, "balls_remaining": 18, "rate_band_pct": 15})
    assert rated["combined"]["observations"] < wide["combined"]["observations"]
    lo, hi = rated["combined"]["matched_ranges"]["br"]
    assert lo >= 6 and hi <= 30


def test_final_over_roles_and_outcome_denominators(env):
    d, *_ = env
    base = {"runs_required": 15, "balls_remaining": 6, "runs_band": 3, "last_over": 20}
    team = ev(d, "final_over.defence", base)
    c = team["combined"]
    v = c["values"]
    assert v["decisive_results"] == v["successes"] + v["failures"] == c["denominator"]
    assert v["matches"] == v["decisive_results"] + v["ties"]
    assert "ties excluded" in c["uncertainty"]["denominator"]
    subjects = {ev(d, "final_over.defence", {**base, "player": BUMRAH, "bowler_role": r})["subject"]
                for r in ("first_qualifying", "started", "completed", "entire")}
    assert len(subjects) == 4


def test_checkpoint_survivorship_counts(env):
    d, *_ = env
    v = ev(d, "team.checkpoint", {"innings": 2, "over": 16, "score": 130})["combined"]["values"]
    assert v["innings_in_scope"] == v["reached_checkpoint"] + v["ended_before_checkpoint"]
    assert v["ended_before_checkpoint"] > 0


def test_phase_batting_distinct_matches_need_balls_faced(env):
    d, *_ = env
    e = ev(d, "batting.phase", {"player": KOHLI, "phase": "death"})
    n = d.query("""SELECT count(DISTINCT c.match_id) AS n FROM delivery_context c JOIN matches m USING (match_id)
                   WHERE c.batter_id = ? AND c.phase = 'death' AND c.is_ball_faced AND m.competition_id = 'ipl'
                     AND m.end_date < DATE '2025-04-07' AND m.format = 't20'""", [KOHLI])[0]["n"]
    assert e["combined"]["distinct_matches"] == n


def test_intelligence_api_and_evidence_recovery():
    with TestClient(create_app()) as c:
        r = c.get(f"/api/replay/{IPL}/intelligence/matchups", params={"position": 40})
        assert r.status_code == 200 and all(x["category"] == "player.matchup" for x in r.json()["candidates"])
        p = c.get(f"/api/replay/{IPL}/intelligence/players", params={"position": 40, "player_id": KOHLI}).json()
        assert p["candidates"] and all(KOHLI in x["related"]["player_ids"] for x in p["candidates"])
        assert c.get(f"/api/replay/{IPL}/intelligence", params={"position": 99_999}).status_code == 422
        ref = next(x for x in r.json()["candidates"] if KOHLI in x["related"]["player_ids"])["evidence"][0]
        c.app.state.history._cache.clear()
        assert c.get(f"/api/history/evidence/{ref['evidence_id']}/sources").status_code == 404
        again = c.post("/api/history/query", json=ref["recovery"])
        assert again.status_code == 200 and again.json()["id"] == ref["evidence_id"]
        assert c.get(f"/api/history/evidence/{ref['evidence_id']}/sources").status_code == 200


def test_concurrent_requests_for_one_moment_compute_once_and_warm_up_fills_the_cache(env):
    """M9.2: two fans' feeds at the same moment share one computation (single-flight); WARM_REPLAY precomputes the
    named moments and ignores unknown matches or positions instead of failing."""
    import threading
    _, rs, hs, _ = env
    svc = IntelligenceService(hs)
    tl = rs.get(IPL)
    out: list[dict] = []
    threads = [threading.Thread(target=lambda: out.append(svc.generate(tl, 104))) for _ in range(3)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert svc.misses == 1 and svc.hits == 2
    assert len({len(o["candidates"]) for o in out}) == 1 and sum(o["cached"] for o in out) == 2
    warm = IntelligenceService(hs)
    warm.warm(rs, f" {IPL}:0,3,99999 ; nope:1")
    assert warm.misses == 2
    assert warm.generate(tl, 3)["cached"] is True
