"""M6: shared AI provider, grounding validation, F5 explanations, F6 summaries, F1 natural-language preferences and
the KI-037 / KI-038 / KI-039 corrections. Every AI response here comes from a mocked transport (labelled "mock");
genuine provider generation is checked manually (see README)."""
import json

import pytest
from fastapi.testclient import TestClient

from app.main import create_app
from features.f1_tracking.tracking import PRESETS, Preferences
from features.f2_events.events import EventLog, decide_all, detect_all, notifications
from shared.ai.provider import AIConfig, AIProvider, ProviderError
from shared.db import default_db_path

pytestmark = pytest.mark.skipif(not default_db_path().exists(), reason="data build not present")
IPL, IPL2, T20I, ODI = "1473458", "1473489", "1512772", "1466426"
KOHLI_BUMRAH, PADIKKAL_BUMRAH = "ic_65e5eae8cfbb35d49a51", "ic_59abe07bf954fe59292e"   # at IPL position 40
CHASE_400, CONNOLLY_700 = "ic_c730085e3330d68a53bf", "ic_237347a827e8474b674e"
ROHIT = "740742ef"
P = {k: v.model_dump() for k, v in PRESETS.items()}
CFG = AIConfig(enabled=True, api_key="", max_retries=1, max_concurrency=2, cache_size=64)


class Mock:
    """Scripted transport: each call pops the next behaviour (a function of the facts package) or raises."""
    def __init__(self, *behaviours):
        self.behaviours, self.calls = list(behaviours), 0

    def __call__(self, body, cfg):
        self.calls += 1
        text = body["contents"][0]["parts"][0]["text"]
        first = json.JSONDecoder().raw_decode(text.split("\n", 1)[1])[0]      # ignore appended validation feedback
        facts = first if text.startswith("Facts") else {"statement": first}
        b = self.behaviours.pop(0) if len(self.behaviours) > 1 else self.behaviours[0]
        if isinstance(b, Exception):
            raise b
        return b(facts), {"input_tokens": 100, "output_tokens": 50}


def grounded(f):
    """A valid explanation: deterministic headline, an evidence-based sentence, the first eligible evidence id."""
    card = f["card"]
    ev = [e for e in card["evidence"] if e.get("status") != "withheld"]
    caution = " The sample is limited, so treat it as indicative." if any(e["tier"] == "limited" for e in ev) else ""
    return {"headline": card["deterministic_headline"][:110],
            "explanation": f"In {ev[0]['observations']} {ev[0]['observation_unit']} across {ev[0]['distinct_matches']} "
                           f"matches ({ev[0]['scope'][:120]}).{caution}",
            "observations": [{"text": "Relevant to what you follow.", "evidence_ids": [ev[0]["evidence_id"]]}],
            "evidence_ids": [ev[0]["evidence_id"]], "focus": "Connects to the players you follow."}


def with_(change):
    return lambda f: {**grounded(f), **change(f)}


def narrative(f):
    s = f["summary"]
    first = s["score_changes"][0] if s["score_changes"] else None
    return {"headline": "Your catch-up", "what_happened": f"{first['batting_team']} moved to {first['to']}." if first else
            "Play continued.", "what_mattered_to_you": "Your follows were involved.",
            "situation_change": "The situation moved on.", "what_matters_now": "Watch the next overs.", "evidence_ids": []}


@pytest.fixture(scope="module")
def client():
    with TestClient(create_app(ai=AIProvider(CFG))) as c:
        yield c


def use(client, *behaviours) -> Mock:
    m = Mock(*behaviours)
    client.app.state.ai = AIProvider(CFG, transport=m)
    return m


def explain(client, ids, pos=40, prefs=None, mid=IPL):
    r = client.post(f"/api/replay/{mid}/explanations",
                    json={"preferences": prefs or P["aarav"], "position": pos, "card_ids": ids})
    assert r.status_code == 200, r.text
    return r.json()["items"]


# ---- provider, grounding and fallback ---------------------------------------------------------------------------
def test_unconfigured_provider_falls_back_without_breaking_the_feed(client):
    client.app.state.ai = AIProvider(CFG)                           # no key, no transport
    item = explain(client, [KOHLI_BUMRAH])[0]
    assert item["source"] == "fallback" and item["status"] == "unavailable" and item["headline"].startswith("V Kohli v JJ")
    assert client.get("/api/ai/status").json()["configured"] is False
    feed = client.post(f"/api/replay/{IPL}/feed", json={"preferences": P["aarav"], "position": 40}).json()
    assert feed["primary"] is not None


