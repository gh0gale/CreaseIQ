"""M5 personalisation: F1 preferences and involvement, F2 event detection and notification decisions, F5 ranking,
grouping, layout and catch-up. Covers leakage, seek consistency, skipped-position preservation, persona
independence, consolidation, compact responses and bounded caches."""
import json

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from app.main import create_app
from features.f1_tracking.tracking import PRESETS, Preferences, resolve
from features.f2_events.events import EventLog, decide, decide_all, detect_all, notifications
from shared.cricket.replay import ReplayService
from shared.cricket.state import replay
from shared.db import Database, default_db_path

pytestmark = pytest.mark.skipif(not default_db_path().exists(), reason="data build not present")
IPL, ODI = "1473458", "1466426"
KOHLI, BUMRAH, ROHIT = "ba607b88", "462411b3", "740742ef"   # Rohit Sharma enters as impact player at position 190
P = {k: v.model_dump() for k, v in PRESETS.items()}


@pytest.fixture(scope="module")
def rs():
    d = Database(default_db_path())
    d.open()
    yield ReplayService(d)
    d.close()


@pytest.fixture(scope="module")
def client():
    with TestClient(create_app()) as c:
        yield c


def feed(c, prefs, pos, since=None, last_seen=None, mid=IPL):
    r = c.post(f"/api/replay/{mid}/feed", json={"preferences": prefs, "position": pos, "since": since,
                                                "last_seen": last_seen})
    assert r.status_code == 200, r.text
    return r.json()


def test_event_detection_is_prefix_deterministic_across_seeks(rs):
    tl = rs.get(IPL)
    log = EventLog(max_matches=2)
    for pos in (300, 120, 510, 60):          # forward, back, forward, back (511 is the final event)
        with log.at(tl, pos) as (st, events):
            fresh = replay(tl.data, list(tl.events), pos)
            assert (st.cur.runs, st.cur.wickets, st.cur.legal_balls) == (fresh.cur.runs, fresh.cur.wickets,
                                                                          fresh.cur.legal_balls)
            assert events == detect_all(tl, pos)
            assert all(e["position"] <= pos for e in events)
            assert not any(e["type"] == "result" for e in events)
    with log.at(tl, len(tl.events) - 1) as (_st, events):
        assert events[-1]["type"] == "result"


def test_tracking_only_revealed_players(rs):
    tl = rs.get(IPL)
    prefs = Preferences(players=[ROHIT, KOHLI])
    before = resolve(prefs, tl, replay(tl.data, list(tl.events), 189))
    after = resolve(prefs, tl, replay(tl.data, list(tl.events), 190))
    assert ROHIT in before.unmatched["players"] and ROHIT not in before.tracked
    assert after.tracked[ROHIT]["status"] in ("substitute", "fielding")
    assert before.tracked[KOHLI]["status"] == "dismissed"


def test_same_event_different_alert_outcomes_same_facts(rs):
    tl = rs.get(IPL)
    events = detect_all(tl, 175)
    wicket = next(e for e in events if e["type"] == "wicket" and e["player_ids"][0] == KOHLI)
    st = replay(tl.data, list(tl.events), 175)
    out = {k: decide(wicket, resolve(PRESETS[k], tl, st)) for k in ("aarav", "rajesh", "neha", "neutral")}
    assert out["aarav"]["notify"] and out["aarav"]["relevance"] == "direct"
    assert not out["rajesh"]["notify"] and not out["neha"]["notify"]
    assert len({o["text"] for o in out.values()}) == 1 and len({o["significance"] for o in out.values()}) == 1
    silent = Preferences(players=[KOHLI], alerts="silent", event_alerts={"wicket": True})
    assert not decide(wicket, resolve(silent, tl, st))["notify"]
    explicit = Preferences(alerts="minimal", event_alerts={"wicket": True})
    assert decide(wicket, resolve(explicit, tl, st))["notify"]


def test_skipped_positions_preserved_and_consolidated(rs, client):
    aarav = P["aarav"]
    jump = feed(client, aarav, 300, since=0)
    assert len(jump["notifications"]) == 1 and jump["notifications"][0]["consolidated"]
    step, counted = [], 0
    for lo, hi in zip(range(-1, 299, 20), range(19, 301, 20), strict=True):
        body = {"preferences": aarav, "position": hi, "since": lo}
        for n in client.post(f"/api/replay/{IPL}/events", json=body).json()["notifications"]:
            step += [i["id"] for i in n["items"]]
            counted += len(n["items"]) + n["more"]
    tl = rs.get(IPL)
    with EventLog().at(tl, 300) as (st, events):
        ctx = resolve(PRESETS["aarav"], tl, st)
    decided = decide_all(events, ctx, "t20")
    expected = {e["id"] for e in decided if e["notify"]}
    important = {e["id"] for e in decided if e["notify"] and e["significance"] in ("important", "critical")}
    assert important <= set(step) and counted == len(expected)    # nothing lost across skipped positions
    j = jump["notifications"][0]
    assert important - {"start:match_start"} <= {i["id"] for i in j["items"]}
    assert len(j["items"]) + j["more"] == len(expected) - 1           # the jump starts after position 0
    assert any(e["type"] == "wicket" for e in jump["events"])       # feed timeline keeps significant events


