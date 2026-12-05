"""Functional tests exercise many requests from one client; API rate limits are tested separately with explicit
Limits (tests/test_protection.py)."""
import os

os.environ.setdefault("RATE_LIMIT_ENABLED", "false")
os.environ.setdefault("AI_STATE_PATH", ":memory:")       # never touch the host's AI ledger or runtime cache
os.environ.setdefault("AI_PREPARED_PATH", "")
os.environ.setdefault("AI_ENABLED", "false")                # no test may reach the real provider