def test_valid_mock_is_labelled_cached_and_reused_across_routine_positions(client):
    m = use(client, grounded)
    first = explain(client, [KOHLI_BUMRAH], pos=40)[0]
    again = explain(client, [KOHLI_BUMRAH], pos=40)[0]
    assert first["source"] == "mock" and again["source"] == "mock_cached" and m.calls == 1
    assert first["as_of"]["position"] == 40 and first["evidence_ids"]
    assert first["limitations"]                                    # deterministic limitations always travel with it


def test_combined_competition_and_limited_evidence(client):
    use(client, grounded)
    kb = explain(client, [KOHLI_BUMRAH])[0]
    assert kb["source"] == "mock"                                  # IPL selected + pooled IPL/T20I supporting evidence
    use(client, with_(lambda f: {"explanation": "A record of 14 runs off 21 balls."}))
    limited = explain(client, [PADIKKAL_BUMRAH])[0]                # limited evidence without caution: rejected
    assert limited["source"] == "fallback" and limited["status"] == "invalid_output"
    assert any("limited" in e for e in limited["errors"])


@pytest.mark.parametrize("change,needle", [
    (lambda f: {"explanation": "He averages 999 here."}, "numbers not in the supplied facts"),
    (lambda f: {"evidence_ids": ["ev_000000000000000000000000"]}, "unknown evidence id"),
    (lambda f: {"explanation": "TA Boult is waiting."}, "mentions players"),
    (lambda f: {"explanation": "The pitch is slow and RCB will win."}, "pitch or weather"),
    (lambda f: {"focus": "x" * 300}, "longer than"),
    (lambda f: {"focus": "He batted aggressively, so watch the momentum."}, "interpretive wording"),
])
def test_unsupported_claims_are_rejected_after_one_regeneration(client, change, needle):
    m = use(client, with_(change))
    item = explain(client, [KOHLI_BUMRAH])[0]
    assert item["source"] == "fallback" and m.calls == 2 and any(needle in e for e in item["errors"])


def test_invalid_schema_then_valid_regeneration(client):
    m = use(client, lambda f: {"headline": "only"}, grounded)
    item = explain(client, [KOHLI_BUMRAH])[0]
    assert item["source"] == "mock" and item["meta"]["regenerated"] and m.calls == 2


def test_overlong_text_is_cut_to_whole_sentences_without_a_new_call(client):
    m = use(client, with_(lambda f: {"focus": "Connects to the players you follow. " + "More words here " * 10 + "."}))
    item = explain(client, [KOHLI_BUMRAH])[0]
    assert item["source"] == "mock" and m.calls == 1 and item["focus"] == "Connects to the players you follow."
    assert item["meta"]["trimmed"] == ["$.focus"] and not item["meta"]["regenerated"]


@pytest.mark.parametrize("kind", ["timeout", "rate_limited", "server_error"])
def test_retryable_provider_errors_fall_back(client, kind):
    m = use(client, ProviderError(kind))
    item = explain(client, [KOHLI_BUMRAH])[0]
    assert item["status"] == kind and item["source"] == "fallback" and m.calls == 2   # one bounded retry


def test_auth_error_is_not_retried(client):
    m = use(client, ProviderError("auth_error", "HTTP 403"))
    assert explain(client, [KOHLI_BUMRAH])[0]["status"] == "auth_error" and m.calls == 1
    status = client.get("/api/ai/status").json()                    # failures are counted by kind, never the key
    assert status["failure_kinds"] == {"auth_error": 1} and "api_key" not in status


def test_insufficient_and_factual_cards_never_reach_the_model(client):
    m = use(client, grounded)
    con = explain(client, [CONNOLLY_700], pos=700, mid=ODI)[0]
    assert con["status"] == "not_applicable" and "insufficient" in con["reason"] and m.calls == 0


def test_cache_isolation_by_depth_interests_and_stale_cards(client):
    m = use(client, grounded)
    explain(client, [KOHLI_BUMRAH])
    explain(client, [KOHLI_BUMRAH], prefs={**P["aarav"], "depth": "simple"})
    explain(client, [KOHLI_BUMRAH], prefs={**P["aarav"], "interests": ["batting"]})
    assert m.calls == 3
    stale = explain(client, [KOHLI_BUMRAH], pos=300)[0]             # not active later in the match
    assert stale["status"] == "stale" and stale["source"] == "fallback"


