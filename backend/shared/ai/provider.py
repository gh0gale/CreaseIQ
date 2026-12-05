"""Shared AI provider (M6, P-027): one provider-independent entry point for every grounded generation task.

Features build their own evidence package, prompt and validator; this module only sends a typed request, enforces
structured JSON output, validates it, and handles caching, in-flight deduplication, concurrency, timeouts, bounded
retries, error classification and metadata. It never invents content: on any failure the caller receives a
classified error and uses its deterministic fallback.

Entry point:
  AIProvider.generate(GenerationRequest) -> GenerationResult
      1. memory cache by request key    -> source "ai_cached" (or "mock_cached")
      2. persistent cache, then the prepared artifact (store.py); each record is re-validated against the current
         request (identity, schema and the caller's grounding check) -> source "ai_cached"
      3. disabled / unconfigured / no persistent state -> status "unavailable" (no network call)
      4. input size bound               -> status "error" (no network call)
      5. in-flight deduplication        -> a concurrent identical request waits for the first one
      6. concurrency slot (bounded)     -> status "busy" if no slot frees within the timeout
      7. per attempt: budget reservation (store.Budget) -> status "budget_exhausted" when the daily limit is reached
         or the ledger is unavailable; then transport call + bounded retry -> timeout / rate_limited / server_error /
         auth_error / blocked
      8. JSON parse + caller validation -> one regeneration with the validation errors, else "invalid_output"
      9. memory and persistent cache store, metadata -> source "ai" (or "mock" when a test transport produced the text)
Cache hits never consume budget. Retries and regenerations each reserve their own attempt.

Configuration comes from environment variables (documented in backend/.env.example); `backend/.env` is read if
present and never overrides the real environment. The API key stays on the backend and is never logged or returned.
Provider: Gemini `generateContent` REST API (structured output through `responseMimeType` + `responseJsonSchema`).
"""
from __future__ import annotations

import hashlib
import json
import logging
import os
import random
import threading
import time
import urllib.error
import urllib.request
from collections import OrderedDict
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path

from shared.ai.store import Budget, CacheStore

GEMINI_URL = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
RETRYABLE = frozenset({"timeout", "rate_limited", "server_error"})
BACKEND = Path(__file__).resolve().parents[2]
ENV_FILE = BACKEND / ".env"
DEFAULT_STATE = BACKEND / "var" / "ai_state.sqlite3"
DEFAULT_PREPARED = BACKEND / "ai_prepared.json"
CHARS_PER_TOKEN = 3                     # conservative input-token estimate before the provider reports usage
log = logging.getLogger("ai")


# ---- configuration ---------------------------------------------------------------------------------------------
def _env_file() -> dict[str, str]:
    if not ENV_FILE.exists():
        return {}
    out = {}
    for line in ENV_FILE.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            k, v = line.split("=", 1)
            out[k.strip()] = v.split(" #", 1)[0].strip().strip('"').strip("'")     # allow trailing comments
    return out


