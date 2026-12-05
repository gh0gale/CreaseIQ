"""API checks against the pinned build (skipped when the build is absent). Focus: leakage, contracts, validation."""
import pytest
from fastapi.testclient import TestClient

from app.main import create_app
from shared.db import Database, default_db_path

OUTCOME_KEYS = {"winner", "winner_team_id", "result", "method", "by_runs", "by_wickets", "eliminator",
                "player_of_match", "player_of_match_ids", "replay_ineligibility_reasons", "has_super_over",
                "innings", "deliveries", "players"}

pytestmark = pytest.mark.skipif(not default_db_path().exists(), reason="data build not present")


@pytest.fixture(scope="module")
def client():
    with TestClient(create_app()) as c:
        yield c


def keys(obj) -> set:
    if isinstance(obj, dict):
        return set(obj) | set().union(*(keys(v) for v in obj.values()))
    if isinstance(obj, list):
        return set().union(*(keys(v) for v in obj)) if obj else set()
    return set()


def test_health_and_ready(client):
    assert client.get("/api/health").json() == {"status": "ok"}
    r = client.get("/api/ready").json()
    assert r["ready"] and r["build_version"].startswith("cricsheet-")


def test_not_ready_returns_503(tmp_path):
    with TestClient(create_app(Database(tmp_path / "missing.duckdb"))) as c:
        assert c.get("/api/ready").status_code == 503
        assert c.get("/api/matches").status_code == 503
        assert c.get("/api/health").status_code == 200


def test_dataset_counts_match_audited_snapshot(client):
    d = client.get("/api/dataset").json()
    by = {c["competition_id"]: c for c in d["competitions"]}
    assert {k: v["matches"] for k, v in by.items()} == {"ipl": 1243, "t20i": 3660, "odi": 2627}
    # M2: 3 T20Is reclassified as source_inconsistency (P2 standard count was 3,256)
    assert {k: v["replay_available"] for k, v in by.items()} == {"ipl": 1177, "t20i": 3253, "odi": 2099}
    assert d["counts"]["deliveries"] == 2_512_539 and "ODC-By" in d["licence"]["name"]


def test_catalogue_and_detail_expose_no_outcome(client):
    page = client.get("/api/matches", params={"page_size": 100}).json()
    detail = client.get("/api/matches/1473458").json()
    assert not keys(page) & OUTCOME_KEYS and not keys(detail) & OUTCOME_KEYS
    assert detail["outcome_hidden"] is True


def test_filters_and_pagination(client):
    p1 = client.get("/api/matches", params={"competition": "odi", "page_size": 5}).json()
    p2 = client.get("/api/matches", params={"competition": "odi", "page_size": 5, "page": 2}).json()
    assert p1["total"] == 2627 and {m["competition_id"] for m in p1["items"]} == {"odi"}
    assert not {m["match_id"] for m in p1["items"]} & {m["match_id"] for m in p2["items"]}
    mi = client.get("/api/matches", params={"team_id": "mumbai-indians", "page_size": 1}).json()
    assert mi["total"] == 291


def test_search_and_validation(client):
    assert client.get("/api/players", params={"q": "Bumrah"}).json()["items"][0]["player_id"] == "462411b3"
    assert client.get("/api/teams", params={"q": "Daredevils"}).json()["items"][0]["team_id"] == "delhi-capitals"
    assert client.get("/api/players", params={"q": "%_"}).json()["total"] == 0  # wildcards are literal
    assert client.get("/api/players", params={"q": "a"}).status_code == 422
    assert client.get("/api/matches", params={"competition": "test"}).status_code == 422
    assert client.get("/api/matches/bad id!").status_code in (404, 422)


def test_root_redirects_to_the_configured_app_and_health_answers_head(tmp_path, monkeypatch):
    """M9.2: the API root sends people to the app (first CORS origin, never request data, temporary); uptime monitors
    may use HEAD on /api/health; API routes are not redirected."""
    monkeypatch.setenv("CORS_ORIGINS", "https://creaseiq-live.vercel.app, http://localhost:3000")
    with TestClient(create_app(Database(tmp_path / "missing.duckdb")), follow_redirects=False) as c:
        for method in ("GET", "HEAD"):
            r = c.request(method, "/", headers={"Host": "evil.example", "X-Forwarded-Host": "evil.example"})
            assert (r.status_code, r.headers["location"]) == (307, "https://creaseiq-live.vercel.app/")
        assert c.get("/?next=https://evil.example").headers["location"] == "https://creaseiq-live.vercel.app/"
        assert c.head("/api/health").status_code == 200 and c.get("/api/health").json() == {"status": "ok"}
        assert c.get("/api/ready").status_code == 503                      # readiness unchanged, never redirected
        assert c.get("/docs").status_code == 200 and c.get("/api/nope").status_code == 404
    monkeypatch.setenv("CORS_ORIGINS", "")
    with TestClient(create_app(Database(tmp_path / "missing.duckdb")), follow_redirects=False) as c:
        assert c.get("/").status_code == 404
