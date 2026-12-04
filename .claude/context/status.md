# Status and Current Handoff

Last updated: 2026-12-04

## Milestones

| Milestone | Status |
|---|---|
| M0 — Repository and Claude initialisation | Complete (approved) |
| P1 — Functional requirements and showcase scope | Approved (D-009 to D-019) |
| P2 — Data feasibility and sources | Approved (D-020 to D-029) |
| P3–P6 — Intelligence design, UI/UX direction, architecture, roadmap | Approved (D-030 to D-040) |
| M1 — Application and data foundation | Complete (approved, D-041) |
| M2 — Match state, metrics and replay engine | Complete (approved, D-043) |
| M3 — Historical analytical engine (I3 + I4) | Complete (approved, D-045) |
| M4 — Contextual match and player intelligence (I5 + I6) | Complete (approved, D-047) |
| M4-R — Feature-oriented restructuring | Done 2026-12-04, behaviour-preserving; awaiting review (D-047) |
| M5–M9 | Not started |

## Implemented features (M1)

- Reproducible acquisition of the pinned Cricsheet snapshot (`backend/f0_data/acquire.py`, `backend/dataset.lock.json`).
- Normalised schema and versioned DuckDB/Parquet build (`backend/f0_data/{schema.sql,normalise.py,build.py}`).
- FastAPI: health, readiness, dataset info, outcome-free match catalogue and metadata, player and team search.
- Next.js development UI: readiness, catalogue with IPL/T20I/ODI filters, match metadata, player and team search.

## Implemented features (M2)

- Verified scoring conventions with sources (`docs/metric_catalogue.md`, D-042).
- Deterministic engine (`backend/shared/cricket/`): format config, conventions, event timeline with staged participants, state reducer, stateless replay service, dataset-wide consistency check.
- Derived analytical tables (`backend/f0_data/derive.sql`, schema version 2): delivery_context, over_summaries, batting_innings, bowling_innings, phase_aggregates, player_appearances.
- Replay API: `/api/replay/{id}`, `/state`, `/step`, `/seek`. Replay UI in the dev console (play/pause, speed, step, seek, restart, cards, result at end).
- Narrow M1 correction: 3 T20Is reclassified `source_inconsistency` (replay-eligible T20I 3,256 → 3,253).

## Implemented features (M3)

- M2 follow-ups: team dot (`delivery_context.team_dot`), explicit dismissal allowlists (an unknown kind fails the build), schema version 3 build `cricsheet-2026-12-03.s3`; consistency re-run 0 eligible discrepancies.
- `backend/shared/history/`: central scope and cutoff (`end_date` < replay start, same day excluded, replay match excluded, format separation, per-family data-quality exclusions), 12-metric registry, per-competition and combined aggregation, reliability tiers, Wilson intervals, distributions, evidence records, paginated sources, adaptive candidate ladders, deterministic selection, LRU evidence cache.
- API: `/api/history/metrics`, `POST /api/history/query`, `/api/history/evidence/{id}/sources`, `/api/replay/{id}/context`, `/api/replay/{id}/analysis`.
- Dev evidence explorer inside the replay panel (`frontend/src/shared/evidence-explorer.tsx`).

## Implemented features (M4)

- M3 corrections (D-045): exact-ball chase ladder plus rate/phase band with matched ranges; denominator-eligible distinct matches; final-over bowler roles; outcome denominators; checkpoint survivorship counts; evidence recovery query; POLICY_VERSION m4.1.
- New metrics: `player.batting_usage`, `player.bowling_usage`, `batting.first_balls`, `phase.benchmark`; extended `batting.phase` (innings), `bowling.over` (dots, boundaries), `team.innings_total` (score).
- `backend/features/`: trigger trace and lifecycle, candidate framework, match intelligence (preview, target, checkpoint, first-innings outlook, chase, final over, phase, progression, resources, innings/match completion), player intelligence (roles, batting entry/phase/current with contribution, bowling opening over/spell/phase/pressure, automatic matchups).
- API: `/api/replay/{id}/intelligence` (+ `/match`, `/players`, `/matchups`), `GET /api/history/evidence/{id}`.
- Frontend: automatically updating intelligence panel (`frontend/src/features/intelligence/intelligence-panel.tsx`); explorer shows denominators, matched ranges and recovers evicted evidence.

## In progress

None.

## Current handoff

- **State:** Local Git repository (no remote). M1–M4 committed by the user (HEAD 6c12916); M4-R changes uncommitted (moves staged with `git mv`). Build `data/builds/cricsheet-2026-12-03.s3` (schema 3, unchanged); the s1 and s2 builds are obsolete and can be deleted by the user.
- **Last completed task:** M4-R — feature-oriented restructuring. Layout and flows: `docs/code_flow.md`; conventions: `.claude/rules/code-organization.md`.
- **Behaviour:** 46 tests pass; intelligence, replay state and analysis outputs for 643 sampled positions over 6 matches are byte-identical before and after, except one explanation string that names the policy file (`intel/policy.py` became `features/policy.py`).
- **Relevant decisions:** D-046, D-047; pending P-024, P-027 (AI provider), P-013 (hosting), P-023, P-020, optional P-015/P-021/P-022.
- **Open issues:** KI-006, KI-008, KI-010 to KI-013, KI-015 (partial), KI-016, KI-017, KI-020 to KI-035.
- **Commands:** data `python -m f0_data.acquire|build`; consistency `python -m shared.cricket.consistency`; API `python -m uvicorn app.main:app` (unchanged).
- **Next step:** M5 — preferences, personalisation and notifications (I7), on explicit instruction only. New F1/F2/F5 code goes in `backend/features/f1_tracking|f2_events|f5_feed/` and consumes `IntelligenceService` candidates.
- **Status:** Restructuring done and verified; pending review. Not committed.
