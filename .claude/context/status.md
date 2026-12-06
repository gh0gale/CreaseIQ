# Status and Current Handoff

Last updated: 2026-12-05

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
| M6-V — Genuine AI verification and functional corrections | Complete (approved; M6 closed, D-051) |
| M7–M8 (combined) — Fan-facing interface and evaluator showcase | Implemented and validated 2026-12-04; pending review (D-051) |
| M7–M8-R — Product experience and UI/UX redesign | Implemented and validated 2026-12-04; pending review (D-052) |
| M7–M8-R2 — Dark sports-media visual revision | Direction approved 2026-12-04 (D-054) |
| Final product polish before M9 | Accepted 2026-12-05 (D-054) |
| Final guided-experience corrections (A–E) | Approved 2026-12-05 (D-056); frontend and product frozen |
| M9.1 — Production readiness and deployment preparation | Approved 2026-12-05 (D-058) |
| M9.2 — Free deployment | Stage 1 configuration (D-059) committed and deployed by the owner (Render Free, Vercel Hobby); CORS corrected. Playback and guided-stop corrections deployed and verified (commit `596254e`, D-060, approved D-061). Closure deployed (commit `68f89b2`) and verified; UptimeRobot monitor created by the owner. **Complete** (D-062). Accepted limitations: KI-043, KI-056, KI-057, phone sizing, non-warmed first load, prepared AI coverage, idle cold start unverified |
| M9.3 — Branding, submission documentation and closure | Authorised (D-063). Implemented and locally verified (D-064): brand symbol, favicon, touch icon, social preview and metadata, submission README, current and proposed future architecture, future roadmap. Approved and deployed (commit `9bb7b7c`); deployed branding and metadata verified. **Technically complete** (D-065). Assignment not submitted: final walkthrough recording and submission are the owner's |
| M9.4 — Mobile experience and attention-aware intelligence | Implemented (D-066, D-067); approved by the owner after physical iPhone testing (D-068); committed `53e9d83` and deployed (Vercel and Render), production verified 2026-12-06. **M9.4 technically complete and closed** |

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

## Implemented features (M7–M8)

- Product identity: provisional name CreaseIQ (`frontend/src/shared/brand.ts`, approval pending P-028), dark theme #0B1018 with #4ADE80 accent, Poppins with tabular figures, Lucide icons; no Dream11 affiliation stated in the footer.
- Routes: `/` landing (problem, solution, three pillars, live preview card, entry points), `/start` personas and custom onboarding, `/experience` workspace.
- Fan companion (`frontend/src/features/`): For You (overview with rates, chase bar, partnership, ball strip, runs per over; primary and three supporting cards; AI blocks with source badges; "Why am I seeing this?" and Evidence; summaries; recent events), Matches, Watchlist (tracked status, follow/unfollow, match-only watchlist, player sheet), Profile (follows, interests, depth, alerts, NL proposal), notification bell and centre (unread, new markers, alert modes including Silent).
- Evaluator layer (`frontend/src/showcase/`): controls (persona, replay, play/pause, five speeds, event/ball/over/innings steps both ways, jump, restart), view modes (Companion, Two fans, vs Scorecard, Behind), simulated absence, eight-step guide plus three more guided entries, Behind the Intelligence (pipeline with live values, ranking components, candidates, evidence explorer, AI status).
- Backend: over-hedge and interpretive-descriptor grounding checks; prompts f5.explain.3 and f6.summary.5; subject in AI evidence; rounded match-so-far required rates. API unchanged.
- Removed: M1–M6 development console (`app/dev-console.tsx`, `app/replay.tsx`), `features/intelligence/intelligence-panel.tsx`, `features/f5_feed/feed-panel.tsx`; `preferences-editor.tsx` became `profile.tsx`.

## Implemented features (M7–M8-R)