def test_chase_and_odi_explanations(client):
    use(client, grounded)
    chase = explain(client, [CHASE_400], pos=400)[0]
    # chase revision #15 (trigger 391) is a routine over: it reuses the explanation anchored at revision #13 (373)
    assert chase["source"] == "mock" and chase["as_of"]["position"] == 373
    odi = client.post(f"/api/replay/{ODI}/explanations", json={"preferences": P["neutral"], "position": 700,
                                                              "card_ids": ["ic_7d32d6e53877f55197ed"]}).json()
    assert odi["items"][0]["source"] == "mock"


def test_routine_revisions_reuse_an_anchored_explanation(client):
    """M6-V: routine per-over chase revisions share one explanation until a wicket, a phase change or 12 legal balls
    (T20); the anchor depends only on the revision sequence, so any viewing path gets the same explanation."""
    from features.f5_feed.explanation import anchor
    tl = client.app.state.replay.get(IPL)
    intel = client.app.state.intel
    def chase(pos):
        return next(c for c in intel.generate(tl, pos)["candidates"] if c["category"] == "match.chase")
    assert anchor(tl, chase(377), 377) == anchor(tl, chase(391), 391) == ("inn2:chase#13", 373)
    assert anchor(tl, chase(403), 403) == ("inn2:chase#16", 403)          # a wicket fell: new anchor
    m = use(client, grounded)
    a, b = explain(client, [chase(377)["id"]], pos=377)[0], explain(client, [chase(391)["id"]], pos=391)[0]
    assert m.calls == 1 and a["source"] == "mock" and b["source"] == "mock_cached" and b["as_of"]["position"] == 373


# ---- F6 summaries -------------------------------------------------------------------------------------------------
def summary(client, kind, pos, last_seen=None, prefs=None, mid=IPL, narrate=False):
    r = client.post(f"/api/replay/{mid}/summary", json={"preferences": prefs or P["aarav"], "position": pos,
                                                         "kind": kind, "last_seen": last_seen, "narrate": narrate})
    assert r.status_code == 200, r.text
    return r.json()


def test_catch_up_trigger_policy(client):
    assert summary(client, "catch_up", 136, 130)["summary"] is None                     # a few routine deliveries
    tracked = summary(client, "catch_up", 106, 100)["summary"]                           # Kohli approaching 50
    assert tracked["size"] == "short" and tracked["legal_balls"] < 12
    short = summary(client, "catch_up", 176, 172)["summary"]                             # Kohli dismissed at 175
    assert short["size"] == "short" and any(e["type"] == "wicket" for v in short["events_by_innings"].values() for e in v)
    ctx = summary(client, "catch_up", 160, 120)["summary"]
    assert ctx["size"] == "contextual" and ctx["legal_balls"] >= 12
    cross = summary(client, "catch_up", 300, 200)["summary"]
    assert cross["size"] == "expanded" and {c["innings"] for c in cross["score_changes"]} == {1, 2}
    done = summary(client, "catch_up", 511, 480)["summary"]
    assert done["size"] == "result" and done["result"]


def test_catch_up_personas_differ_on_same_facts(client):
    a = summary(client, "catch_up", 360, 150, P["aarav"])["summary"]
    r = summary(client, "catch_up", 360, 150, P["rajesh"])["summary"]
    assert a["score_changes"] == r["score_changes"]                                   # identical facts
    assert a["players"] and not r["players"]                                          # player focus vs team focus
    for s in (a, r):                                                                  # important events never vanish
        assert any(e["significance"] in ("important", "critical") for v in s["events_by_innings"].values() for e in v)


def test_first_visit_rewind_and_post_match(client):
    first = summary(client, "match_so_far", 300)["summary"]
    assert first["kind"] == "match_so_far" and first["from_position"] == 0
    assert client.post(f"/api/replay/{IPL}/summary", json={"preferences": P["aarav"], "position": 100,
                                                           "kind": "catch_up", "last_seen": 300}).status_code == 422
    early = summary(client, "post_match", 510)
    assert early["summary"] is None and "result" in early["reason"]                    # never before completion
    use(client, narrative)
    final = summary(client, "post_match", 511, narrate=True)
    assert final["summary"]["result"] and final["narration"]["source"] == "mock"
    late = summary(client, "match_so_far", 200)["summary"]
    assert all(e["position"] <= 200 for v in late["events_by_innings"].values() for e in v)


def test_summary_narration_is_grounded(client):
    use(client, lambda f: {**narrative(f), "what_happened": "They scored 777 runs."})
    s = summary(client, "catch_up", 360, 150, narrate=True)
    assert s["summary"] and s["narration"]["source"] == "fallback" and s["narration"]["status"] == "invalid_output"


