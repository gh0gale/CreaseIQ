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
| M5 — Preferences, personalisation and notifications (I7) | Complete (approved, D-049) |
| M6 — Grounded AI, personalised explanations and summaries (I8) | Complete (approved, D-050) |
| M6-V — Genuine AI verification and functional corrections | Implemented and validated 2026-12-04 with genuine Gemini output; pending review (D-050) |
| M7–M8 (combined) — Fan-facing interface and evaluator showcase | Not started |
| M9 | Not started |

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

## Implemented features (M6)

- Shared AI layer `backend/shared/ai/`: provider with environment configuration, Gemini REST transport, cache, de-duplication, concurrency, timeouts, bounded retries, one regeneration, status and labelled sources; deterministic grounding checks.
- F5 AI explanations (`features/f5_feed/explanation.py`) for visible cards, built at the revision trigger, with deterministic fallback; ranking C = applicability + freshness.
- F6 (`features/f6_summaries/summaries.py`): catch-up (format-aware sizes), match so far, post-match report, optional narration.
- F1: natural-language preference proposals, canonical team names, participation states, match-only watchlist (`/participants`).
- F2 (KI-037): situation lifecycle with stable ids, materiality, cooldown; per-type alert cooldown; short titles. Detailed notifications about halved.
- API: explanations, summary, interpret, participants, AI status. Frontend: AI text with source badges, summary cards, post-match report, natural-language settings, notification titles, AI status.

## Implemented features (M6-V)

- Genuine Gemini verification (`gemini-3.5-flash-lite`, header authentication) through the application APIs; P-027 and KI-040 closed.
- F5: primary card enriched automatically, supporting cards on demand; complementary cards and routine revisions anchored (fewer model calls, labelled "as at"); prompt f5.explain.2.
- F6: event and candidate references allowed; length limits; summary card formatting; prompt f6.summary.4.
- Provider: overlong text cut to whole sentences; failure counts by kind and a log line (no prompt, output or key).
- F1: full names resolved by surname and initials. F2: Balanced refinement (KI-038).

## In progress

None.

## Current handoff

- **State:** Local Git repository (no remote). M1–M6 committed by the user (HEAD eb183e7). M6-V changes (20 modified files, no new files) are uncommitted. Build `data/builds/cricsheet-2026-12-03.s3` (schema 3, unchanged; no rebuild).
- **Last completed task:** M6-V — genuine AI verification and focused corrections. Flows: `docs/code_flow.md` ("M6 grounded AI and summaries", M6-V notes); values: `docs/intelligence_policies.md` ("M6-V changes").
- **Validation:** 85 backend tests pass (mocked transport); ruff clean; frontend `tsc`, lint, build pass; genuine Gemini checks through the APIs (scripted, about 30 calls) and three headless Chrome passes against a production build (10 of 10 checks, no console errors); notification volume over 4 full matches; mocked request-count segments; key scan of logs, bundle and records (0 hits).
- **Relevant decisions:** D-050; pending P-024, P-013, P-023, P-020, optional P-015/P-021/P-022.
- **Open issues:** KI-006, KI-008, KI-010 to KI-013, KI-015 (partial), KI-016, KI-017, KI-020 to KI-036, KI-038 (values provisional), KI-041, KI-042, KI-043 (deployment protections before M9). KI-037, KI-039, KI-040 resolved.
- **Commands:** unchanged; AI settings in `backend/.env.example`; `GET /api/ai/status` reports calls, cache hits, regenerations and failures by kind.
- **Next step:** combined M7–M8 cycle, on explicit instruction only.
- **Status:** M6-V implemented and validated with genuine AI output; pending review. Not committed.