@dataclass(frozen=True)
class AIConfig:
    enabled: bool = True
    provider: str = "gemini"
    model: str = "gemini-3.5-flash-lite"
    api_key: str = field(default="", repr=False)
    timeout_s: float = 12.0
    max_output_tokens: int = 1024
    temperature: float = 0.3
    thinking_level: str = "MINIMAL"        # empty: omit thinkingConfig (models without thinking levels)
    max_retries: int = 1
    max_concurrency: int = 2
    slot_wait_s: float = 2.0
    cache_size: int = 512
    state_path: str = ""                   # SQLite budget ledger + runtime cache; "" = in memory (tests only)
    state_persistent: bool = True          # false on hosts with ephemeral disks: dynamic generation is disabled
    prepared_path: str = ""                # read-only prepared artifact; "" = none
    daily_attempts: int = 300              # provider attempts per UTC day (retries and regenerations count)
    daily_tokens: int = 600_000            # input + output + thinking tokens per UTC day
    max_input_chars: int = 40_000          # system + prompt characters per request
    store_rows: int = 5_000                # runtime cache rows kept in the state file

    @classmethod
    def from_env(cls, env: dict[str, str] | None = None) -> AIConfig:
        e = {**_env_file(), **(env if env is not None else os.environ)}
        d = cls()
        return cls(
            enabled=e.get("AI_ENABLED", "true").lower() not in ("0", "false", "no", "off"),
            provider=e.get("AI_PROVIDER", d.provider).lower(),
            model=e.get("AI_MODEL", d.model),
            api_key=e.get("GEMINI_API_KEY", ""),
            timeout_s=float(e.get("AI_TIMEOUT_SECONDS", d.timeout_s)),
            max_output_tokens=int(e.get("AI_MAX_OUTPUT_TOKENS", d.max_output_tokens)),
            temperature=float(e.get("AI_TEMPERATURE", d.temperature)),
            thinking_level=e.get("AI_THINKING_LEVEL", d.thinking_level).upper(),
            max_retries=min(2, int(e.get("AI_MAX_RETRIES", d.max_retries))),
            max_concurrency=max(1, int(e.get("AI_MAX_CONCURRENCY", d.max_concurrency))),
            slot_wait_s=float(e.get("AI_SLOT_WAIT_SECONDS", d.slot_wait_s)),
            cache_size=max(16, int(e.get("AI_CACHE_SIZE", d.cache_size))),
            state_path=e.get("AI_STATE_PATH", str(DEFAULT_STATE)),
            state_persistent=e.get("AI_STATE_PERSISTENT", "true").lower() not in ("0", "false", "no", "off"),
            prepared_path=e.get("AI_PREPARED_PATH", str(DEFAULT_PREPARED)),
            daily_attempts=max(0, int(e.get("AI_DAILY_ATTEMPTS", d.daily_attempts))),
            daily_tokens=max(0, int(e.get("AI_DAILY_TOKENS", d.daily_tokens))),
            max_input_chars=max(1_000, int(e.get("AI_MAX_INPUT_CHARS", d.max_input_chars))),
            store_rows=max(100, int(e.get("AI_CACHE_STORE_ROWS", d.store_rows))))

    @property
    def ready(self) -> bool:
        return self.enabled and self.provider == "gemini" and bool(self.api_key)

    def public(self) -> dict:
        """Safe description for the status endpoint (never the key)."""
        return {"enabled": self.enabled, "provider": self.provider, "model": self.model, "configured": self.ready,
                "timeout_seconds": self.timeout_s, "max_concurrency": self.max_concurrency,
                "cache_size": self.cache_size, "max_output_tokens": self.max_output_tokens,
                "max_input_chars": self.max_input_chars}


# ---- contracts -------------------------------------------------------------------------------------------------
@dataclass(frozen=True)
class GenerationRequest:
    task: str                         # e.g. "explanation", "catch_up", "post_match", "preferences"
    prompt_version: str
    system: str
    prompt: str                       # the bounded evidence package and instructions (JSON text)
    schema: dict                      # JSON Schema of the structured output
    cache_key: str                    # caller-built identity (dataset, policy, evidence, context, persona focus)
    validate: Callable[[dict], list[str]] = field(compare=False, default=lambda _o: [])


@dataclass
class GenerationResult:
    status: str                       # ok | unavailable | busy | timeout | rate_limited | server_error |
    #                                   auth_error | blocked | invalid_output | error
    source: str                       # ai | ai_cached | mock | mock_cached | none
    output: dict | None = None
    errors: list[str] = field(default_factory=list)
    meta: dict = field(default_factory=dict)

    @property
    def ok(self) -> bool:
        return self.status == "ok"


class ProviderError(Exception):
    def __init__(self, kind: str, detail: str = ""):
        super().__init__(kind)
        self.kind, self.detail = kind, detail


Transport = Callable[[dict, "AIConfig"], tuple[dict, dict]]   # (request body, config) -> (parsed output, usage)


