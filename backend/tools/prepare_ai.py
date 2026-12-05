"""Builds the read-only prepared AI artifact (`backend/ai_prepared.json`) from a runtime AI state file (M9.1).

Procedure (docs/deployment_runbook.md): run a backend with a fresh AI_STATE_PATH and the real provider, play the
guided tours once in a browser so every narration the tours ask for is generated and validated, then export:

    python -m tools.prepare_ai export --state <state.sqlite3> [--out ai_prepared.json] [--max 300]

Only genuine records ("ai" source) whose identity matches the current prompt versions, provider, model and dataset
build are exported. The provider re-validates every record against the live facts before serving it, so an exported
record that no longer matches its request is never shown.
"""
from __future__ import annotations

import argparse
import json
import sqlite3
import sys
from pathlib import Path

from features.f1_tracking.tracking import NL_PROMPT_VERSION
from features.f5_feed.explanation import PROMPT_VERSION as EXPLAIN
from features.f6_summaries.summaries import PROMPT_VERSION as SUMMARY
from shared.ai.provider import DEFAULT_PREPARED, AIConfig
from shared.db import Database, default_db_path

CURRENT = {EXPLAIN, SUMMARY, NL_PROMPT_VERSION}


def export(state: Path, out: Path, limit: int) -> dict:
    cfg = AIConfig.from_env()
    db = Database(default_db_path())
    db.open()
    dataset = db.info.get("build_version") or ""
    db.close()
    con = sqlite3.connect(f"file:{state}?mode=ro", uri=True)
    rows = con.execute("SELECT key, record FROM cache ORDER BY created").fetchall()
    con.close()
    kept, skipped = [], 0
    for key, raw in rows:
        rec = json.loads(raw)
        if (rec.get("source") != "ai" or rec.get("prompt_version") not in CURRENT or rec.get("provider") != cfg.provider
                or rec.get("model") != cfg.model or rec.get("dataset") != dataset or rec.get("task") == "preferences"):
            skipped += 1                      # natural-language preferences are fan-specific: never prepared
            continue
        kept.append({"key": key, **rec})
    kept = kept[-limit:]
    body = {"about": "Prepared grounded AI narration for the CreaseIQ guided tours (genuine provider output, "
                     "validated at generation and again before each use). Built by tools/prepare_ai.py.",
            "dataset": dataset, "provider": cfg.provider, "model": cfg.model,
            "prompt_versions": sorted(CURRENT - {NL_PROMPT_VERSION}), "records": kept}
    out.write_text(json.dumps(body, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    by_task: dict[str, int] = {}
    for r in kept:
        by_task[r["task"]] = by_task.get(r["task"], 0) + 1
    return {"exported": len(kept), "skipped": skipped, "by_task": by_task, "bytes": out.stat().st_size}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m tools.prepare_ai")
    sub = ap.add_subparsers(dest="cmd", required=True)
    ex = sub.add_parser("export")
    ex.add_argument("--state", type=Path, required=True)
    ex.add_argument("--out", type=Path, default=DEFAULT_PREPARED)
    ex.add_argument("--max", type=int, default=300)
    a = ap.parse_args(argv)
    print(json.dumps(export(a.state, a.out, a.max), indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
