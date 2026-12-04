"""Shared AI provider (M6, P-027): one provider-independent entry point for every grounded generation task.

Features build their own evidence package, prompt and validator; this module only sends a typed request, enforces
structured JSON output, validates it, and handles caching, in-flight deduplication, concurrency, timeouts, bounded
retries, error classification and metadata. It never invents content: on any failure the caller receives a
classified error and uses its deterministic fallback.

Entry point:
  AIProvider.generate(GenerationRequest) -> GenerationResult
      1. disabled / unconfigured        -> status "unavailable" (no network call)
      2. cache lookup by request key    -> source "ai_cached" (or "mock_cached")
      3. in-flight deduplication        -> a concurrent identical request waits for the first one
      4. concurrency slot (bounded)     -> status "busy" if no slot frees within the timeout
      5. transport call + bounded retry -> timeout / rate_limited / server_error / auth_error / blocked
      6. JSON parse + caller validation -> one regeneration with the validation errors, else "invalid_output"
      7. cache store, metadata          -> source "ai" (or "mock" when a test transport produced the text)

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

GEMINI_URL = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
RETRYABLE = frozenset({"timeout", "rate_limited", "server_error"})
ENV_FILE = Path(__file__).resolve().parents[2] / ".env"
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
            cache_size=max(16, int(e.get("AI_CACHE_SIZE", d.cache_size))))

    @property
    def ready(self) -> bool:
        return self.enabled and self.provider == "gemini" and bool(self.api_key)

    def public(self) -> dict:
        """Safe description for the status endpoint (never the key)."""
        return {"enabled": self.enabled, "provider": self.provider, "model": self.model, "configured": self.ready,
                "timeout_seconds": self.timeout_s, "max_concurrency": self.max_concurrency,
                "cache_size": self.cache_size}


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
        self._cache: OrderedDict[str, dict] = OrderedDict()
        self._inflight: dict[str, threading.Event] = {}
        self._lock = threading.Lock()
        self._slots = threading.BoundedSemaphore(self.cfg.max_concurrency)
        self.counters = {"calls": 0, "cache_hits": 0, "failures": 0, "input_tokens": 0, "output_tokens": 0,
                         "regenerations": 0, "failure_kinds": {}}

    @property
    def ready(self) -> bool:
        return self.mock or self.cfg.ready

    def status(self) -> dict:
        with self._lock:
            return {**self.cfg.public(), "configured": self.ready, "mock": self.mock, "cached": len(self._cache),
                    **self.counters, "failure_kinds": dict(self.counters["failure_kinds"])}

    def key(self, req: GenerationRequest) -> str:
        ident = [req.task, req.prompt_version, self.cfg.provider, self.cfg.model, req.cache_key]
        return hashlib.sha256(json.dumps(ident).encode()).hexdigest()[:32]

    def generate(self, req: GenerationRequest) -> GenerationResult:
        if not self.ready:
            reason = "AI disabled (AI_ENABLED)" if not self.cfg.enabled else "no provider credentials configured"
            return GenerationResult("unavailable", "none", errors=[reason], meta=self._meta(req, None))
        k = self.key(req)
        while True:
            with self._lock:
                hit = self._cache.get(k)
                if hit is not None:
                    self._cache.move_to_end(k)
                    self.counters["cache_hits"] += 1
                    return GenerationResult("ok", hit["source"] + "_cached", hit["output"], meta=hit["meta"])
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
                                                                 "blocked", "invalid_output") else "error",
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
                    with self._lock:
                        self._cache[k] = {"output": out, "meta": meta, "source": source}
                        while len(self._cache) > self.cfg.cache_size:
                            self._cache.popitem(last=False)
                    return GenerationResult("ok", source, out, meta=meta)
                feedback = errors
                if not regen:
                    self._count("regenerations")
            self._fail(req, "invalid_output", feedback)
            return GenerationResult("invalid_output", "none", errors=feedback, meta=self._meta(req, t0, attempts, usage))
        finally:
            self._slots.release()

    def _call(self, req: GenerationRequest, feedback) -> tuple[dict, dict, int]:
        body = gemini_body(req, self.cfg, feedback)
        for attempt in range(self.cfg.max_retries + 1):
            try:
                self._count("calls")
                out, usage = self._transport(body, self.cfg)
                with self._lock:
                    self.counters["input_tokens"] += usage.get("input_tokens") or 0
                    self.counters["output_tokens"] += usage.get("output_tokens") or 0
                return out, usage, attempt + 1
            except ProviderError as e:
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
