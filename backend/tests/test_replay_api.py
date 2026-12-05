"""Replay API against the pinned build: temporal integrity, navigation consistency and validation."""
import pytest
from fastapi.testclient import TestClient

from app.main import create_app
from shared.db import default_db_path

pytestmark = pytest.mark.skipif(not default_db_path().exists(), reason="data build not present")
IPL, ODI = "1473458", "1466426"


@pytest.fixture(scope="module")
def client():
    with TestClient(create_app()) as c:
        yield c


def state(client, mid, position):
    r = client.get(f"/api/replay/{mid}/state", params={"position": position})
    assert r.status_code == 200, r.text
    return r.json()


def final_position(client, mid):
    s = state(client, mid, 0)
    while not s["is_final"]:
        s = client.get(f"/api/replay/{mid}/step", params={"position": s["position"], "unit": "innings"}).json()
    return s["position"]


def test_meta_and_start_reveal_no_match_facts(client):
    meta = client.get(f"/api/replay/{IPL}").json()
    assert meta["format_config"]["bowler_quota_legal_balls"] == 24 and meta["match"]["outcome_hidden"]
    s = state(client, IPL, 0)
    assert s["status"] == "pre_match" and s["innings"] == [] and s["result"] is None
    squads = {p["player"]["player_id"] for sq in s["squads"] for p in sq["players"]}
    assert len(squads) == 22 and all(p["inferred_starter"] for sq in s["squads"] for p in sq["players"])
    assert "740742ef" not in squads  # MI impact player is revealed only at its recorded delivery


def test_no_future_information_before_the_end(client):
    end = final_position(client, IPL)
    assert state(client, IPL, end)["result"]["winner"] == "Royal Challengers Bengaluru"
    for p in (1, 2, 50, 255, end - 1):
        s = state(client, IPL, p)
        assert s["result"] is None and not s["is_final"]
        if s["innings"] and s["innings"][0]["closed"] is False:
            assert s["innings"][0]["target_runs"] is None and len(s["innings"]) == 1
        for inn in s["innings"]:
            assert inn["legal_balls"] <= inn["max_legal_balls"]
    first_innings_live = state(client, IPL, 200)
    assert len(first_innings_live["innings"]) == 1


def test_seek_step_and_restart_give_identical_states(client):
    s = state(client, ODI, 0)
    for _ in range(25):
        s = client.get(f"/api/replay/{ODI}/step", params={"position": s["position"], "unit": "over"}).json()
    direct = state(client, ODI, s["position"])
    assert direct == s
    back = client.get(f"/api/replay/{ODI}/step", params={"position": s["position"], "unit": "over", "direction": "back"}).json()
    assert back["position"] < s["position"] and state(client, ODI, back["position"]) == back
    sought = client.get(f"/api/replay/{ODI}/seek", params={"innings": 1, "over": 10}).json()
    assert sought["event"]["kind"] == "stage" and sought["event"]["over"] == 10
    assert sought["innings"][0]["legal_balls"] == 54
    assert state(client, ODI, 0) == client.get(f"/api/replay/{ODI}/state").json()  # restart = position 0


def test_early_chase_completion_and_innings_transition(client):
    end = final_position(client, ODI)
    s = state(client, ODI, end)
    a, b = s["innings"]
    assert b["target_runs"] == a["runs"] + 1 and b["end_reason"] == "target_reached"
    assert b["legal_balls"] < b["max_legal_balls"] and "India won by 4 wickets" in s["result"]["text"]


def test_validation_and_eligibility(client):
    assert client.get("/api/replay/1457218/state").status_code == 409  # source_inconsistency: not replayable
    assert client.get("/api/replay/nope/state").status_code == 404
    assert client.get(f"/api/replay/{IPL}/state", params={"position": 99_999}).status_code == 422
    assert client.get(f"/api/replay/{IPL}/state", params={"position": 4_000}).status_code == 422
    assert client.get(f"/api/replay/{IPL}/step", params={"position": 0, "unit": "ball"}).status_code == 422
    assert client.get(f"/api/replay/{IPL}/seek", params={"innings": 2, "over": 21}).status_code == 422


def test_step_count_advances_several_events_clamped_and_bounded(client):
    """M9.2: fast playback advances several recorded events per request, never past the last one."""
    one = client.get(f"/api/replay/{IPL}/step", params={"position": 100}).json()
    five = client.get(f"/api/replay/{IPL}/step", params={"position": 100, "count": 5}).json()
    assert (one["position"], five["position"]) == (101, 105)
    assert five == client.get(f"/api/replay/{IPL}/state", params={"position": 105}).json()
    last = client.get(f"/api/replay/{IPL}/step", params={"position": 0, "unit": "innings", "direction": "forward"}).json()
    end = client.get(f"/api/replay/{IPL}/step", params={"position": 505, "count": 12}).json()
    assert end["is_final"] and end["position"] >= last["position"]
    assert client.get(f"/api/replay/{IPL}/step", params={"position": 100, "count": 13}).status_code == 422
    assert client.get(f"/api/replay/{IPL}/step", params={"position": 100, "count": 0}).status_code == 422