- Light identity (off-white, vermilion accent, Inter); one continuous page: fans and their needs, persona cards, custom-fan drawer, simulation, how it works, optional Behind the intelligence. `/start` and `/experience` redirect.
- Simulation: workspace left, realistic phone right (sticky); Two fans and Score app vs CreaseIQ as two phones on one replay; no phone frame below 640 px.
- App: Home / Matches / Following / Profile; progressive disclosure; stable top insight with "New insight", earlier insights, frozen detail snapshots, rewind integrity.
- In-app notification banners from real F2 output; guide alert steps play through the events.
- Concise catch-up with "Full catch-up"; prompts f5.explain.4 and f6.summary.6 (fan is "you", players third person).
- Files: new `showcase/fans.tsx`, `phone.tsx`, `simulation.tsx`; removed `showcase/workspace.tsx`; flows in `docs/code_flow.md`.

## In progress

None.

## Current handoff

- **State:** Local Git repository (no remote). HEAD 4659c47 (user's commit including M7–M8). M7–M8-R changes are uncommitted (25 modified, 1 deleted, 3 new untracked files); the index is untouched. Review screenshots and recording in git-ignored `review/m7-m8-r/`.
- **Last completed task:** M7–M8-R. Design: `docs/ui_ux_design.md` ("As redesigned"); flows: `docs/code_flow.md`; validation: `.claude/logs/validation-log.md`.
- **Validation:** 87 backend tests pass; ruff clean; `tsc`, ESLint and `next build` pass; scripted browser checks at 1440, 1280, 1024, 820 and 390 px.
- **Relevant decisions:** D-052; pending P-024 (checkpoints), P-028 (name).
- **Open issues:** KI-043 (M9 blocker), KI-044 to KI-049.
- **Next step:** visual and product review; M9 only on explicit instruction. Restart the API to use the new prompt versions.
- **M7–M8-R2 (D-053):** dark sports-media visual revision on top of M7–M8-R; screenshots in `review/m7-m8-r2/`.
- **Final polish before M9 (D-054):** quick highlights tour, glanceable insight cards, readable catch-up, compact two-phone score, replay wording; screenshots `review/m7-m8-r2/p-*.png`. 
- **Final guided-experience corrections (D-055):** semantic, readiness-gated tour highlights; genuine two-fan insight difference; evidence-rich Behind checkpoint (position 40); at-a-glance catch-up; replay wording; responsive two-phone height. Screenshots `review/final-pre-m9/`. Next: M9 on instruction only.
- **Status:** M7–M8-R and R2 implemented and validated; pending review. Not committed.
- **M9.1 (D-057):** AI budget ledger and persistent/prepared cache (`shared/ai/store.py`, `backend/ai_prepared.json`), API protection (`app/protection.py`), prompt f5.explain.5, availability states, four focused fixes, Playwright suite (`frontend/e2e/`), dataset packaging (`tools/package_dataset.py`, `dataset.artifact.json`), `backend/Dockerfile`, `render.yaml`, `docs/deployment_runbook.md`. Validation: 102 backend tests, ruff, tsc, ESLint, build, 19 Playwright tests, 512 MB container load test. Not committed; not deployed. Next: review, then M9.2 only on explicit authorisation.
- **M9.2 stage 1 (D-058, D-059):** free deployment configuration (`render.yaml` plan free, no disk, public AI off, no key), verified build-time dataset install (`tools.package_dataset install`, archive SHA-256 pinned), security headers (API and frontend), opt-in proxy-chain logging, cold-start notice with Retry, natural-language setup marked off on the public demo. Measured at 0.1 CPU / 512 MB: container ready about 17 s after start, 125 MiB after first requests, prepared tour narration served with 0 provider calls. Validation: 103 backend tests, ruff, tsc, ESLint, build, Playwright (see validation log). Not committed, not deployed. Next: owner actions in docs/deployment_runbook.md §4 (data release, commit and push, Render, Vercel), then deployed verification.
- **M9.2 corrections (D-060):** playback paced from step send time with due events batched (`/step?count=`), temporary guide speed, guided stops wait for every phone's content (bounded, Retry), absence return race fixed, feed Retry, single-flight intelligence, optional `DUCKDB_THREADS` and `WARM_REPLAY`. Validation: 105 backend tests, ruff, tsc, ESLint, build, 22 Playwright tests. Not committed, not redeployed. Next: owner approval, commit and push, Render redeploy (with Blueprint sync for the two new variables), Vercel redeploy, then deployed check.
- **M9.2 closure (D-061):** deployed verification of D-060 passed (runbook §17). Local: `/` 307 to the app (first `CORS_ORIGINS` entry), HEAD on `/api/health`, runbook monitoring section (UptimeRobot Free on `/api/health`, shared 750-hour warning). Validation: 106 backend tests, ruff. Not committed, not deployed. Next: owner approval, commit, push, Render manual deploy, check `/` and HEAD `/api/health`, create the UptimeRobot monitor, optional idle cold-start check. M9.3 only on instruction.
- **M9.2 complete (D-062):** closure deployed at commit `68f89b2`; deployed checks passed (root 307 to the app for GET and HEAD, `/api/health` 200 for GET and HEAD, `/api/ready` ready with `cricsheet-2026-12-03.s3`, CORS, frontend, AI disabled with 12 prepared records and 0 calls, request bounds). UptimeRobot Free monitor created by the owner (not independently checked). Idle cold start remains unverified (accepted). Next: M9.3 only on explicit instruction.
- **M9.3 (D-063, D-064):** owner approvals and accepted limitations recorded. Frontend: `app/icon.svg` (brand symbol "Ci"), `app/favicon.ico` (16/32/48), `app/apple-icon.png` (180), `public/og.png` (1200x630), static metadata in `app/layout.tsx` (metadataBase, Open Graph, Twitter `summary_large_image`), canonical on `/`, Wordmark uses the symbol. Docs: README rewritten for submission; `docs/system_architecture.md` current-architecture summary and proposed future production architecture (labelled not implemented); `docs/implementation_roadmap.md` future roadmap and proposed evaluation metrics; runbook link-preview section. Validation: tsc, ESLint, build, local metadata and asset checks, review screenshots in `review/m9-3/`. Next: owner review, commit, push, Vercel deploy, deployed metadata check. Backend unchanged; no redeploy needed.
- **M9.3 complete (D-065):** deployed at `9bb7b7c`. Verified: site 200; new symbol in the navigation; favicon.ico (the new 3,370 B file), icon.svg, apple-icon.png and og.png (image/png, 1200x630) all 200; Open Graph and Twitter `summary_large_image` metadata and canonical on https://creaseiq-live.vercel.app only; Quick highlights starts with no console errors or failed requests; `/api/ai/status` generation disabled, 12 prepared, 0 calls, 0 attempts. Accepted limitations unchanged. Submission readiness: ready; not submitted.
- **M9.4 (D-066):** implemented and validated locally; pending the owner's screenshot review and phone test. Not committed or deployed. Review images and a short recording in git-ignored `review/m9-4/` (before = deployed site, after = local production build on a cache-only backend). Physical-device checks outstanding (KI-058).
- **M9.4 owner-review cycle (D-067):** match-first phone layout, "Whose app?" fan sheet, type-aware glance wording (`features/f5_feed/glance.ts`), evidence values sent at every depth (backend, tested), alert titles that keep meaning, two-fan columns with "Why for", walkthrough ring on the phone comparison (KI-059 resolved), catch-up repetition removed, larger phone targets (KI-060 partly resolved). Attention audit findings for owner review (KI-061). Screenshots and an emulated recording in git-ignored `review/m9-4/owner-refinement/`. 0 Gemini calls. Not committed or deployed.
- **M9.4 approved (D-068):** owner tested the production review build on their iPhone (owner-reported) and approved D-066 and D-067. KI-058 and KI-059 resolved; KI-060 and KI-061 accepted limitations. Released at commit `53e9d83`: Vercel frontend and Render backend both serve it; production smoke passed, AI cache-only (prepared 12, calls 0). M9.4 closed (D-069).