def test_seek_back_and_first_request_do_not_flood(client):
    late = feed(client, P["aarav"], 100, since=400)
    assert late["notifications"] == [] and all(e["position"] <= 100 for e in late["events"])
    first = feed(client, P["aarav"], 300)
    assert first["notifications"] is None and first["catch_up"]["kind"] == "match_so_far"   # overview, not "missed"


def test_feed_layout_ranking_and_depth(client):
    adv = feed(client, P["aarav"], 501)
    simple = feed(client, {**P["aarav"], "depth": "simple"}, 501)
    assert adv["primary"] is not None and len(adv["supporting"]) <= 3
    for a, s in zip([adv["primary"], *adv["supporting"]], [simple["primary"], *simple["supporting"]], strict=True):
        assert a["id"] == s["id"] and a["facts"] == s["facts"] and a["limitations"] == s["limitations"]
        assert s["explanation"] is None and a["explanation"]
        # glance wording needs evidence values at every depth
        assert [e["values"] for e in s["evidence"]] == [e["values"] for e in a["evidence"]]
    cards = [adv["primary"], *adv["supporting"]]
    assert [c["score"]["S"] for c in cards if c["level"] != "critical"] == sorted(
        [c["score"]["S"] for c in cards if c["level"] != "critical"], reverse=True)
    for c in cards:
        w = adv["weights"]
        assert abs(c["score"]["S"] - sum(w[k] * c["score"][k] for k in w)) < 0.01 and c["reasons"]
        assert c["quality"] != "insufficient" or c["level"] == "critical"
    ids = [c["id"] for c in cards] + [r["id"] for c in cards for r in c["related"]] + [b["id"] for b in adv["background"]]
    assert len(ids) == len(set(ids))                                  # grouped, no duplicate cards
    assert len(json.dumps(adv)) < 40_000                              # compact compared with the ~60 KB M4 payload


def test_personas_differ_and_stay_independent(client):
    a1 = feed(client, P["aarav"], 501, since=480, last_seen=480)
    r = feed(client, P["rajesh"], 501, since=480, last_seen=480)
    a2 = feed(client, P["aarav"], 501, since=480, last_seen=480)
    strip = lambda f: {k: v for k, v in f.items() if k != "stats"}  # noqa: E731
    assert strip(a1) == strip(a2)                                     # backend keeps no persona state
    assert a1["overview"] == r["overview"]                            # same facts
    assert [c["id"] for c in [a1["primary"], *a1["supporting"]]] != [c["id"] for c in [r["primary"], *r["supporting"]]]
    assert {x["name"] for x in a1["tracked"]} == {"JJ Bumrah", "V Kohli"} and r["teams"] == ["mumbai-indians"]


def test_catch_up_interval_and_threshold(client):
    c = feed(client, P["rajesh"], 360, last_seen=150)["catch_up"]
    assert c["from_position"] == 150 and set(c["events_by_innings"]) == {"Innings 1", "Innings 2"}
    assert c["score_changes"][0]["from"] != c["score_changes"][0]["to"] and c["score_changes"][1]["from"] is None
    assert all(150 < e["position"] <= 360 for v in c["events_by_innings"].values() for e in v)
    k = feed(client, P["aarav"], 300, last_seen=150)["catch_up"]
    kohli = [p for p in k["players"] if p["name"] == "V Kohli"][0]
    assert kohli["interval"]["runs"] < kohli["total"]["runs"]       # interval figures distinct from totals
    assert feed(client, P["rajesh"], 152, last_seen=150)["catch_up"] is None


def test_validation_and_endpoints(client):
    bad = {"preferences": {**P["neutral"], "players": ["xx"]}, "position": 10}
    assert client.post(f"/api/replay/{IPL}/feed", json=bad).status_code == 422
    assert client.post(f"/api/replay/{IPL}/feed", json={"preferences": P["neutral"], "position": 10,
                                                       "extra": 1}).status_code == 422
    assert client.post(f"/api/replay/{IPL}/feed", json={"preferences": P["neutral"], "position": 4999}).status_code == 422
    with pytest.raises(ValidationError):
        Preferences(interests=["fantasy_points"])
    ev = client.post(f"/api/replay/{IPL}/events", json={"preferences": P["rajesh"], "position": 511, "since": 495})
    body = ev.json()
    assert ev.status_code == 200 and all(e["position"] > 495 for e in body["events"])
    assert any(n["significance"] == "critical" for n in body["notifications"])  # result reaches a Minimal persona
    rec = client.post("/api/personas/recommendations", json=P["neha"]).json()
    assert rec["items"] and all("followed player" in i["reason"] for i in rec["items"])
    assert {p["preferences"]["persona_id"] for p in client.get("/api/personas/presets").json()} >= {"aarav", "rajesh", "neha"}


def test_event_log_is_bounded(rs):
    log = EventLog(max_matches=1)
    for mid in (IPL, ODI):
        with log.at(rs.get(mid), 10):
            pass
    assert list(log._logs) == [ODI]


def test_notifications_group_by_delivery():
    ev = [{"id": f"x{i}", "position": p, "event_id": "e", "type": "wicket", "significance": "important",
           "relevance": "direct", "text": "t", "score": None, "reasons": [], "notify": True, "notify_reason": "m"}
          for i, p in enumerate((5, 5, 9))]
    out = notifications(ev, 0, 10)
    assert [len(n["items"]) for n in out] == [2, 1] and not out[0]["consolidated"]
    assert notifications(ev, 5, 10)[0]["items"][0]["id"] == "x2"
