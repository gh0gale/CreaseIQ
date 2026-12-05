"""API abuse protection for the public showcase (M9.1, KI-043): one ASGI middleware, no authentication.

Entry point: `Protection` (added in app.main.create_app). For every /api request it:
  1. resolves the client address (X-Forwarded-For is honoured only when the direct peer is a trusted proxy);
  2. applies a per-client token bucket for the route's class (general, heavy analytics, AI), answering 429 with
     Retry-After when the bucket is empty;
  3. rejects request bodies above MAX_BODY_BYTES (413), by Content-Length and while streaming;
  4. bounds concurrent heavy and AI requests across all clients (503 with Retry-After when no slot frees in time).
Limiter state is an LRU of at most RATE_LIMIT_MAX_CLIENTS buckets, so memory stays bounded under address churn.
Per-field bounds (positions, ids, list and text lengths) stay in the Pydantic contracts and route parameters.

Single-instance only: buckets live in process memory. Behind several instances each enforces its own limits.

`SecurityHeaders` (outermost) adds conservative headers to every response: no MIME sniffing, no framing, no referrer.
LOG_CLIENT_ADDRESSES=true logs the peer, X-Forwarded-For and resolved client of /api/ready requests, so the host's
proxy chain can be observed once to set TRUSTED_PROXIES; turn it off afterwards (addresses are personal data).
"""
from __future__ import annotations

import asyncio
import ipaddress
import json
import logging
import os
import re
import threading
import time
from collections import OrderedDict
from dataclasses import dataclass

from shared.ai.provider import _env_file

log = logging.getLogger("protection")
AI_ROUTES = re.compile(r"^/api/(replay/[^/]+/(explanations|summary)|personas/interpret)$")
HEAVY_ROUTES = re.compile(r"^/api/(replay/[^/]+/(feed|events|intelligence(/\w+)?|analysis|context|participants)"
                          r"|history/query|personas/recommendations|players|matches)$")


@dataclass(frozen=True)
class Limits:
    enabled: bool = True
    per_minute: tuple[int, int, int] = (1200, 900, 60)      # general, heavy, ai (sustained rate per client)
    burst: tuple[int, int, int] = (120, 90, 20)
    max_body_bytes: int = 32_768
    expensive_concurrency: int = 6
    slot_wait_s: float = 8.0
    max_clients: int = 10_000
    trusted_proxies: tuple = ()
    log_clients: bool = False

    @classmethod
    def from_env(cls) -> Limits:
        e, d = {**_env_file(), **os.environ}, cls()      # backend/.env, then the real environment

        def num(name: str, default: int) -> int:
            return max(1, int(e.get(name, default)))
        nets = tuple(ipaddress.ip_network(x.strip(), strict=False)
                     for x in e.get("TRUSTED_PROXIES", "").split(",") if x.strip())
        return cls(enabled=e.get("RATE_LIMIT_ENABLED", "true").lower() not in ("0", "false", "no", "off"),
                   per_minute=(num("RATE_LIMIT_GENERAL_PER_MINUTE", d.per_minute[0]),
                               num("RATE_LIMIT_HEAVY_PER_MINUTE", d.per_minute[1]),
                               num("RATE_LIMIT_AI_PER_MINUTE", d.per_minute[2])),
                   max_body_bytes=num("MAX_BODY_BYTES", d.max_body_bytes),
                   expensive_concurrency=num("EXPENSIVE_CONCURRENCY", d.expensive_concurrency),
                   max_clients=num("RATE_LIMIT_MAX_CLIENTS", d.max_clients), trusted_proxies=nets,
                   log_clients=e.get("LOG_CLIENT_ADDRESSES", "false").lower() in ("1", "true", "yes", "on"))


class BodyTooLarge(Exception):
    pass


