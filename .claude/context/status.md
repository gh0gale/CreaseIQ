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
| M4-R — Feature-oriented restructuring | Complete (approved, D-048) |
| M5 — Preferences, personalisation and notifications (I7) | Implemented and validated 2026-12-04; pending review (D-048) |
| M6–M9 | Not started |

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

## Implemented features (M5)

- F1 (`backend/features/f1_tracking/tracking.py`): validated preferences (follows, temporary watchlist, interests, depth, alert mode, per-event alerts), presets Aarav/Rajesh/Neha/Neutral as preference inputs, tracking resolved against revealed players only with live status, replay recommendations by actual participants.
- F2 (`backend/features/f2_events/events.py`): incremental bounded event log (19 factual event types plus F3 situations), match significance separate from user relevance, per-persona notify decisions for four alert modes and explicit overrides, delivery-grouped and consolidated notifications that keep skipped-interval events.
- F5 (`backend/features/f5_feed/feed.py`): I7 score S with reasons, grouping and deduplication, overview / primary / 3 supporting / background layout, depth presentation over identical facts, catch-up for absences.
- API: `POST /api/replay/{id}/feed`, `POST /api/replay/{id}/events`, `GET /api/personas/presets`, `POST /api/personas/recommendations`.
- Frontend: persona store (sessionStorage), preferences editor, feed panel with two-persona compare and step away / come back, notification tray; non-starving request hook for the feed and intelligence panels.

## In progress

None.

## Current handoff

- **State:** Local Git repository (no remote). M1–M4 committed by the user (HEAD 6c12916). M4-R (moves staged with `git mv`) and M5 are uncommitted. Build `data/builds/cricsheet-2026-12-03.s3` (schema 3, unchanged; no rebuild in M5).
- **Last completed task:** M5 — preferences, personalisation and notifications (I7). Flows: `docs/code_flow.md` ("M5 personalised flow"); policy values: `docs/intelligence_policies.md` ("M5 concrete values").
- **Validation:** 57 tests pass (46 earlier + 11 M5); ruff clean; frontend `tsc`, lint, build pass; live playback of 2 full matches for 2 personas; scripted headless Chrome check of the feed, compare, 10× playback, step away / catch-up and notifications (no console errors).
- **Relevant decisions:** D-048; pending P-024, P-027 (AI provider), P-013 (hosting), P-023, P-020, optional P-015/P-021/P-022.
- **Open issues:** KI-006, KI-008, KI-010 to KI-013, KI-015 (partial), KI-016, KI-017, KI-020 to KI-039 (KI-030 partly resolved).
- **Commands:** data `python -m f0_data.acquire|build`; consistency `python -m shared.cricket.consistency`; API `python -m uvicorn app.main:app` (unchanged).
- **Next step:** M6 — grounded AI wording and F6 summaries, on explicit instruction only.
- **Status:** M5 implemented and validated; pending review. Not committed.
