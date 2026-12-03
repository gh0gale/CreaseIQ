# Status and Current Handoff

Last updated: 2026-12-03

## Milestones

| Milestone | Status |
|---|---|
| M0 — Repository and Claude initialisation | Complete (approved) |
| P1 — Functional requirements and showcase scope | Approved (D-009 to D-019) |
| P2 — Data feasibility and sources | Approved (D-020 to D-029) |
| P3–P6 — Intelligence design, UI/UX direction, architecture, roadmap | Approved (D-030 to D-040) |
| M1 — Application and data foundation | Complete (approved, D-041) |
| M2 — Match state, metrics and replay engine | Complete (approved, D-043) |
| M3 — Historical analytical engine (I3 + I4) | Implemented and validated 2026-12-03; awaiting ChatGPT/user review |
| M4–M9 | Not started |

## Implemented features (M1)

- Reproducible acquisition of the pinned Cricsheet snapshot (`backend/pipeline/acquire.py`, `backend/dataset.lock.json`).
- Normalised schema and versioned DuckDB/Parquet build (`backend/pipeline/{schema.sql,normalise.py,build.py}`).
- FastAPI: health, readiness, dataset info, outcome-free match catalogue and metadata, player and team search.
- Next.js development UI: readiness, catalogue with IPL/T20I/ODI filters, match metadata, player and team search.

## Implemented features (M2)

- Verified scoring conventions with sources (`docs/metric_catalogue.md`, D-042).
- Deterministic engine (`backend/engine/`): format config, conventions, event timeline with staged participants, state reducer, stateless replay service, dataset-wide consistency check.
- Derived analytical tables (`backend/pipeline/derive.sql`, schema version 2): delivery_context, over_summaries, batting_innings, bowling_innings, phase_aggregates, player_appearances.
- Replay API: `/api/replay/{id}`, `/state`, `/step`, `/seek`. Replay UI in the dev console (play/pause, speed, step, seek, restart, cards, result at end).
- Narrow M1 correction: 3 T20Is reclassified `source_inconsistency` (replay-eligible T20I 3,256 → 3,253).

## Implemented features (M3)

- M2 follow-ups: team dot (`delivery_context.team_dot`), explicit dismissal allowlists (an unknown kind fails the build), schema version 3 build `cricsheet-2026-12-03.s3`; consistency re-run 0 eligible discrepancies.
- `backend/history/`: central scope and cutoff (`end_date` < replay start, same day excluded, replay match excluded, format separation, per-family data-quality exclusions), 12-metric registry, per-competition and combined aggregation, reliability tiers, Wilson intervals, distributions, evidence records, paginated sources, adaptive candidate ladders, deterministic selection, LRU evidence cache.
- API: `/api/history/metrics`, `POST /api/history/query`, `/api/history/evidence/{id}/sources`, `/api/replay/{id}/context`, `/api/replay/{id}/analysis`.
- Dev evidence explorer inside the replay panel (`frontend/src/app/evidence-explorer.tsx`).

## In progress

None.

## Current handoff

- **State:** Local Git repository (no remote). M1 committed by the user; M2 and M3 changes uncommitted. Build `data/builds/cricsheet-2026-12-03.s3` (schema 3); the s1 and s2 builds are obsolete and can be deleted by the user.
- **Last completed task:** M3 — Historical analytical engine.
- **Relevant decisions:** D-043, D-044; pending P-024, P-027 (AI provider), P-013 (hosting), P-023, P-020, optional P-015/P-021/P-022.
- **Open issues:** KI-006, KI-008, KI-010 to KI-013, KI-015 (partial), KI-016, KI-017, KI-020 to KI-030.
- **Manual validation:** README "Run locally": start a replay, open "Historical evidence explorer (development)", Analyse position.
- **Next step:** M4 — insight generation (I5/I6) on the M3 evidence layer, on explicit instruction only.