class Protection:
    def __init__(self, app, limits: Limits | None = None):
        self.app, self.limits = app, limits or Limits.from_env()
        self._buckets: OrderedDict[tuple[str, int], tuple[float, float]] = OrderedDict()   # (tokens, last time)
        self._lock = threading.Lock()
        self._slots: asyncio.Semaphore | None = None
        self.rejected = {"rate_limited": 0, "too_large": 0, "busy": 0}

    async def __call__(self, scope, receive, send):
        if self.limits.log_clients and scope["type"] == "http" and scope["path"] == "/api/ready":
            xff = dict(scope.get("headers") or []).get(b"x-forwarded-for", b"").decode("latin-1")
            log.warning("client address: peer=%s x-forwarded-for=%r resolved=%s", (scope.get("client") or ("?",))[0],
                        xff, client_ip(scope, self.limits.trusted_proxies))
        if scope["type"] != "http" or not scope["path"].startswith("/api/") or not self.limits.enabled:
            return await self.app(scope, receive, send)
        if scope["method"] == "OPTIONS":                        # CORS preflight: cheap, never limited
            return await self.app(scope, receive, send)
        path = scope["path"]
        kind = 2 if AI_ROUTES.match(path) else 1 if HEAVY_ROUTES.match(path) else 0
        wait = self._take(client_ip(scope, self.limits.trusted_proxies), kind)
        if wait:
            self.rejected["rate_limited"] += 1
            return await _reply(send, 429, "Too many requests; slow down and retry shortly.", wait)
        length = dict(scope.get("headers") or []).get(b"content-length")
        if length is not None and (not length.isdigit() or int(length) > self.limits.max_body_bytes):
            self.rejected["too_large"] += 1
            return await _reply(send, 413, "Request body too large.")
        if kind == 0:
            return await self._forward(scope, receive, send)
        if self._slots is None:
            self._slots = asyncio.Semaphore(self.limits.expensive_concurrency)
        try:
            await asyncio.wait_for(self._slots.acquire(), self.limits.slot_wait_s)
        except asyncio.TimeoutError:
            self.rejected["busy"] += 1
            return await _reply(send, 503, "The server is busy; retry shortly.", 2)
        try:
            await self._forward(scope, receive, send)
        finally:
            self._slots.release()

    async def _forward(self, scope, receive, send):
        seen, started = 0, False

        async def capped_receive():
            nonlocal seen
            msg = await receive()
            if msg["type"] == "http.request":
                seen += len(msg.get("body", b""))
                if seen > self.limits.max_body_bytes:
                    raise BodyTooLarge
            return msg

        async def tracked_send(msg):
            nonlocal started
            started = started or msg["type"] == "http.response.start"
            await send(msg)
        try:
            await self.app(scope, capped_receive, tracked_send)
        except BodyTooLarge:
            self.rejected["too_large"] += 1
            if not started:
                await _reply(send, 413, "Request body too large.")

    def _take(self, ip: str, kind: int) -> int:
        """Token bucket per (client, class). Returns 0 when allowed, else whole seconds until a token is available."""
        rate = self.limits.per_minute[kind] / 60.0
        burst = self.limits.burst[kind]
        now = time.monotonic()
        with self._lock:
            tokens, last = self._buckets.pop((ip, kind), (float(burst), now))
            tokens = min(burst, tokens + (now - last) * rate)
            allowed = tokens >= 1
            self._buckets[(ip, kind)] = (tokens - 1 if allowed else tokens, now)
            while len(self._buckets) > self.limits.max_clients:
                self._buckets.popitem(last=False)
        return 0 if allowed else max(1, int((1 - tokens) / rate + 0.999))


def client_ip(scope, trusted: tuple) -> str:
    """The direct peer, unless it is a trusted proxy: then the right-most X-Forwarded-For entry that is not itself a
    trusted proxy (entries to its left are client-supplied and can be forged)."""
    peer = (scope.get("client") or ("unknown", 0))[0]
    if not trusted or not _trusted(peer, trusted):
        return peer
    xff = dict(scope.get("headers") or []).get(b"x-forwarded-for", b"").decode("latin-1")
    for hop in reversed([h.strip() for h in xff.split(",") if h.strip()]):
        if not _trusted(hop, trusted):
            return hop
    return peer


def _trusted(addr: str, nets: tuple) -> bool:
    try:
        ip = ipaddress.ip_address(addr)
    except ValueError:
        return False
    return any(ip in n for n in nets)


async def _reply(send, status: int, detail: str, retry_after: int | None = None):
    headers = [(b"content-type", b"application/json")]
    if retry_after:
        headers.append((b"retry-after", str(retry_after).encode()))
    await send({"type": "http.response.start", "status": status, "headers": headers})
    await send({"type": "http.response.body", "body": json.dumps({"detail": detail}).encode()})


SECURITY_HEADERS = [(b"x-content-type-options", b"nosniff"), (b"x-frame-options", b"DENY"),
                    (b"referrer-policy", b"no-referrer"), (b"cross-origin-resource-policy", b"cross-origin")]


class SecurityHeaders:
    """Adds SECURITY_HEADERS to every HTTP response (JSON API: nothing to frame, sniff or refer)."""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)

        async def with_headers(msg):
            if msg["type"] == "http.response.start":
                msg = {**msg, "headers": [*msg.get("headers", []), *SECURITY_HEADERS]}
            await send(msg)
        await self.app(scope, receive, with_headers)
