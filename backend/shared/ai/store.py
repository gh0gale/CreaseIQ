"""Persistent AI state (M9.1): the application-wide daily budget ledger and the generation cache.

One SQLite file (`AI_STATE_PATH`, single instance) holds both, so a restart keeps today's spend and every validated
generation. A read-only prepared artifact (`ai_prepared.json`, built by `python -m tools.prepare_ai`) ships the
guided-tour narration so a fresh host can serve it without calling the provider.

Entry points (used only by shared/ai/provider.py):
  Budget.reserve(estimated_tokens) -> Reservation | None   atomic check-and-reserve of one provider attempt
  Budget.settle(reservation, usage)                       replace the estimate with reported usage when present
  Budget.usage() -> dict                                  non-sensitive counters for /api/ai/status
  CacheStore.get(key) / CacheStore.put(key, record)       runtime cache (bounded) plus the prepared artifact

Budget policy: one ledger row per UTC day; the day resets at 00:00 UTC. Every provider attempt (first try, retry or
regeneration) reserves one attempt and an estimated token count before the call. After the call the estimate is
released and the measured total (input + output + thinking tokens, as reported) is added; when the provider reports no
usage (errors, timeouts) the estimate stays charged and is reported separately as estimated. If the ledger cannot be
read or written, reservation fails: no provider call is made without a recorded reservation.
"""
from __future__ import annotations

import datetime as dt
import json
import logging
import sqlite3
import threading
from dataclasses import dataclass
from pathlib import Path

log = logging.getLogger("ai")

SCHEMA = """
CREATE TABLE IF NOT EXISTS budget (day TEXT PRIMARY KEY, attempts INTEGER NOT NULL DEFAULT 0,
    measured_tokens INTEGER NOT NULL DEFAULT 0, estimated_tokens INTEGER NOT NULL DEFAULT 0,
    denied INTEGER NOT NULL DEFAULT 0);
CREATE TABLE IF NOT EXISTS cache (key TEXT PRIMARY KEY, record TEXT NOT NULL, created TEXT NOT NULL);
"""


def today() -> str:
    return dt.datetime.now(dt.timezone.utc).date().isoformat()


def _connect(path: str) -> sqlite3.Connection:
    if path != ":memory:":
        Path(path).parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(path, timeout=5, isolation_level=None, check_same_thread=False)
    con.execute("PRAGMA journal_mode=WAL" if path != ":memory:" else "PRAGMA journal_mode=MEMORY")
    con.executescript(SCHEMA)
    return con


@dataclass(frozen=True)
class Reservation:
    day: str
    estimated_tokens: int


class Budget:
    def __init__(self, path: str, daily_attempts: int, daily_tokens: int):
        self.path, self.daily_attempts, self.daily_tokens = path, daily_attempts, daily_tokens
        self._lock = threading.Lock()
        self._con: sqlite3.Connection | None = None
        self.error: str | None = None
        try:
            self._con = _connect(path)
        except (sqlite3.Error, OSError) as e:
            self.error = f"budget store unavailable ({type(e).__name__})"
            log.error("AI budget store could not be opened: %s", type(e).__name__)

    def reserve(self, estimated_tokens: int) -> Reservation | None:
        """Atomically reserve one attempt; None when the daily limit is reached or the store is unavailable."""
        if self._con is None:
            return None
        day = today()
        with self._lock:
            try:
                self._con.execute("BEGIN IMMEDIATE")
                self._con.execute("INSERT OR IGNORE INTO budget(day) VALUES (?)", (day,))
                attempts, measured, estimated = self._con.execute(
                    "SELECT attempts, measured_tokens, estimated_tokens FROM budget WHERE day = ?", (day,)).fetchone()
                if attempts + 1 > self.daily_attempts or measured + estimated + estimated_tokens > self.daily_tokens:
                    self._con.execute("UPDATE budget SET denied = denied + 1 WHERE day = ?", (day,))
                    self._con.execute("COMMIT")
                    return None
                self._con.execute("UPDATE budget SET attempts = attempts + 1, estimated_tokens = estimated_tokens + ?"
                                  " WHERE day = ?", (estimated_tokens, day))
                self._con.execute("COMMIT")
                return Reservation(day, estimated_tokens)
            except sqlite3.Error as e:
                self._rollback()
                self.error = f"budget store error ({type(e).__name__})"
                log.error("AI budget reservation failed: %s", type(e).__name__)
                return None

    def settle(self, r: Reservation, usage: dict | None) -> None:
        """Swap the estimate for the reported total; without reported usage the estimate stays charged."""
        measured = sum((usage or {}).get(k) or 0 for k in ("input_tokens", "output_tokens", "thinking_tokens"))
        if self._con is None or not measured:
            return
        with self._lock:
            try:
                self._con.execute("UPDATE budget SET estimated_tokens = MAX(0, estimated_tokens - ?),"
                                  " measured_tokens = measured_tokens + ? WHERE day = ?",
                                  (r.estimated_tokens, measured, r.day))
            except sqlite3.Error as e:
                self.error = f"budget store error ({type(e).__name__})"
                log.error("AI budget settlement failed: %s", type(e).__name__)

    def usage(self) -> dict:
        row = None
        if self._con is not None:
            with self._lock:
                try:
                    row = self._con.execute("SELECT attempts, measured_tokens, estimated_tokens, denied FROM budget"
                                            " WHERE day = ?", (today(),)).fetchone()
                except sqlite3.Error:
                    row = None
        attempts, measured, estimated, denied = row or (0, 0, 0, 0)
        return {"day_utc": today(), "resets": "00:00 UTC", "attempts_used": attempts,
                "attempts_limit": self.daily_attempts, "tokens_measured": measured, "tokens_estimated": estimated,
                "tokens_limit": self.daily_tokens, "denied": denied, "store_ok": self._con is not None,
                "exhausted": attempts >= self.daily_attempts or measured + estimated >= self.daily_tokens}

    def _rollback(self) -> None:
        try:
            self._con.execute("ROLLBACK")
        except sqlite3.Error:
            pass


