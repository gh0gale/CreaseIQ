"""Read-only access to the analytical DuckDB build. The runtime never writes to the data directory."""
import json
import os
import threading
from pathlib import Path

import duckdb

from f0_data.build import build_version
from f0_data.sources import BUILDS_DIR, read_lock


def default_db_path() -> Path:
    """CRICKET_DB_PATH overrides; otherwise the build matching the pinned lock and current schema version."""
    if env := os.environ.get("CRICKET_DB_PATH"):
        return Path(env)
    return BUILDS_DIR / build_version(read_lock()) / "cricket.duckdb"


class Database:
    def __init__(self, path: Path):
        self.path = path
        self._con: duckdb.DuckDBPyConnection | None = None
        self._lock = threading.Lock()
        self.error: str | None = None
        self.info: dict = {}

    def open(self) -> None:
        if not self.path.exists():
            self.error = f"Analytical database not found at {self.path}. Run the data build (see README)."
            return
        try:
            # DUCKDB_THREADS (optional, M9.2): one thread avoids parallel-scan overhead on a fractional-CPU host.
            threads = os.environ.get("DUCKDB_THREADS", "").strip()
            self._con = duckdb.connect(str(self.path), read_only=True, config={"threads": int(threads)} if threads else {})
            self.info = {k: json.loads(v) for k, v in self._con.execute("SELECT key, value FROM dataset_info").fetchall()}
        except duckdb.Error as e:
            self.error = f"Could not open analytical database: {e}"
            self._con = None

    @property
    def ready(self) -> bool:
        return self._con is not None

    def query(self, sql: str, params: list | None = None) -> list[dict]:
        """Run a parameterised query on a per-call cursor (DuckDB cursors are safe across threads)."""
        if self._con is None:
            raise RuntimeError(self.error or "database not open")
        with self._lock:
            cur = self._con.cursor()
        try:
            res = cur.execute(sql, params or [])
            cols = [c[0] for c in res.description]
            return [dict(zip(cols, row, strict=True)) for row in res.fetchall()]
        finally:
            cur.close()

    def close(self) -> None:
        if self._con is not None:
            self._con.close()
            self._con = None
