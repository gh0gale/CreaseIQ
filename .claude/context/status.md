# Status and Current Handoff

Last updated: 2026-12-03

## Milestones

| Milestone | Status |
|---|---|
| M0 — Repository and Claude initialisation | Complete (approved) |
| P1 — Functional requirements and showcase scope | Approved (D-009 to D-019) |
| P2 — Data feasibility and sources | Approved (D-020 to D-029) |
| P3–P6 — Intelligence design, UI/UX direction, architecture, roadmap | Approved (D-030 to D-040) |
| M1 — Application and data foundation | Implemented 2026-12-03; awaiting ChatGPT/user review |
| M2 — Match state, metrics and replay engine | Not started (requires instruction) |
| M3–M9 | Not started |

## Implemented features (M1)

- Reproducible acquisition of the pinned Cricsheet snapshot (`backend/pipeline/acquire.py`, `backend/dataset.lock.json`).
- Normalised schema and versioned DuckDB/Parquet build (`backend/pipeline/{schema.sql,normalise.py,build.py}`).
- FastAPI: health, readiness, dataset info, outcome-free match catalogue and metadata, player and team search.
- Next.js development UI: readiness, catalogue with IPL/T20I/ODI filters, match metadata, player and team search.

## In progress

None.

## Current handoff

- **State:** Local Git repository (no remote). M1 code and P3–P6 docs uncommitted. Raw archives and builds in git-ignored `data/`.
- **Last completed task:** P3–P6 consolidation and M1 implementation.
- **Relevant decisions:** D-030 to D-040; pending P-024, P-026 (Polars deviation), P-027 (AI provider), P-013 (hosting), P-023, P-020, optional P-015/P-021/P-022.
- **Open issues:** KI-006, KI-008, KI-010, KI-011, KI-012, KI-013, KI-015, KI-016, KI-017 to KI-021. KI-019 blocks final metric implementation in M2.
- **Manual validation:** follow README "Data setup" and "Run locally"; open http://localhost:3000.
- **Next step:** M2 — Match state, metrics and replay engine, on explicit instruction only.