class CacheStore:
    """Runtime cache rows (bounded, newest kept) in the state file, plus the read-only prepared artifact.
    Records carry their identity (task, prompt version, provider, model, dataset); the provider re-validates every
    record against the current request before use, so a record is a candidate, never trusted blindly."""

    def __init__(self, path: str | None, max_rows: int, prepared: Path | None):
        self.max_rows = max_rows
        self._lock = threading.Lock()
        self._con: sqlite3.Connection | None = None
        self.prepared: dict[str, dict] = {}
        if path:
            try:
                self._con = _connect(path)
            except (sqlite3.Error, OSError) as e:
                log.error("AI cache store could not be opened: %s", type(e).__name__)
        if prepared is not None and prepared.exists():
            try:
                data = json.loads(prepared.read_text(encoding="utf-8"))
                self.prepared = {r["key"]: r for r in data.get("records", []) if isinstance(r, dict) and "key" in r}
            except (OSError, ValueError) as e:
                log.error("Prepared AI artifact ignored: %s", type(e).__name__)

    def get(self, key: str) -> tuple[dict, str] | None:
        """(record, origin) where origin is "runtime" or "prepared"."""
        if self._con is not None:
            with self._lock:
                try:
                    row = self._con.execute("SELECT record FROM cache WHERE key = ?", (key,)).fetchone()
                except sqlite3.Error:
                    row = None
            if row:
                try:
                    return json.loads(row[0]), "runtime"
                except ValueError:
                    pass
        rec = self.prepared.get(key)
        return (rec, "prepared") if rec else None

    def put(self, key: str, record: dict) -> None:
        if self._con is None:
            return
        with self._lock:
            try:
                self._con.execute("INSERT OR REPLACE INTO cache(key, record, created) VALUES (?, ?, ?)",
                                  (key, json.dumps(record), dt.datetime.now(dt.timezone.utc).isoformat()))
                self._con.execute("DELETE FROM cache WHERE key NOT IN (SELECT key FROM cache ORDER BY created DESC"
                                  " LIMIT ?)", (self.max_rows,))
            except sqlite3.Error as e:
                log.error("AI cache write failed: %s", type(e).__name__)

    def has_records(self) -> bool:
        return bool(self.prepared) or self.size()["runtime"] > 0

    def size(self) -> dict:
        n = 0
        if self._con is not None:
            with self._lock:
                try:
                    n = self._con.execute("SELECT COUNT(*) FROM cache").fetchone()[0]
                except sqlite3.Error:
                    n = 0
        return {"runtime": n, "prepared": len(self.prepared), "persistent": self._con is not None}

    def export(self, keys: list[str]) -> list[dict]:
        """Records for the prepared artifact (tools.prepare_ai)."""
        out = []
        for k in keys:
            hit = self.get(k)
            if hit:
                out.append({"key": k, **hit[0]})
        return out