def test_post_match_narration_may_cite_summary_events(client):
    def cites_events(f):
        ids = [e["id"] for evs in f["summary"]["events_by_innings"].values() for e in evs][:2]
        return {**narrative(f), "evidence_ids": ids}
    use(client, cites_events)
    s = summary(client, "post_match", 511, narrate=True)
    assert s["narration"]["source"] == "mock" and s["narration"]["evidence_ids"]


# ---- F1.7 natural-language preferences ---------------------------------------------------------------------------
def nl(players=(), teams=(), interests=(), action="add", alerts="unchanged"):
    return lambda f: {"players": [{"name": n, "action": "add"} for n in players],
                      "teams": [{"name": n, "action": "add"} for n in teams], "interests": list(interests),
                      "interests_action": action, "depth": "unchanged", "alerts": alerts, "unclear": []}


def test_natural_language_preferences_propose_and_never_invent(client):
    use(client, nl(["Bumrah"], ["Mumbai Indians"], ["bowling", "matchups"], alerts="minimal"))
    text = "I follow Mumbai Indians and Bumrah. I prefer bowling and matchup insights, and only important notifications."
    r = client.post("/api/personas/interpret", json={"text": text, "current": P["neha"]}).json()
    assert r["status"] == "ok" and r["source"] == "mock"
    assert "462411b3" in r["proposal"]["players"] and "fe93fd9d" in r["proposal"]["players"]   # added, not replaced
    assert r["proposal"]["teams"] == ["mumbai-indians"] and r["proposal"]["alerts"] == "minimal"
    use(client, nl(["Sachin Tendulkar"]))
    bad = client.post("/api/personas/interpret", json={"text": "I like bowling", "current": P["neutral"]}).json()
    assert bad["status"] == "invalid_output" and bad["proposal"] is None
    use(client, nl(["Sharma"]))
    amb = client.post("/api/personas/interpret", json={"text": "Follow Sharma", "current": P["neutral"]}).json()
    assert amb["ambiguous"] and len(amb["ambiguous"][0]["options"]) > 1 and amb["proposal"]["players"] == []
    use(client, nl(["Jasprit Bumrah", "Hardik Pandya"]))                   # full names vs Cricsheet initials
    full = client.post("/api/personas/interpret", json={"text": "Follow Jasprit Bumrah and Hardik Pandya",
                                                         "current": P["neutral"]}).json()
    assert full["changes"] == ["Follow JJ Bumrah", "Follow HH Pandya"] and not full["unresolved"]
    client.app.state.ai = AIProvider(CFG)
    off = client.post("/api/personas/interpret", json={"text": text, "current": P["neha"]}).json()
    assert off["status"] == "unavailable" and off["proposal"] is None


# ---- KI-037 / KI-038 / KI-039 -------------------------------------------------------------------------------------
def test_situations_have_lifecycle_and_no_repeats(client):
    from shared.cricket.replay import ReplayService
    from shared.db import Database
    d = Database(default_db_path())
    d.open()
    tl = ReplayService(d).get(IPL)
    ev = detect_all(tl, len(tl.events) - 1)
    sits = [e for e in ev if e["type"] == "situation"]
    chase = [e for e in sits if e["situation_id"] == "inn2:chase"]
    assert chase[0]["lifecycle"] == "new" and chase[-1]["lifecycle"] == "ended"
    assert len(chase) < 12                                            # not one per over (the chase spans 20 overs)
    balls = [e["balls"] for e in chase if e["lifecycle"] == "changed" and e["significance"] == "notable"]
    assert all(b - a >= 12 for a, b in zip(balls, balls[1:], strict=False))   # cooldown between notable changes
    # a situation that starts and ends inside one skipped interval is still delivered by a jump
    surge = next(e for e in sits if e["title"].startswith("Scoring surge") and e["lifecycle"] == "new")
    end = next(e for e in sits if e["situation_id"] == surge["situation_id"] and e["lifecycle"] == "ended")
    with EventLog().at(tl, end["position"] + 1) as (st, events):
        from features.f1_tracking.tracking import resolve
        ctx = resolve(Preferences(alerts="detailed", event_alerts={"situation": True}), tl, st)
    decided = decide_all(events, ctx, "t20")
    lo, hi = surge["position"] - 1, end["position"] + 1
    jump = notifications(decided, lo, hi)
    due = [e for e in decided if e["notify"] and lo < e["position"] <= hi]
    assert surge["id"] in {e["id"] for e in due}
    assert sum(len(n["items"]) + n["more"] for n in jump) == len(due)    # counted even when not listed
    d.close()