# ---- Gemini transport ------------------------------------------------------------------------------------------
def gemini_transport(body: dict, cfg: AIConfig) -> tuple[dict, dict]:
    """POST generateContent; returns (parsed JSON output, usage). Raises ProviderError with a classified kind."""
    req = urllib.request.Request(GEMINI_URL.format(model=cfg.model), data=json.dumps(body).encode(), method="POST",
                                 headers={"Content-Type": "application/json", "x-goog-api-key": cfg.api_key})
    try:
        with urllib.request.urlopen(req, timeout=cfg.timeout_s) as r:
            data = json.loads(r.read())
    except urllib.error.HTTPError as e:
        kind = ("rate_limited" if e.code == 429 else "auth_error" if e.code in (401, 403)
                else "server_error" if e.code >= 500 else "bad_request")
        raise ProviderError(kind, f"HTTP {e.code}") from None
    except TimeoutError:
        raise ProviderError("timeout") from None
    except urllib.error.URLError as e:
        raise ProviderError("timeout" if "timed out" in str(e.reason) else "network", type(e.reason).__name__) from None
    if data.get("promptFeedback", {}).get("blockReason"):
        raise ProviderError("blocked", data["promptFeedback"]["blockReason"])
    cand = (data.get("candidates") or [{}])[0]
    if cand.get("finishReason") not in (None, "STOP"):
        raise ProviderError("blocked" if cand["finishReason"] in ("SAFETY", "PROHIBITED_CONTENT", "BLOCKLIST", "SPII")
                            else "invalid_output", cand["finishReason"])
    text = "".join(p.get("text", "") for p in (cand.get("content") or {}).get("parts", []))
    try:
        out = json.loads(text)
    except json.JSONDecodeError:
        raise ProviderError("invalid_output", "response is not JSON") from None
    u = data.get("usageMetadata", {})
    usage = {"input_tokens": u.get("promptTokenCount"), "output_tokens": u.get("candidatesTokenCount"),
             "thinking_tokens": u.get("thoughtsTokenCount"), "model_version": data.get("modelVersion")}
    return out, usage


def gemini_body(req: GenerationRequest, cfg: AIConfig, feedback: list[str] | None = None) -> dict:
    prompt = req.prompt
    if feedback:
        prompt += ("\n\nYour previous answer was rejected by validation for these reasons:\n- " + "\n- ".join(feedback)
                   + "\nReturn a corrected answer that uses only the supplied facts.")
    gen = {"responseMimeType": "application/json", "responseJsonSchema": req.schema,
           "maxOutputTokens": cfg.max_output_tokens, "temperature": cfg.temperature}
    if cfg.thinking_level:
        gen["thinkingConfig"] = {"thinkingLevel": cfg.thinking_level}
    return {"systemInstruction": {"parts": [{"text": req.system}]},
            "contents": [{"role": "user", "parts": [{"text": prompt}]}], "generationConfig": gen}


