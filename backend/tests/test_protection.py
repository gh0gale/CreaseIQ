"""M9.1 / KI-043: per-client rate limits, trusted-proxy client resolution, body-size bound and bounded limiter state."""
import ipaddress

import pytest
from fastapi.testclient import TestClient

from app.main import create_app
from app.protection import Limits, client_ip
from shared.ai.provider import AIConfig, AIProvider
from shared.db import default_db_path

pytestmark = pytest.mark.skipif(not default_db_path().exists(), reason="data build not present")
P = {"persona_id": "custom", "label": "Custom"}


def app_with(**kw):
    return TestClient(create_app(ai=AIProvider(AIConfig(enabled=False)), limits=Limits(**kw)))


def test_ai_routes_get_429_with_retry_after_and_general_routes_continue():
    with app_with(per_minute=(1200, 900, 6), burst=(120, 90, 2)) as c:
        body = {"preferences": P, "position": 40, "kind": "match_so_far"}
        codes = [c.post("/api/replay/1473458/summary", json=body).status_code for _ in range(3)]
        assert codes[:2] == [200, 200] and codes[2] == 429
        r = c.post("/api/replay/1473458/summary", json=body)
        assert r.status_code == 429 and int(r.headers["retry-after"]) >= 1 and "detail" in r.json()
        assert c.get("/api/health").status_code == 200                # other classes have their own bucket


def test_oversized_body_is_rejected():
    with app_with(max_body_bytes=2_000) as c:
        r = c.post("/api/personas/interpret", content=b"{" + b" " * 5_000 + b"}",
                   headers={"content-type": "application/json"})
        assert r.status_code == 413


def test_interpret_text_and_positions_are_bounded():
    with app_with() as c:
        long = c.post("/api/personas/interpret", json={"text": "x" * 501, "current": P})
        assert long.status_code == 422
        far = c.post("/api/replay/1473458/feed", json={"preferences": P, "position": 9_999})
        assert far.status_code == 422
        beyond = c.post("/api/replay/1473458/feed", json={"preferences": P, "position": 4_000})
        assert beyond.status_code == 422                                # beyond the end of this match


def test_forwarded_for_is_trusted_only_from_a_trusted_proxy():
    nets = (ipaddress.ip_network("10.0.0.0/8"),)
    h = [(b"x-forwarded-for", b"6.6.6.6, 203.0.113.9, 10.1.1.1")]
    assert client_ip({"client": ("10.0.0.2", 1), "headers": h}, nets) == "203.0.113.9"
    assert client_ip({"client": ("198.51.100.7", 1), "headers": h}, nets) == "198.51.100.7"   # spoofed header ignored
    assert client_ip({"client": ("10.0.0.2", 1), "headers": h}, ()) == "10.0.0.2"


def test_limiter_state_is_bounded():
    from app.protection import Protection
    p = Protection(None, Limits(max_clients=50))
    for i in range(500):
        p._take(f"192.0.2.{i % 256}-{i}", 0)
    assert len(p._buckets) == 50


def test_security_headers_and_opt_in_client_logging(caplog):
    with app_with(log_clients=True) as c, caplog.at_level("WARNING", logger="protection"):
        r = c.get("/api/ready", headers={"x-forwarded-for": "203.0.113.9"})
        assert r.headers["x-content-type-options"] == "nosniff" and r.headers["x-frame-options"] == "DENY"
        assert r.headers["referrer-policy"] == "no-referrer"
    # no trusted proxies: the forwarded value is logged for observation but never used as the client
    assert "x-forwarded-for='203.0.113.9' resolved=testclient" in caplog.text