def test_balanced_keeps_wickets_and_direct_situations_only(client):
    """M6-V (KI-038): Balanced keeps wickets, milestones and the result, drops indirect contextual follow-ups and
    repeated spells; Detailed still notifies them and every event stays in the event log."""
    def events(prefs):
        return client.post(f"/api/replay/{IPL}/events", json={"preferences": prefs, "position": 511}).json()["events"]
    bal, det = events({**P["aarav"], "alerts": "balanced"}), events(P["aarav"])
    assert len(bal) == len(det)                                           # nothing removed from the log
    sent = {e["type"] for e in bal if e["notify"]}
    assert {"wicket", "result", "innings_end"} <= sent and "bowler_return" not in sent
    assert not any(e["notify"] and e["type"] in ("situation", "wicket_over") and e["relevance"] != "direct"
                   for e in bal)
    assert sum(e["notify"] for e in det) > sum(e["notify"] for e in bal)


def test_silent_and_notification_titles_are_short(client):
    body = {"preferences": {**P["aarav"], "alerts": "silent"}, "position": 300, "since": 0}
    assert client.post(f"/api/replay/{IPL}/events", json=body).json()["notifications"] == []
    out = client.post(f"/api/replay/{IPL}/events", json={**body, "preferences": P["aarav"], "since": 160}).json()
    assert all(len(n["title"]) <= 70 for n in out["notifications"])


def test_tracking_boundaries_and_team_names(client):
    before = client.get(f"/api/replay/{IPL}/participants", params={"position": 189}).json()
    after = client.get(f"/api/replay/{IPL}/participants", params={"position": 190}).json()
    assert ROHIT not in {p["player_id"] for p in before} and ROHIT in {p["player_id"] for p in after}
    f = client.post(f"/api/replay/{IPL}/feed", json={"preferences": {**P["neutral"], "players": [ROHIT, "fe93fd9d"],
                                                                     "teams": ["chennai-super-kings"]},
                                                     "position": 100}).json()
    assert f["participation"][ROHIT] == "unconfirmed" and f["participation"]["chennai-super-kings"] == "not_in_match"
    end = client.post(f"/api/replay/{IPL}/feed", json={"preferences": {**P["neutral"], "players": ["fe93fd9d"]},
                                                       "position": 511}).json()
    assert end["participation"]["fe93fd9d"] == "did_not_play"
    names = {p["preferences"]["persona_id"]: p["names"] for p in client.get("/api/personas/presets").json()}
    assert names["rajesh"]["mumbai-indians"] == "Mumbai Indians"


def test_standard_evidence_is_not_described_as_limited(client):
    """KI-041 (M7): an over-cautious 'limited sample' on standard evidence is rejected; the check is pure."""
    from shared.ai import grounding
    args = dict(evidence_ids=[], allowed_evidence=set(), known_names=set(), allowed_names=set(), complete=False,
                limited=False)
    assert grounding.check(["The sample is limited here."], set(), any_limited=False, **args)
    assert not grounding.check(["The sample is limited here."], set(), any_limited=True, **args)
    assert not grounding.check(["The sample is limited here."], set(), **args)            # check skipped
    assert grounding.check(["Mounting pressure on MI."], set(), supplied_text="{}", **args)
    assert not grounding.check(["Bowling pressure index."], set(), supplied_text='{"x": "pressure"}', **args)


def test_stored_explanation_is_served_when_ai_is_off(client, tmp_path):
    """M9.1: with no provider, a validated stored record is still used (the F5 path must not skip the cache)."""
    seen = []
    m = use(client, grounded)
    first = client.app.state.ai.generate
    client.app.state.ai.generate = lambda req: seen.append(req) or first(req)
    produced = explain(client, [KOHLI_BUMRAH])[0]
    assert produced["source"] == "mock" and m.calls == 1
    off = AIProvider(AIConfig(enabled=False, state_path=str(tmp_path / "s.db"), cache_size=64))
    off.dataset = client.app.state.ai.dataset
    req = seen[0]
    off.store.put(off.key(req), {"task": req.task, "prompt_version": req.prompt_version, "provider": off.cfg.provider,
                                 "model": off.cfg.model, "dataset": off.dataset, "source": "ai",
                                 "output": {k: produced[k] for k in ("headline", "explanation", "observations",
                                                                     "evidence_ids", "focus")}, "meta": {}})
    client.app.state.ai = off
    again = explain(client, [KOHLI_BUMRAH])[0]
    assert again["source"] == "ai_cached" and again["meta"]["cache"] == "runtime"
    assert off.status()["budget"]["attempts_used"] == 0
