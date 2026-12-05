"""M9.1: application-wide AI budget, persistent and prepared cache, and fail-safe behaviour of the shared provider.
No network: every provider response comes from a scripted transport or a record written to the store."""
import json

from shared.ai.provider import AIConfig, AIProvider, GenerationRequest, ProviderError
from shared.ai.store import Budget, CacheStore

SCHEMA = {"type": "object", "additionalProperties": False, "required": ["text"],
          "properties": {"text": {"type": "string", "maxLength": 80}}}


def req(key="k1", validate=lambda o: []):
    return GenerationRequest("explanation", "t.1", "system", "Facts (JSON):\n{}", SCHEMA, key, validate)


class Transport:
    def __init__(self, *outcomes):
        self.outcomes, self.calls = list(outcomes), 0

    def __call__(self, body, cfg):
        self.calls += 1
        o = self.outcomes.pop(0) if len(self.outcomes) > 1 else self.outcomes[0]
        if isinstance(o, Exception):
            raise o
        return o, {"input_tokens": 40, "output_tokens": 10}


def test_budget_limits_attempts_and_cache_hits_are_free(tmp_path):
    cfg = AIConfig(state_path=str(tmp_path / "s.db"), daily_attempts=2, daily_tokens=10_000_000)
    t = Transport({"text": "ok"})
    p = AIProvider(cfg, transport=t)
    assert p.generate(req("a")).source == "mock"
    assert p.generate(req("a")).source == "mock_cached"            # cache hit: no attempt reserved
    assert p.generate(req("b")).ok
    third = p.generate(req("c"))
    assert third.status == "budget_exhausted" and t.calls == 2
    u = p.status()["budget"]
    assert u["attempts_used"] == 2 and u["tokens_measured"] == 100 and u["tokens_estimated"] == 0
    assert u["denied"] == 1 and p.status()["generation"] == "enabled"   # mock providers stay enabled for tests


def test_retries_and_regenerations_each_reserve_an_attempt(tmp_path):
    cfg = AIConfig(state_path=str(tmp_path / "s.db"), daily_attempts=10, max_retries=1)
    t = Transport(ProviderError("timeout"), {"text": "x" * 200}, {"text": "fine"})
    p = AIProvider(cfg, transport=t)
    r = p.generate(req("a", validate=lambda o: ["bad"] if o["text"] != "fine" else []))
    assert r.ok and t.calls == 3 and p.status()["budget"]["attempts_used"] == 3
    # the timed-out attempt reported no usage, so its estimate stays charged
    assert p.status()["budget"]["tokens_estimated"] > 0


def test_budget_survives_restart_and_fails_safe(tmp_path):
    path = str(tmp_path / "s.db")
    b = Budget(path, 1, 10_000)
    assert b.reserve(100) is not None
    assert Budget(path, 1, 10_000).reserve(100) is None             # same day, new process: limit already used
    broken = Budget(str(tmp_path), 5, 10_000)                       # a directory is not a database
    assert broken.reserve(1) is None and broken.usage()["store_ok"] is False


def test_token_limit_is_enforced_before_the_call(tmp_path):
    p = AIProvider(AIConfig(state_path=str(tmp_path / "s.db"), daily_tokens=500, max_output_tokens=1024),
                   transport=Transport({"text": "ok"}))
    assert p.generate(req()).status == "budget_exhausted"


def _record(p: AIProvider, **change):
    return {"task": "explanation", "prompt_version": "t.1", "provider": p.cfg.provider, "model": p.cfg.model,
            "dataset": p.dataset, "source": "ai", "output": {"text": "stored"}, "meta": {"generated_at": "x"}, **change}


def test_persistent_cache_is_reused_after_restart_without_ai(tmp_path):
    path = str(tmp_path / "s.db")
    off = AIConfig(enabled=False, state_path=path)
    p = AIProvider(off)
    p.store.put(p.key(req()), _record(p))
    again = AIProvider(off)                                         # restart with AI disabled
    r = again.generate(req())
    assert r.ok and r.source == "ai_cached" and r.meta["cache"] == "runtime" and r.output == {"text": "stored"}
    assert again.status()["budget"]["attempts_used"] == 0 and again.status()["generation"] == "disabled"
    assert again.generate(req("other")).status == "unavailable"


def test_incompatible_or_invalid_records_are_not_reused(tmp_path):
    path = str(tmp_path / "s.db")
    p = AIProvider(AIConfig(enabled=False, state_path=path))
    p.store.put(p.key(req("v")), _record(p, prompt_version="t.0"))        # wrong prompt version
    p.store.put(p.key(req("m")), _record(p, source="mock"))               # mocked output is never genuine
    p.store.put(p.key(req("g")), _record(p))                              # fails today's grounding check
    assert p.generate(req("v")).status == "unavailable"
    assert p.generate(req("m")).status == "unavailable"
    assert p.generate(req("g", validate=lambda o: ["number not in facts"])).status == "unavailable"


def test_prepared_artifact_is_served_read_only(tmp_path):
    p = AIProvider(AIConfig(enabled=False))
    art = tmp_path / "prepared.json"
    art.write_text(json.dumps({"records": [{"key": p.key(req()), **_record(p)}]}), encoding="utf-8")
    fresh = AIProvider(AIConfig(enabled=False, prepared_path=str(art)))
    r = fresh.generate(req())
    assert r.source == "ai_cached" and r.meta["cache"] == "prepared"
    assert CacheStore(None, 100, art).size() == {"runtime": 0, "prepared": 1, "persistent": False}


def test_ephemeral_storage_disables_dynamic_generation(tmp_path):
    p = AIProvider(AIConfig(api_key="placeholder", state_path=""))          # no persistent ledger
    r = p.generate(req())
    assert r.status == "unavailable" and "not persistent" in r.errors[0]
    assert p.status()["generation"] == "ephemeral_storage"
    q = AIProvider(AIConfig(api_key="placeholder", state_path=str(tmp_path / "s.db"), state_persistent=False))
    assert q.generation() == "ephemeral_storage"


def test_oversized_input_is_refused_without_a_call(tmp_path):
    t = Transport({"text": "ok"})
    p = AIProvider(AIConfig(state_path=str(tmp_path / "s.db"), max_input_chars=1_000), transport=t)
    big = GenerationRequest("explanation", "t.1", "s", "x" * 2_000, SCHEMA, "k")
    assert p.generate(big).status == "error" and t.calls == 0