# ---- provider --------------------------------------------------------------------------------------------------
class AIProvider:
    def __init__(self, cfg: AIConfig | None = None, transport: Transport | None = None):
        self.cfg = cfg or AIConfig.from_env()
        self.mock = transport is not None             # tests inject a transport; its output is labelled "mock"
        self._transport = transport or gemini_transport
        self.dataset = ""                             # dataset build version, set by the app; part of every key
        self.budget = Budget(self.cfg.state_path or ":memory:", self.cfg.daily_attempts, self.cfg.daily_tokens)
        # Mock output is never persisted, and mock runs never read genuine prepared output.
        self.store = CacheStore(None if self.mock else self.cfg.state_path or None, self.cfg.store_rows,
                                None if self.mock or not self.cfg.prepared_path else Path(self.cfg.prepared_path))
        self._cache: OrderedDict[str, dict] = OrderedDict()
        self._inflight: dict[str, threading.Event] = {}
        self._lock = threading.Lock()
        self._slots = threading.BoundedSemaphore(self.cfg.max_concurrency)
        self.counters = {"calls": 0, "cache_hits": 0, "failures": 0, "input_tokens": 0, "output_tokens": 0,
                         "regenerations": 0, "failure_kinds": {}}

    @property
    def ready(self) -> bool:
        return self.mock or self.cfg.ready

    @property
    def may_answer(self) -> bool:
        """True when a request could be answered at all: a provider is ready, or stored text may match."""
        return self.ready or bool(self._cache) or self.store.has_records()

    def generation(self) -> str:
        """Whether a new provider call could be made now: enabled | disabled | unconfigured | ephemeral_storage |
        budget_exhausted | budget_unavailable."""
        if self.mock:
            return "enabled"
        if not self.cfg.enabled:
            return "disabled"
        if not self.cfg.ready:
            return "unconfigured"
        if self.cfg.state_path in ("", ":memory:") or not self.cfg.state_persistent:
            return "ephemeral_storage"
        u = self.budget.usage()
        return "budget_unavailable" if not u["store_ok"] else "budget_exhausted" if u["exhausted"] else "enabled"

    def status(self) -> dict:
        with self._lock:
            base = {**self.cfg.public(), "configured": self.ready, "mock": self.mock, "cached": len(self._cache),
                    **self.counters, "failure_kinds": dict(self.counters["failure_kinds"])}
        return {**base, "generation": self.generation(), "budget": self.budget.usage(), "store": self.store.size()}

    def key(self, req: GenerationRequest) -> str:
        ident = [req.task, req.prompt_version, self.cfg.provider, self.cfg.model, self.dataset, req.cache_key]
        return hashlib.sha256(json.dumps(ident).encode()).hexdigest()[:32]

    def generate(self, req: GenerationRequest) -> GenerationResult:
        k = self.key(req)
        while True:
            with self._lock:
                hit = self._cache.get(k)
                if hit is not None:
                    self._cache.move_to_end(k)
                    self.counters["cache_hits"] += 1
                    return GenerationResult("ok", hit["source"] + "_cached", hit["output"], meta=hit["meta"])
            stored = self._stored(req, k)
            if stored is not None:
                return stored
            state = self.generation()
            if state != "enabled":
                reason = {"disabled": "AI disabled (AI_ENABLED)", "unconfigured": "no provider credentials configured",
                          "ephemeral_storage": "dynamic AI disabled: AI state storage is not persistent",
                          "budget_exhausted": "daily AI budget reached; resets 00:00 UTC",
                          "budget_unavailable": "AI budget ledger unavailable"}[state]
                status = "budget_exhausted" if state.startswith("budget") else "unavailable"
                return GenerationResult(status, "none", errors=[reason], meta=self._meta(req, None))
            if len(req.system) + len(req.prompt) > self.cfg.max_input_chars:
                return GenerationResult("error", "none", errors=["request exceeds AI_MAX_INPUT_CHARS"],
                                        meta=self._meta(req, None))
            with self._lock:
                waiter = self._inflight.get(k)
                if waiter is None:
                    self._inflight[k] = threading.Event()
                    break
            if not waiter.wait(self.cfg.timeout_s * (self.cfg.max_retries + 2)):
                return GenerationResult("busy", "none", errors=["identical request still running"], meta=self._meta(req, None))
        try:
            return self._run(req, k)
        finally:
            with self._lock:
                self._inflight.pop(k).set()

    def _run(self, req: GenerationRequest, k: str) -> GenerationResult:
        if not self._slots.acquire(timeout=self.cfg.slot_wait_s):
            return GenerationResult("busy", "none", errors=["provider concurrency limit reached"], meta=self._meta(req, None))
        try:
            t0, feedback, attempts, usage = time.perf_counter(), None, 0, {}
            for regen in (False, True):               # at most one regeneration after a validation failure
                try:
                    out, usage, n = self._call(req, feedback)
                    attempts += n
                except ProviderError as e:
                    self._fail(req, e.kind, [e.detail])
                    return GenerationResult(e.kind if e.kind in ("timeout", "rate_limited", "server_error", "auth_error",
                                                                 "blocked", "invalid_output", "budget_exhausted")
                                            else "error",
                                            "none", errors=[e.kind + (f": {e.detail}" if e.detail else "")],
                                            meta=self._meta(req, t0, attempts + 1, usage))
                out, trimmed = _fit(out, req.schema)
                errors = _schema_errors(out, req.schema) or req.validate(out)
                if not errors:
                    meta = self._meta(req, t0, attempts, usage, regenerated=regen)
                    if trimmed:
                        meta["trimmed"] = trimmed             # fields cut back to whole sentences (no new content)
                    if regen:
                        meta["rejected"] = feedback[:4]       # why the first answer failed (audit, KI-041)
                    source = "mock" if self.mock else "ai"
                    self._remember(k, {"output": out, "meta": meta, "source": source})
                    if not self.mock:
                        self.store.put(k, {"task": req.task, "prompt_version": req.prompt_version,
                                           "provider": self.cfg.provider, "model": self.cfg.model,
                                           "dataset": self.dataset, "source": source, "output": out, "meta": meta})
                    return GenerationResult("ok", source, out, meta=meta)
                feedback = errors
                if not regen:
                    self._count("regenerations")
            self._fail(req, "invalid_output", feedback)
            return GenerationResult("invalid_output", "none", errors=feedback, meta=self._meta(req, t0, attempts, usage))
        finally:
            self._slots.release()

    def _remember(self, k: str, entry: dict) -> None:
        with self._lock:
            self._cache[k] = entry
            self._cache.move_to_end(k)
            while len(self._cache) > self.cfg.cache_size:
                self._cache.popitem(last=False)

    def _stored(self, req: GenerationRequest, k: str) -> GenerationResult | None:
        """A persisted or prepared record, used only if its identity matches and it passes the same schema and
        grounding validation as fresh output against the current request's facts."""
        found = self.store.get(k)
        if found is None:
            return None
        rec, origin = found
        ident = (req.task, req.prompt_version, self.cfg.provider, self.cfg.model, self.dataset, "ai")
        out = rec.get("output")
        if (tuple(rec.get(x) for x in ("task", "prompt_version", "provider", "model", "dataset", "source")) != ident
                or not isinstance(out, dict) or _schema_errors(out, req.schema) or req.validate(out)):
            log.warning("AI %s: %s cache record rejected (identity or validation mismatch)", req.task, origin)
            return None
        meta = {**(rec.get("meta") or {}), "cache": origin}
        self._remember(k, {"output": out, "meta": meta, "source": "ai"})
        self._count("cache_hits")
        return GenerationResult("ok", "ai_cached", out, meta=meta)

    def _call(self, req: GenerationRequest, feedback) -> tuple[dict, dict, int]:
        body = gemini_body(req, self.cfg, feedback)
        estimate = (len(req.system) + len(body["contents"][0]["parts"][0]["text"])) // CHARS_PER_TOKEN \
            + self.cfg.max_output_tokens
        for attempt in range(self.cfg.max_retries + 1):
            reservation = self.budget.reserve(estimate)
            if reservation is None:
                raise ProviderError("budget_exhausted", self.budget.error or "daily AI budget reached")
            try:
                self._count("calls")
                out, usage = self._transport(body, self.cfg)
                self.budget.settle(reservation, usage)
                with self._lock:
                    self.counters["input_tokens"] += usage.get("input_tokens") or 0
                    self.counters["output_tokens"] += usage.get("output_tokens") or 0
                return out, usage, attempt + 1
            except ProviderError as e:
                self.budget.settle(reservation, None)          # no reported usage: the estimate stays charged
                if e.kind not in RETRYABLE or attempt == self.cfg.max_retries:
                    raise
                time.sleep(min(2.0, 0.4 * 2 ** attempt) + random.uniform(0, 0.2))
        raise ProviderError("error")                  # unreachable

    def _fail(self, req: GenerationRequest, kind: str, errors: list[str]) -> None:
        """Count and log a failure by kind (task and short reasons only: never the prompt, output or key)."""
        with self._lock:
            self.counters["failures"] += 1
            self.counters["failure_kinds"][kind] = self.counters["failure_kinds"].get(kind, 0) + 1
        log.warning("AI %s failed (%s): %s", req.task, kind, "; ".join(e for e in errors if e)[:300])

    def _count(self, name: str) -> None:
        with self._lock:
            self.counters[name] += 1

    def _meta(self, req, t0, attempts: int = 0, usage: dict | None = None, regenerated: bool = False) -> dict:
        return {"task": req.task, "prompt_version": req.prompt_version, "provider": self.cfg.provider,
                "model": self.cfg.model, "attempts": attempts, "regenerated": regenerated,
                "latency_ms": None if t0 is None else round(1000 * (time.perf_counter() - t0), 1),
                "usage": usage or {}, "generated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}


def _fit(out, schema: dict, path: str = "$") -> tuple[object, list[str]]:
    """Providers ignore maxLength: cut an overlong string back to its last complete sentence within the limit.
    Dropping whole sentences never adds a claim; grounding then validates the shortened text. A string with no
    sentence end inside the limit is left as it is (and fails the schema check)."""
    if isinstance(out, str) and "maxLength" in schema and len(out) > schema["maxLength"]:
        cut = max(out.rfind(e, 0, schema["maxLength"]) for e in (". ", "! ", "? "))
        if cut > 0:
            return out[:cut + 1], [path]
        return out, []
    if isinstance(out, dict):
        props, fixed, trimmed = schema.get("properties", {}), {}, []
        for k, v in out.items():
            fixed[k], t = _fit(v, props.get(k, {}), f"{path}.{k}")
            trimmed += t
        return fixed, trimmed
    if isinstance(out, list):
        pairs = [_fit(x, schema.get("items", {}), f"{path}[{i}]") for i, x in enumerate(out)]
        return [x for x, _ in pairs], [t for _, ts in pairs for t in ts]
    return out, []


def _schema_errors(out, schema: dict, path: str = "$") -> list[str]:
    """Minimal JSON Schema check for the keywords our schemas use (type, required, properties, items, enum,
    maxLength, maxItems, additionalProperties: false). Providers do not enforce every keyword (maxLength is not)."""
    t = schema.get("type")
    types = t if isinstance(t, list) else [t] if t else []
    py = {"object": dict, "array": list, "string": str, "integer": int, "number": (int, float), "boolean": bool,
          "null": type(None)}
    if types and not any(isinstance(out, py[x]) and not (x in ("integer", "number") and isinstance(out, bool))
                         for x in types):
        return [f"{path}: expected {'/'.join(types)}"]
    errs = []
    if "enum" in schema and out not in schema["enum"]:
        errs.append(f"{path}: value not allowed")
    if isinstance(out, str) and "maxLength" in schema and len(out) > schema["maxLength"]:
        errs.append(f"{path}: longer than {schema['maxLength']} characters")
    if isinstance(out, list):
        if "maxItems" in schema and len(out) > schema["maxItems"]:
            errs.append(f"{path}: more than {schema['maxItems']} items")
        for i, x in enumerate(out):
            errs += _schema_errors(x, schema.get("items", {}), f"{path}[{i}]")
    if isinstance(out, dict):
        props = schema.get("properties", {})
        errs += [f"{path}.{r}: missing" for r in schema.get("required", []) if r not in out]
        if schema.get("additionalProperties") is False:
            errs += [f"{path}.{x}: not allowed" for x in out if x not in props]
        for k, v in out.items():
            if k in props:
                errs += _schema_errors(v, props[k], f"{path}.{k}")
    return errs
