# Implementation Log

Append one entry per meaningful task. Newest last.

---

## 2026-12-03 — M0: Repository and Claude initialisation

- **Objective:** Establish repository, persistent Claude context and workflow configuration. No application code.
- **Implemented:**
  - `git init` (no commits, no remote).
  - `.gitignore` (secrets, local Claude settings, OS/editor files; stack-specific entries deferred).
  - Root `CLAUDE.md`.
  - `.claude/rules/`: collaboration, development, testing-and-qa, product-scope, data-integrity, documentation.
  - `.claude/skills/`: feature-implementation, milestone-validation, project-handoff.
  - `.claude/agents/`: data-intelligence, frontend-ux, qa-review.
  - `.claude/context/`: project-context, decisions, status, known-issues.
  - `.claude/logs/`: implementation-log, validation-log.
- **Files:** as above. `docs/*.md` read in full, unchanged and already in the correct location.
- **Decisions:**
  - Consolidated the proposed structure: approved-decisions + decision-log → `decisions.md`; implementation-status + current-handoff → `status.md`.
  - `implementation-plan.md` and `architecture.md` not created yet; nothing approved to record (would be empty placeholders).
  - Implementation and documentation agents not created: the main session implements and the `project-handoff` skill covers documentation.
  - `/init` not executed: the repository had no code for it to analyse, so the equivalent configuration was written manually.
- **Validation:** Lightweight structure and consistency check (see `validation-log.md`).
- **Remaining issues:** KI-001 to KI-010.
- **Status:** Complete (pending user review).

---

## 2026-12-03 — M0 finalisation

- **Objective:** Close M0 after ChatGPT/user approval.
- **Changes:** `CLAUDE.md` and `.claude/rules/testing-and-qa.md` now say no per-task coverage targets apply, and that precedence over global config cannot be strictly verified. Approval recorded as D-008; `status.md` and KI-009 updated.
- **Checks:** `git check-ignore` on all docs, rules, skills, agents, context and log Markdown files: none ignored, so `.gitignore` is unchanged. Git author identity already configured.
- **Status:** Complete. Initial local commit created; no remote.

---

## 2026-12-03 — P1: Functional requirements and showcase scope integration

- **Objective:** Integrate approved P1 documents into project context. Documentation only.
- **Read:** `docs/functional_requirements.md`, `docs/showcase_requirements.md`, `docs/data_requirements.md` in full, alongside the three existing docs. All six docs preserved unchanged.
- **Changes:** `CLAUDE.md` (deliverable, new source docs, state); `context/project-context.md` (showcase, F1–F6, phases); `context/decisions.md` (D-009 to D-019; pending list regrouped by P2–P6; P-007, P-009, P-010, P-011 closed; P-014 to P-020 opened); `context/status.md`; `context/known-issues.md` (KI-001/005/006/010 partial, KI-002/004 resolved, KI-011 added); `rules/product-scope.md` (showcase scope, F1–F6, secondary handling); `rules/data-integrity.md` (replay leakage cutoff, cached AI labelling).
- **Checks:** Lightweight link/path and ID cross-reference check (see `validation-log.md`).
- **Status:** Complete. Not committed.

---

## 2026-12-03 — P2: Historical data feasibility audit (exploratory)

- **Objective:** Empirically audit Cricsheet IPL, men's T20I and men's ODI data for F1–F6 and replay feasibility; record the approved scope amendment and data strategy.
- **Implemented:** Downloaded the 3 archives and 4 register files (checksums in report). Exploratory scripts in `research/p2/scripts/`: `load.py`, `coverage.py`, `common.py`, `analytics.py`, `bumrah_death_defence.py`, `candidates.py`, `enrichment.py`. Outputs in `research/p2/outputs/`. Report: `docs/data_feasibility_report.md`.
- **Context:** D-020 to D-023 recorded (limited-overs scope, Cricsheet, pooling rule, replay realism); P-003 closed; P-004/P-014/P-015 updated; P-021 to P-023 added; KI-001/007/011 updated; KI-012 to KI-015 added; `CLAUDE.md`, `project-context.md`, `status.md`, `product-scope.md`, `data-integrity.md` updated. `.gitignore`: added `research/**/data/`.
- **Decisions (exploratory only):** metric definitions in report §8; standard-match filter; candidate heuristic is research-only.
- **Validation:** Sanity checks in `analytics.py` (innings length, target consistency, quota, wicket attribution); candidate prior samples use a strict date cutoff. See `validation-log.md`.
- **Status:** Delivered, pending ChatGPT/user review. Not committed.

---

## 2026-12-03 — P2 finalisation

- **Objective:** Record P2 approval and make the five requested report clarifications.
- **Changes:** `docs/data_feasibility_report.md` (status, section 2.1 coverage, section 3.1 conditional fields, section 3.2 format-specific length check and exception analysis, section 4.1 Bumrah definition, section 9, new section 12); `decisions.md` (D-024 to D-029, P-024/P-025, closures); `known-issues.md` (KI-001/007/014 resolved, KI-012/015 updated, KI-016 added); `status.md`; `project-context.md`; `CLAUDE.md`; `rules/data-integrity.md`.
- **Checks:** Standard ODI innings over 300 legal balls: 0 of 4,198. 19 of 20 target mismatches are no-result revised-target matches. 24 of 26 T20 quota excesses are in miscounted-over matches. ICC numbering: ODI 1,847–5,068 (2,627 files); T20I 1–4,931 (3,660 files). No material calculation error.
- **Status:** P2 complete. Not committed.

---

## 2026-12-03 — P3–P6 consolidation and M1 Application and data foundation

- **Docs created:** `docs/intelligence_system_design.md`, `docs/metric_catalogue.md`, `docs/intelligence_policies.md` (P3); `docs/ui_ux_design.md` (P4); `docs/system_architecture.md` (P5); `docs/implementation_roadmap.md` (P6); `README.md`. Decisions D-030 to D-040.
- **M1.1:** `backend/` (uv project; FastAPI app factory, CORS from `CORS_ORIGINS`, health/ready), `frontend/` (create-next-app: Next 16.5, React 19.3, Tailwind 4.3), `.env.example` files, `.gitignore` for `data/`, venv, node_modules, build outputs.
- **M1.2:** `pipeline/acquire.py` + committed `backend/dataset.lock.json` pinning the audited P2 snapshot `cricsheet-2026-12-03` (URLs, SHA-256, sizes, retrieval date, ODC-By licence). Default mode verifies/downloads and refuses checksum mismatches; `--from-dir` imports local copies; `--refresh` intentionally pins a new snapshot (conditional GET, atomic `.part` downloads, explicit failure messages).
- **M1.3:** `pipeline/schema.sql` + `pipeline/normalise.py`: competitions, teams (+ rename-only aliases), players (Register, referenced players only — officials excluded), player_names, venues (+ names), matches (pre-match metadata, quality and replay-eligibility flags, provenance), restricted match_outcomes, match_players, innings, powerplays, deliveries (over index, ball-in-over, delivery seq and legal count kept separately; non_boundary), dismissals (credited / batter-dismissal flags), replacements.
- **M1.4:** `pipeline/build.py`: NDJSON staging → typed Parquet (DuckDB COPY, zstd) → DuckDB with primary keys (duplicate ingestion fails the build); quality checks; `dataset_info` table + `build_info.json`; version `<snapshot>.s<schema>`; temp-dir build and rename; idempotent.
- **M1.5:** `app/catalogue.py`, `app/schemas.py`, `app/main.py`: `/api/health`, `/api/ready`, `/api/dataset`, `/api/matches`, `/api/matches/{id}`, `/api/players`, `/api/teams`; typed Pydantic responses, pagination (≤100), validated inputs, literal LIKE escaping, no outcome fields.
- **M1.6:** `frontend/src/app/dev-console.tsx`, `src/lib/api.ts`: readiness/dataset panel, catalogue with competition filters, replay-only toggle, search and pagination, match metadata (result hidden), player and team search.
- **Deviations:** Polars removed (hangs on import here; P-026); shadcn/ui, Lucide, Zustand, Recharts, Playwright deferred to the milestone needing them; tools run via `python -m` (KI-020).
- **Status:** Complete pending review. Not committed.

---

## 2026-12-03 — M2 Match state, metrics and replay engine

- **Approval recorded:** M1 approved, P-026 closed (D-041).
- **M2.1 conventions:** MCC Laws 2017 Code 4th ed. (2026) PDF and ICC Men's T20I/ODI playing conditions (Oct 2026) PDFs extracted locally; Cricsheet JSON format page read. Conventions and sources recorded in `docs/metric_catalogue.md` (D-042). Bowler dot changed to "no runs debited to the bowler". IPL playing-condition text not retrieved.
- **Engine (`backend/engine/`):** `config.py` (T20/ODI configs, integer overs conversion), `conventions.py` (single definitions; `normalise.py` now imports the dismissal sets from it), `state.py` (event timeline with stage + delivery events; reducer for innings, batting/bowling cards, partnerships, FoW, overs, phases, recent balls, replacements, retirements, penalty runs, innings end reason, result at final event), `replay.py` (cached loader, navigation by event/delivery/over/innings, seek by over, render), `consistency.py` (dataset-wide check).
- **Derived data:** `pipeline/derive.sql`, executed in `build.py`; `SCHEMA_VERSION` 1 → 2.
- **Eligibility correction:** `normalise.source_inconsistent` adds `source_inconsistency` when a recorded target or margin disagrees with the deliveries (3 T20Is).
- **API:** `app/main.py` replay routes (`/api/replay/{id}`, `/state`, `/step`, `/seek`); `app/schemas.py` typed replay models; 409 not replayable, 404 unknown, 422 invalid position/over/unit.
- **Frontend:** `src/app/replay.tsx` (single in-flight request with abort; timer scheduled only after each response; play/pause, speed, step both ways, seek, restart; scoreboards, cards, partnership, recent balls, FoW, phases, substitutions, inferred squads, limitations, result at end); `dev-console.tsx` "Start replay"; replay types in `src/lib/api.ts`.
- **Tests:** `tests/test_engine.py` (7), `tests/test_replay_api.py` (5), `test_normalise.py` +1, `test_api.py` T20I eligible count 3,253.
- **Docs:** metric catalogue, system architecture (engine, replay, derived data), README (replay run, API, consistency command), decisions, known issues (KI-015/018/019 updated; KI-022 to KI-026 added), status, CLAUDE.md.
- **Status:** Implemented and milestone-validated; pending review. Not committed.

---

## 2026-12-03 — M3 Historical analytical engine (I3 + I4)

- **Approval recorded:** M2 approved (D-043).
- **M2 follow-ups:** `engine/conventions.py` explicit allowlists (`BOWLER_CREDITED`, `BATTER_DISMISSAL_NOT_CREDITED`, `NOT_BATTER_DISMISSAL`, `classify_dismissal` raising on unknown kinds) used by `pipeline/normalise.py`; `is_team_dot`; `derive.sql` adds `team_dot`; `SCHEMA_VERSION` 2 → 3; rebuild and one consistency run.
- **History layer (`backend/history/`):** `policy.py`, `scope.py`, `metrics.py` (12 metrics), `evaluate.py`, `matching.py`, `service.py`. Details in `docs/system_architecture.md` and `docs/intelligence_policies.md`; decisions D-044.
- **API:** `app/main.py` routes `/api/history/metrics`, `POST /api/history/query`, `/api/history/evidence/{id}/sources`, `/api/replay/{id}/context`, `/api/replay/{id}/analysis`; CORS now GET and POST with `Content-Type` only. `app/schemas.py` evidence and analysis models; `HistoryQuery` forbids extra fields (a client cannot send a cutoff).
- **Frontend:** `src/app/evidence-explorer.tsx` (inside the replay panel), evidence types in `src/lib/api.ts`.
- **Tests:** `tests/test_history.py` (10 tests), `tests/test_engine.py` dot and allowlist test.
- **Docs:** metric catalogue (team dot, allowlists, registry), intelligence policies (M3 concrete section), system architecture (history layer, measurements), README (API, explorer), decisions, known issues (KI-015, KI-022 updated; KI-027 to KI-030), status, CLAUDE.md.
- **Status:** Implemented and validated; pending review. Not committed.

---

## 2026-12-03 — M4 Contextual match and situational player intelligence (I5 + I6)

- **Approval recorded:** M3 approved (D-045).
- **M3 corrections (`backend/history/`):** `metrics.py` (choice params, `ranges`; `chase.state` v2 with rate band and phase; `final_over.defence` v2 with bowler roles; `team.checkpoint` v2 survivorship counts; `team.remaining_runs` all-out; `team.innings_total` score; `batting.phase` innings; `bowling.over` dots and boundaries; new `player.batting_usage`, `player.bowling_usage`, `batting.first_balls`, `phase.benchmark`); `evaluate.py` (denominator-eligible distinct matches, matched ranges, outcome and denominator on Wilson intervals, per-reason exclusions, `recovery` query, null-distribution guard); `matching.py` (`context_from_state`, public `ladder`, `chase_ladder`); `policy.py` (m4.1, chase bands, role_usage thresholds); `service.py` (`compare`, `cached`).
- **Intelligence layer (`backend/intel/`):** `policy.py`, `trace.py`, `evidence.py`, `build.py`, `players.py`, `service.py`. Details in `docs/system_architecture.md` and `docs/intelligence_policies.md`.
- **API:** `/api/replay/{id}/intelligence` (+ `/match`, `/players`, `/matchups`), `GET /api/history/evidence/{id}`; typed schemas in `app/schemas.py`.
- **Frontend:** `src/app/intelligence-panel.tsx` (debounced, abortable, stale-response check); `evidence-explorer.tsx` exports `Sources`/`TierBadge`, recovers evicted evidence, shows denominators and matched ranges; `api.ts` intelligence types and `apiPost`.
- **Tests:** `tests/test_intel.py` (11 tests); `test_history.py` sources call now validates params.
- **Docs:** metric catalogue (M4 changes), intelligence policies (M4 concrete section), system architecture (intel layer and measurements), README (panel, API), decisions D-045/D-046, known issues KI-028 to KI-034.
- **Status:** Implemented and validated; pending review. Not committed.

---

## 2026-12-04 — M4-R Feature-oriented repository restructuring

- **Approval recorded:** M4 approved (D-047).
- **Backend moves (`git mv`, history kept):** `pipeline/` → `f0_data/`; `engine/` → `shared/cricket/`; `history/` → `shared/history/`; `app/db.py`, `app/catalogue.py` → `shared/`; `intel/service.py` → `features/flow.py`; `intel/trace.py` → `features/triggers.py`; `intel/policy.py` → `features/policy.py`.
- **Backend merges and splits:** `features/candidates.py` = the candidate framework from `intel/build.py` + `intel/evidence.py` + the phase-benchmark helpers from `intel/players.py`; `features/f3_match/match.py` = match builders from `intel/build.py`; `intel/players.py` → `features/f4_player/{roles,batting,bowling,matchup}.py`. Cross-module helpers lost their underscore (`fact`, `fmt_value`, `phase_label`, `player_subject`, `team_subject`, `spread_text`, `exposure_by_phase`, `phase_benchmarks`). No SQL, matching, convention, replay or policy logic changed.
- **Frontend moves:** `src/app/evidence-explorer.tsx` → `src/shared/`; `src/app/intelligence-panel.tsx` → `src/features/intelligence/`; imports via `@/`.
- **Docs and rules:** new `docs/code_flow.md`, new `.claude/rules/code-organization.md`; paths updated in README, CLAUDE.md, system architecture, metric catalogue, intelligence policies, status, known issues (KI-035 added); D-047.
- **Status:** Done and verified; pending review. Not committed.

---

## 2026-12-04 — M5 Preferences, personalisation and notifications (I7)

- **Approval recorded:** M4-R approved (D-048).
- **Backend (new):** `features/f1_tracking/tracking.py` (Preferences, PRESETS, UserContext, `resolve`, `player_status`, `recommend`, `player_names`); `features/f2_events/events.py` (EventLog, event detection, `situations`, `decide`, `notifications`); `features/f5_feed/feed.py` (`snapshot`, `score`, grouping, layout, `build_feed`, `catch_up`).
- **Backend (changed):** `features/flow.py` adds `personalise` and `persona_events` (M4 `IntelligenceService` unchanged); `app/main.py` adds 4 thin routes and `app.state.events`; `app/schemas.py` adds the M5 request and response contracts.
- **Frontend:** `zustand` added (approved in the architecture); `shared/use-latest.ts`; `features/f1_tracking/{personas.ts,preferences-editor.tsx}`; `features/f2_events/notifications.tsx`; `features/f5_feed/feed-panel.tsx`; `app/replay.tsx` hosts the feed; `features/intelligence/intelligence-panel.tsx` uses `useLatest` instead of debounce plus abort; `lib/api.ts` M5 types.
- **Fixes found by the browser check:** coming back did not request a catch-up (history state added to the request key); the takeaway was shown twice when the explanation was also shown.
- **Tests:** `tests/test_personalisation.py` (11 tests).
- **Docs:** `docs/code_flow.md` (M5 flow, tree, API, frontend), `docs/intelligence_policies.md` (M5 values), `docs/system_architecture.md` (M5 section), README (feed and routes), D-048, KI-030 update, KI-036 to KI-039.
- **Status:** Implemented and validated; pending review. Not committed.

---

## 2026-12-04 — M6 Grounded AI, personalised explanations and summaries (I8)

- **Approval recorded:** M5 approved with KI-036 to KI-039 decisions, ranking clarification, notification and catch-up revisions, AI strategy, combined M7–M8 (D-049).
- **Backend (new):** `shared/ai/provider.py` (AIConfig, AIProvider, Gemini transport, GenerationRequest/Result), `shared/ai/grounding.py`; `features/f5_feed/explanation.py`; `features/f6_summaries/summaries.py` (catch-up moved here from F5).
- **Backend (changed):** `features/f2_events/events.py` (situation lifecycle in the event pass, `decide_all` with cooldown, revised alert modes, short titles; old `situations()` removed); `features/f5_feed/feed.py` (C = applicability + freshness, `group_key`, team labels, participation, `catch_up` removed, FEED_POLICY_VERSION m6.1); `features/f1_tracking/tracking.py` (participation, `team_names`, `participants`, `interpret`); `features/candidates.py` (`ai_evidence`); `features/flow.py` (`explain_cards`, `summarise`, first-visit overview); `features/f3_match/match.py` (file name removed from fan text); `app/main.py` (5 routes, `app.state.ai`), `app/schemas.py` (M6 contracts); `backend/.env.example` (AI settings).
- **Frontend:** `features/f6_summaries/summaries.tsx`, `shared/source-badge.tsx` (new); feed panel (AI explanations, summary cards, post-match, AI status, participation and team labels), preferences editor (natural language, match-only watchlist), notification titles, first-visit summary kept in the persona store, `lib/api.ts` M6 types.
- **Fixes during validation:** unconfigured explanations skipped the trigger-position package (1.8 s to under 10 ms); `.env` reader ignores trailing comments; participation wording no longer claims squad membership.
- **Tests:** `tests/test_ai.py` (24 tests, mocked transport); `test_personalisation.py` updated for `decide_all`, the consolidated count and the first-visit summary.
- **Docs:** code flow, intelligence policies (M6), intelligence system design (I8), system architecture (M6), roadmap (M7–M8), README (AI setup, routes), CLAUDE.md, decisions D-049, known issues KI-035 to KI-042, status.
- **Status:** Implemented and validated with a mocked provider; pending review. Not committed.

## 2026-12-04 — M6-V Genuine AI verification and functional corrections

- **Approval:** M6 approved (D-050); Gemini kept as the initial provider, model `gemini-3.5-flash-lite` unchanged (verified live with header authentication).
- **Provider (`shared/ai/provider.py`):** overlong string fields cut back to whole sentences before validation (`_fit`, recorded as `meta.trimmed`); rejection reasons kept in `meta.rejected` when a regeneration succeeds; failures counted by kind with a warning log line (task and reason only); `regenerations` and `failure_kinds` in `/api/ai/status`.
- **F5 (`features/f5_feed/explanation.py`):** complementary cards taken at the same trigger as the explained card (stable cache key, no later facts); `anchor()` reuses one explanation across routine per-over revisions until a wicket, phase change, innings change or 12 (T20) / 30 (ODI) legal balls; prompt f5.explain.2 (fewer figures, plain scope wording, no positions or ids, fan-addressed focus, batting and bowling team names in the package).
- **F6 (`features/f6_summaries/summaries.py`):** event and candidate ids accepted as references; dismissals described as the event text states them; explicit length limits; interval run rate rounded; prompt f6.summary.4.
- **F1 (`features/f1_tracking/tracking.py`):** a full name with no catalogue hit is retried by surname and kept only where the initials match (one hit proposed, several offered as options).
- **F2 (`features/f2_events/events.py`):** Balanced mode: situations and multi-wicket overs need direct relevance unless critical; tracked bowler returns stay in Detailed (`BALANCED_DIRECT_ONLY`, `BALANCED_TRACKED_SKIP`).
- **Frontend:** only the primary card requests AI automatically; supporting cards show "Explain with AI" (remembered per card group); AI badge shows "explains the situation at <score> (<overs> ov)" instead of a position; summary-card figures formatted (legal balls, out / not out); `AIStatus` type extended.
- **Tests:** chase test updated to the anchored revision; new tests for anchored reuse, sentence trimming, post-match event references, full-name resolution, Balanced policy and failure counts.
- **Status:** Done and validated; pending review. Not committed.

## 2026-12-04 — M7–M8 product interface and evaluator showcase (combined cycle)

- **Records:** M6-V approval and M6 closure recorded (D-051; P-027 and KI-040 closed). P-028 (product name) opened; P-024 checkpoints implemented, approval pending.
- **Identity:** provisional name CreaseIQ in `frontend/src/shared/brand.ts`; tokens and component classes in `frontend/src/app/globals.css`; Poppins 400–700 with tabular figures; Lucide icons (dependency added in this cycle). shadcn/ui and Recharts not adopted.
- **Routes:** `/` (`showcase/landing.tsx`), `/start` (`features/f1_tracking/onboarding.tsx`), `/experience` (`showcase/workspace.tsx`).
- **Fan companion (`frontend/src/features/`):** F1 `onboarding.tsx`, `profile.tsx` (from `preferences-editor.tsx`), `watchlist.tsx`, `personas.ts` (unread counts, presets, reset, mark read); F2 `notifications.tsx` (bell, centre, alert modes, Silent); F3 `match-overview.tsx` (overview, chase bar, runs per over, ball strip, conventional scoreboard); F4 `player-detail.tsx`; F5 `for-you.tsx` (feed, explanations, Why/Evidence, anchored "As at" labels); F6 `summaries.tsx` (position stated, refresh, dismiss, on-demand narration).
- **Evaluator layer (`frontend/src/showcase/`):** `store.ts` (workspace state), `replay-driver.ts` (single replay owner), `workspace.tsx`, `companion.tsx`, `catalogue.tsx`, `guide.tsx` (8 checkpoints from real positions in IPL 1473458 plus 3 more entries), `behind.tsx`, `landing.tsx`.
- **Shared:** `cricket.ts` (overs from legal balls, extras shown as "14.3+", stage events labelled), `ui.tsx` (Sheet renders children only while open), rewritten `evidence-explorer.tsx` (text tier badges, record, sources, recovery), `source-badge.tsx` labels.
- **Removed:** `app/dev-console.tsx`, `app/replay.tsx`, `features/intelligence/intelligence-panel.tsx`, `features/f5_feed/feed-panel.tsx`.
- **Backend (KI-041):** `shared/ai/grounding.py` over-hedge and interpretive-descriptor checks; `features/f5_feed/explanation.py` prompt f5.explain.3 and new check inputs; `features/candidates.py` adds `subject` to AI evidence; `features/f6_summaries/summaries.py` prompt f6.summary.5 and rounded required rates; two new tests in `tests/test_ai.py`.
- **Fixes found in validation:** duplicated wordmark on mobile; hidden match picker and drawer issuing requests (Sheet fix); match-so-far "Required: — → 228"; consolidated notification showing only the first score; Manhattan bar heights; unrounded required rate; empty 0/0 match-so-far card; companion horizontal scroll.
- **Docs:** `docs/code_flow.md`, `ui_ux_design.md`, `showcase_requirements.md`, `system_architecture.md`, `implementation_roadmap.md`, `README.md`, `CLAUDE.md`; records in `.claude/context/`.
- **Status:** Done and validated; pending review. Not committed.

## 2026-12-04 — M7–M8-R: complete product experience and UI/UX redesign

- **Journey:** one page in `showcase/landing.tsx` (fans and their needs, persona cards with speech bubbles from `showcase/fans.tsx`, custom-fan drawer `features/f1_tracking/onboarding.tsx`, simulation, how it works, optional Behind); `/start` and `/experience` redirect.
- **Simulation:** `showcase/simulation.tsx` (workspace, playback, absence, match change, scorecard, AI status; single and dual layouts), `showcase/phone.tsx` (frame from 640 px), `showcase/guide.tsx` (play-to steps, absence buttons), `showcase/store.ts` (`stopAt`, `playTo`, `behind`), `replay-driver.ts` (pause at `stopAt`). Removed `showcase/workspace.tsx`.
- **App:** `showcase/companion.tsx` (in-phone screens via `ScreenContext`, header bell, banner), `features/f5_feed/for-you.tsx` (insight memory, New insight, earlier insights, frozen detail), `features/f2_events/notifications.tsx` (banner store and component), `features/f3_match/match-overview.tsx` (dark live score, conventional app), `features/f6_summaries/summaries.tsx` (concise catch-up, biggest moment, full catch-up).
- **Visual:** `app/globals.css` tokens and components, Inter in `app/layout.tsx`; evidence and source colours.
- **Backend:** prompt rule that "you" is the fan (`f5_feed/explanation.py` f5.explain.4, `f6_summaries/summaries.py` f6.summary.6). No API change.
- **Docs:** `ui_ux_design.md`, `showcase_requirements.md`, `code_flow.md`, `README.md`, `CLAUDE.md`, records. `.gitignore` ignores `review/`.
- **Status:** Done and validated; pending review. Not committed.

## 2026-12-04 — M7–M8-R2: dark sports-media visual revision

- **Why:** product owner found the light design dated and AI-generic; supplied FanCode and Dream11 screenshots as reference.
- **Changes:** `app/globals.css` (dark tokens, display, rail-title, tag, live-badge, live-dot, surface-glow, stripes; button styles), `app/layout.tsx` (Barlow Condensed display face), `showcase/landing.tsx` (hero with glow, outlined watermark, Track / Understand / Analyse tiles, "Pick a fan" rail, How it works tiles), `showcase/fans.tsx` (poster tiles, rail arrows, gradient avatars), `showcase/simulation.tsx`, `guide.tsx`, `phone.tsx`, `shared/ui.tsx` (wordmark, segmented, dialog backdrop), `features/f3_match/match-overview.tsx` (glowing score card, display score, ball contrast), `features/f2_events/notifications.tsx` (dark banner), `features/f5_feed/for-you.tsx` (new-insight pill contrast).
- **Status:** done; pending review. Not committed.
- **Follow-up:** `globals.css` palette as raw variables with `.theme-light` and phone sizing rules; `showcase/phone.tsx` light titanium frame, size `lg`/`md`; `showcase/simulation.tsx` single `Workspace` layout (replaces SingleView/DualView), compact `Playback` remote, compact fan headers and absence buttons; nav links from 1024 px; muted text #B3BBC8.
- **Second follow-up:** `showcase/phone.tsx` (dark app in a light titanium device, `TourSpot` spotlight), `globals.css` (height-driven phone sizing, `stage-h` utility, light app theme removed), `showcase/simulation.tsx` (`SingleLayout` three columns, `DualLayout`, compact header, `display: contents` stacking below 1024 px), `showcase/guide.tsx` (14-stop walkthrough: spot, tab, auto-play; `leaveGuide`), `showcase/store.ts` (`spot`, `appTab`, `showTab`; leaving the guide clears the spot), `showcase/companion.tsx` (tab requests from the walkthrough), `data-tour` anchors in for-you, match-overview, notifications, summaries and the app tab bar; landing buttons renamed Walkthrough.
- **Third follow-up:** `features/f5_feed/for-you.tsx` (compact top insight, full-width fact tiles with two-line values, tighter rows), `showcase/companion.tsx` and `shared/ui.tsx` (no scrollbar, less padding, rings removed), `showcase/simulation.tsx` (restart on the remote, Play/walkthrough exclusivity, full-screen snap section, tablet two-column and desktop three-column One fan layout), `showcase/phone.tsx` (stronger spotlight, clipped to the visible app area), `showcase/guide.tsx` (no outline, list one or two columns by container width), `f6_summaries/summaries.tsx`, `f3_match/match-overview.tsx` (rings removed), `globals.css` (`no-scrollbar`, `spot-pulse`, scroll snap). Not committed.
- **Fourth follow-up:** `showcase/guide.tsx` (story in four parts, 15 stops, automatic step-away/come-back, fan restore on leave), `showcase/phone.tsx` (spotlight target list and visibility check), `features/f2_events/notifications.tsx` (banner anchor), `features/f5_feed/for-you.tsx` (headed card sections, no truncation, brief AI line), new `showcase/stream.tsx` and the `stream` view in `store.ts` and `simulation.tsx`. Not committed.
- **Fifth follow-up:** `showcase/stream.tsx` (perspective ground, illustrative field, broadcast `ScoreBar` from replay state), `features/f3_match/match-overview.tsx` (`BallStrip` exported), `showcase/guide.tsx` (feature-tour wording, neutral part names, per-step "Shown in the demo"), `showcase/simulation.tsx` (tour chip in the demo header), `showcase/landing.tsx` ("5-minute feature tour"). Not committed.
- **Sixth follow-up:** `showcase/store.ts` (default view `stream`), `showcase/simulation.tsx` (On the stream first in the view switch), `showcase/guide.tsx` (tour opens on the stream view), `showcase/stream.tsx` (pre-match score bar shows both teams). Not committed.

## 2026-12-04 — Final product polish before M9 (D-054)

- **Scope:** approved polish prompt (product owner and ChatGPT); no redesign, no backend change.
- **Changes:** `showcase/guide.tsx` (QUICK highlights from existing checkpoints, `stopsOf`/`currentStop`, start panel with Quick highlights / Full walkthrough, collapsed step list, shorter step header), `showcase/store.ts` (`tour`), `showcase/simulation.tsx` (`currentStop`, Live replay / Simulated stream wording, untruncated labels, flexible two-phone header), `showcase/landing.tsx` (Highlights buttons, Match replay nav, Create your own button), `showcase/phone.tsx` (`.phone-compact` in two-phone views), `showcase/stream.tsx` (cardSummary overlay, replay wording, illustrative-field label), `features/f5_feed/for-you.tsx` (`cardSummary`, `plainLine`, deduplicated figures, sample line, `row-*` anchors), `features/f3_match/match-overview.tsx` (team name on its own line, compact mode), `features/f6_summaries/summaries.tsx` (overs-based catch-up, `ChaseChange`).
- **Status:** implemented; pending review. Not committed.

- Follow-up (2026-12-05): the landing page now says what the page is and that the engine is real. A new "About this demo" strip under the hero (`showcase/landing.tsx`, `AboutDemo`) states that this is a working prototype shown as an interactive demo, not a released app, and that only the match clock is simulated. It gives three "How to use it" steps and a "Real system, running now" panel with live figures from `/api/dataset` and `/api/ai/status` (matches, balls, players, competitions and years, AI model). The hero badge now reads "Working prototype · Interactive demo". "How it works" became "How it works: what is real", with a fourth card ("Fans are inputs, not scripts") and a button that opens Behind the intelligence. The guided-tour start text names the tour as a tour of the working prototype.
- Follow-up (2026-12-05), two redesigns:
  - **About this demo** (`showcase/landing.tsx`): now a full-width band in the page's sports style. It has a display headline ("Real engine. Replayed match."), big live figures and three clickable step tiles. Step 2 is the highlights button, so there is no separate button.
  - **Behind the intelligence** (`showcase/behind.tsx`): rebuilt as six clickable steps for the current ball (Data, This ball, History, Insights, For the fan, AI). Each step has one plain heading and sentence, plus a small live visual. The six visuals are counts; known versus hidden; the top four evidence questions with sample sizes; insight headlines; the five ranking factors as bars with plain names; and the AI explanation with its source. A bar above the steps moves the ball back or forward and switches the fan. The previous ranking table, candidate list and evidence explorer are unchanged, under a collapsed "Technical detail".
- Follow-up (2026-12-05):
  - About step 2 now reads "Watch the match replay · Then start the 90-second highlights".
  - Step 2 scrolls to the replay section in the Simulated stream view. It does not start a tour, so the tour starts from the panel beside the stream.
  - The CPU icons are gone from the pipeline buttons. "Open/Hide the pipeline" now has a rotating chevron; "See the pipeline for the current ball" has a trailing chevron.

## 2026-12-05 — Final guided-experience and presentation corrections before M9 (D-055)

- **Scope:** approved A–E corrections after the walkthrough recording; frontend only; no backend, ranking, policy, persona or provider change.
- **A, guided highlights:**
  - `showcase/phone.tsx` TourSpot: `name#ref` selectors; readiness via `data-feed-position`; 2.5 s fallback delay; scrolls only when the target's top is out of sight.
  - `showcase/guide.tsx`: Kohli-arrival stop plays 0→3; Insight, Matchup and Milestone stops use semantic targets.
  - `features/f2_events/notifications.tsx`: `data-ref` on the banner; a banner ringed by the step is held.
  - `features/f5_feed/for-you.tsx`: `data-ref` on the top card and rows, plus `data-feed-position`.
- **B, two fans:** `showNewInsight` (for-you) promotes the newer top insight exactly as the Show button does. `PlayTo` calls it once the fan's feed reaches the stop's end position, then rings both top insights.
- **C, Behind the intelligence:** the Behind stop moves to 40; the tour resets histories on that stop.
  - `showcase/behind.tsx`: copy depends on match state; History ranks evidence by the fan's cards and shows qualifications; opens on History during a tour.
- **D, catch-up:** `features/f6_summaries/summaries.tsx` has the new compact hierarchy, the chase in balls left, one AI takeaway, and players while away above simple detail. Full catch-up is unchanged.
- **E, visual and wording:**
  - Replay wording in `features/f3_match/match-overview.tsx`, `shared/ui.tsx` Kind and `showcase/simulation.tsx`.
  - Compact fan line above two phones.
  - Responsive `.phone-md` height in `app/globals.css`.
  - The development indicator is absent in the production build; no change was needed.
  - Familiar player names deferred (KI-050).
- **Status:** implemented; pending review. Not committed.

## M9.1 Final production readiness and deployment preparation (2026-12-05)

- **Records:** D-055 approval, product freeze, P-024, P-028 and P-027 recorded as D-056; M9.1 as D-057. KI-047 closed; KI-041, KI-044, KI-046, KI-048, KI-049 and KI-050 accepted. KI-045 resolved by the Playwright suite. KI-043 mitigated but open. New: KI-051 (AI wording), KI-052 (Playwright flake), KI-053 (single instance; Render specifics unverified).
- **Focused checks fixed:**
  - the alert banner yields when it covers a guided-tour target (`f2_events/notifications.tsx`);
  - the generic insight spot fallback was removed (`showcase/guide.tsx`);
  - leaving a tour restores the visitor's match, position, personas and history;
  - the condensed card keeps the sample line and the combined-competition scope (`f5_feed/for-you.tsx`).
- **AI controls:** new `shared/ai/store.py` (SQLite budget ledger and persistent cache) and provider changes:
  - daily attempt and token limits, reserved before every attempt;
  - fail-safe when the store is unavailable;
  - ephemeral storage disables generation;
  - input size bound;
  - stored and prepared records re-validated;
  - `budget_exhausted` status.
  
  Prompt `f5.explain.5` stops historical scope being attached to the card's live figures. Explanations now serve stored answers when generation is off (`may_answer`).
- **API protection:** new `app/protection.py` (rate limits, body cap, expensive concurrency, trusted-proxy address resolution); CORS exposes `Retry-After`.
- **Frontend availability:** `api.ts` waits for `/api/ready` once on cold start and retries; 429 text; `aiStatusText()`.
- **Tools and artifacts:**
  - `tools/prepare_ai.py` and `backend/ai_prepared.json` (12 records);
  - `tools/package_dataset.py` and `backend/dataset.artifact.json`;
  - `backend/Dockerfile`, `.dockerignore`, `render.yaml`;
  - `frontend/e2e/` (19 tests), `playwright.config.ts`, `NEXT_DIST_DIR`.
- **Docs:**
  - new `docs/deployment_runbook.md`;
  - README, code_flow, system_architecture, implementation_roadmap, CLAUDE.md, `.env.example`.
- **Hygiene:** `.gitignore` covers `/docs/*.mp4`, AI state, Playwright output, `/dist/` and `.next-e2e`.
- **Status:** implemented; pending review. Not deployed. Not committed.

## M9.2 stage 1: completely free deployment preparation (2026-12-05)

- **Records:** M9.1 approval and the P-013 free-hosting decision recorded as D-058; stage 1 as D-059. KI-043 updated (public AI off; per-visitor identity still unverified). KI-053 partly resolved. New: KI-054 (Render Free limits, accepted) and KI-055 (public AI coverage limited to the 12 prepared records, accepted).
- **Owner decision on AI coverage:** no expansion and no new provider calls. An exploratory preparation tool was written and its dry run sized the plan (353 new generations), but no provider call was made. The owner then reverted those working-tree changes before the free-deployment work began.
- **Deployment configuration:**
  - `render.yaml`: `plan: free`, no disk, `AI_ENABLED=false`, `AI_PROVIDER` and `AI_MODEL` matching the prepared records, `AI_STATE_PERSISTENT=false`, empty `TRUSTED_PROXIES`, `autoDeployTrigger: off`; `DATASET_URL` and `CORS_ORIGINS` set in the dashboard.
  - `backend/Dockerfile`: the dataset is installed at build time by `python -m tools.package_dataset install`.
  - `tools/package_dataset.py`: new `install` command. It accepts https only, streams the download with a size bound, checks the archive SHA-256, extracts only the expected files by base name, and verifies the database.
  - `dataset.artifact.json`: now pins the archive size and SHA-256.
- **Security:**
  - `SecurityHeaders` middleware adds nosniff, `X-Frame-Options: DENY` and `Referrer-Policy: no-referrer` to API responses.
  - Frontend headers are set in `next.config.ts`, without a CSP.
  - Opt-in `LOG_CLIENT_ADDRESSES` logs the proxy chain.
- **Frontend:**
  - `ServerStarting` notice with Retry, fed by the wake state in `api.ts` and mounted on the landing page.
  - Natural-language setup states it is off on the public demo, disables its button and points to the manual settings.
- **Tests:**
  - `test_protection.py`: headers and opt-in logging.
  - Playwright: startup notice assertion; public AI-off wording test; the mocked-AI statement test now mocks an enabled status.
- **Docs:**
  - runbook rewritten for the free deployment, with owner steps, environment tables, free-tier limits and the security checklist;
  - README, system_architecture, implementation_roadmap, code_flow, CLAUDE.md and `.env.example` updated;
  - data-release README prepared in `dist/data-release/README.md` (ignored; for the public data repository).
- **Status:** configuration implemented and validated locally. Not deployed, not committed.

## 2026-12-05 — M9.2 production CORS diagnosis

- Symptom: deployed frontend (`https://creaseiq-live.vercel.app`) showed "The demo server did not start in time"; browser reported missing `Access-Control-Allow-Origin` although the API answered 200.
- Root cause (configuration, not code): Render `CORS_ORIGINS` still holds `https://creaseiq.vercel.app`, the first-guess origin from runbook step 3.4; step 5 (replace with the real Vercel origin) was not applied. Evidence: production echoes `access-control-allow-origin` only for `Origin: https://creaseiq.vercel.app`; `https://creaseiq-live.vercel.app`, trailing-slash, quoted, http, `http://localhost:3000` and unrelated origins get none.
- Code path checked: `app/main.py` reads `CORS_ORIGINS` at runtime (comma-separated, whitespace stripped, exact match by Starlette `CORSMiddleware`; methods GET, POST; header Content-Type). No application change needed.
- Change: `docs/deployment_runbook.md` §4 steps 3.4 and 5 reworded so the placeholder origin is not taken as final, with a curl check.
- Owner action: set `CORS_ORIGINS=https://creaseiq-live.vercel.app` in the Render dashboard and redeploy; production verification follows.

## 2026-12-05 — M9.2 deployed playback and guided-stop corrections (D-060)

- Measured on the deployed site (Playwright against https://creaseiq-live.vercel.app): replay events per second at 0.5×/1×/2×/5× were 0.40/0.75/1.30/2.10; every step and warm feed took about 250 ms of round trip; no 429 or 503. The first feed of a match not yet computed took about 19 s on Render (1473489 at 200), with steps unaffected.
- Causes: (1) the driver started each interval only after the previous step response, adding the round trip to every event; (2) the first feed of a match computes its historical evidence once, and two fans at the same moment both computed it; the two-phone stop showed Done once the cursor arrived, so both phones could still show skeletons; (3) a feed sent while the fan was away that landed after the return cleared `returning`, so the catch-up request was never made (reproduced with 250 ms latency); (4) `playTo` overwrote the visitor's speed with the walkthrough's.
- Frontend: `replay-driver.ts` pacing from send time with due-event batching (`count`, at most 12, clamped to `stopAt`); `store.ts` `playSpeed` for walkthrough runs; `guide.tsx` readiness (every phone's feed at the stop position, catch-up arrived) with a 45 s bound and "Retry this stop"; `personas.ts` `applyFeed(..., asked)` so only the return request's answer ends an absence; `use-latest.ts` retry, used by the phone's feed error.
- Backend: `/api/replay/{id}/step?count=` (1–12, event unit); single-flight `IntelligenceService.generate`; `IntelligenceService.warm` started at startup when `WARM_REPLAY` is set; `DUCKDB_THREADS` in `shared/db.py`; render.yaml sets both.
- Phone size: production and local use the same CSS; two-phone screens are 287×622 px at 1440×900 and 230×452 px at a 730 px-high window (height-driven, D-055). No change made.

## 2026-12-05 — M9.2 closure: root redirect, monitoring endpoint, records (D-061)

- `backend/app/main.py`: `/` (GET, HEAD, not in the schema) answers 307 to the first `CORS_ORIGINS` entry that is a bare http(s) origin; 404 when none. No new environment variable: production already sets `CORS_ORIGINS=https://creaseiq-live.vercel.app`, local development redirects to `http://localhost:3000`. The target never comes from the request. `/api/health` now answers HEAD as well as GET (UptimeRobot sends HEAD by default; the deployed API answered 405). `/api/ready` unchanged.
- `backend/tests/test_api.py`: redirect target and status for GET and HEAD with hostile Host, X-Forwarded-Host and query; HEAD health; readiness, docs and unknown API paths unaffected; no target configured gives 404.
- Docs: runbook status, health vs readiness vs root, UptimeRobot Free setup and Render free-hour warning, deployed results, security rows; README, CLAUDE.md, system_architecture, code_flow, decisions (D-061), known issues (KI-043 final assessment, KI-056 accepted, KI-057 new), status.

## 2026-12-05 — M9.2 closed (D-062)

- Owner committed, pushed and deployed the closure (commit `68f89b2`) and created the UptimeRobot Free monitor. Deployed checks passed (validation log). Records updated: KI-057 accepted, KI-043 accepted as partially mitigated, D-062, status, runbook, CLAUDE.md, README. No code change.

## 2026-12-05 — M9.3 branding, social metadata and submission documentation (D-063, D-064)

- Records: owner approvals (D-062, P-013, P-024, P-027, P-028, D-054, D-055) and accepted limitations recorded (D-063); known-issue statuses say "Accepted limitation", not resolved.
- Brand symbol: three concepts compared at 16 to 180 px (`review/m9-3/icon-concepts.png`): A "Ci" (chosen), B C-with-crease-bar, C the earlier stumps glyph. `frontend/src/app/icon.svg` is the source; `favicon.ico` (PNG-in-ICO 16/32/48, replaces the 15 KB default) and `apple-icon.png` (180, full-bleed) rendered from it with the installed Playwright Chrome; ICO packed with a standard-library script. No new dependency.
- Social preview: `frontend/public/og.png` 1200x630, 150 KB: brand symbol and wordmark, "Same match. Different fans. Different needs.", "Your match, understood.", "Track · Understand · Analyse", two simplified phones with the real verified two-fan stop (94/1 after 8.4 overs; Aarav "Kohli 51 off 29", Rajesh "After 8 overs: 85/1"). No video imagery.
- Metadata (`app/layout.tsx`, `shared/brand.ts`, `app/page.tsx`): title "CreaseIQ — Your match, understood.", description, applicationName, metadataBase, Open Graph (type, site name, title, description, url, image with size and alt), Twitter `summary_large_image`, canonical on `/`. Wordmark (`shared/ui.tsx`) uses the new symbol.
- Docs: README rewritten for submission (problem, solution, demo, tour, features, intelligence, current architecture with Mermaid, stack, dataset table, grounded AI, prototype vs product, proposed architecture with Mermaid and stack table, roadmap, setup, validation, limitations, attribution); `docs/system_architecture.md` current-architecture summary and proposed future production architecture A–L with stack table; `docs/implementation_roadmap.md` M9 row, future roadmap, proposed evaluation metrics; `docs/ui_ux_design.md`, `docs/code_flow.md`, runbook link-preview section; CLAUDE.md, status, decisions, known issues.

## 2026-12-05 — M9.3 closure (D-065)

- Documentation corrections only: README and `docs/system_architecture.md` §G spell out the proposed shared AI cache key (evidence compatibility, match context, materially relevant fan context, depth, prompt version, model); README and runbook §17 separate the expected AI-label difference from the three network-dependent interaction differences. Closure records: D-065, status, CLAUDE.md, runbook. No application change.

## 2026-12-05 — Final social preview refinement (owner-approved, D-064)

- `frontend/public/og.png` replaced by the owner-chosen editorial composition (option B of two, refined: thinner and dimmer crease line, larger "Personalised cricket intelligence" kicker, fainter outlined "Every fan counts"). Built from the landing page's fonts, colours, texture and wordmark; rendered with the installed Playwright Chrome; 1200x630 PNG, 242 KB. No phones, cards or statistics. The Open Graph and Twitter alt text in `app/layout.tsx` now describes the new image. Review images in `review/og-refine/`.

## 2026-12-06 — M9.4 Mobile experience and attention-aware intelligence (D-066)

- Audit: owner's recording (62 s, 384x848) and code; baseline and root causes in `docs/ui_ux_design.md` (M9.4 section).
- `shared/cricket.ts`: `shortName`, `shortSubject`, `brief` (glance text cut at clause boundaries; word-bearing parentheticals dropped, numeric kept; `figure` mode keeps the first number in a history line). `shared/ui.tsx`: `useNarrow`, full-screen sheets on phones, `Segmented` short labels and fill.
- `features/f5_feed/for-you.tsx`: `glance` (replaces `cardSummary`; depth density table), `InsightCard` with three layers (glance; Why it matters, frozen while open with Show latest; Full analysis opens InsightDetail), `Folded` lists (More insights, Earlier insights, Background context; force-open while the tour points inside), calm empty state, `usePinnedInsight`.
- `features/f2_events/notifications.tsx`: banner title cut to its first clause, score in the detail line, one-line `strip` variant for the stream; full title kept in the centre.
- `showcase/`: `phone.tsx` flow mode below 640 px and page-mode spotlight scrolling; `companion.tsx` mobile header (fan name and bell), sticky banner and tab bar above the dock and safe area; `simulation.tsx` one-row controls with speed cycle and More, short view labels, compact fan header, mobile comparison below 768 px; new `compare.tsx` (SharedMoment, FanColumn, ScoreAppColumn); `stream.tsx` full-bleed field, alert strip, insight below the field; `guide.tsx` GuideDock and compact GuideStart; `fans.tsx` vertical fan list on phones; `landing.tsx` non-sticky nav and smaller stats on phones.
- Correction cycle 1 (after the viewport sweep): phone tap targets raised to 40 px for the walkthrough stop list, Change (match), the fan header button, Match details and Dismiss summary.
- Correction cycle 2 (after the browser suite): Full analysis shows the complete past-record scope, including the "matches completed before" cutoff that the glance source omits. Two test assertions updated for the intended change: the card's source wording (`Past record · N … in M matches · IPL`), and the landing test now looks for a visible fan name (phones and desktop render different fan lists).
- `frontend/e2e/glance.spec.ts`: pure tests for the glance text helpers.
- Unchanged: backend, dataset, ranking, prompts, prepared AI cache; no new dependency.

## 2026-12-06 — M9.4 owner-review correction cycle (D-067)

- Investigation, two fans: at positions 100–106 Aarav and Rajesh both rank the 8-over checkpoint first (S about 0.77 and 0.89). At 107 Aarav's primary becomes `player.batting.current` (Kohli 51 off 29). The pinned-insight rule keeps the checkpoint pinned and offers the new primary as "New insight · Show"; the guided stop presses it. No rendering defect and no faked difference. The broken line "In 119 innings that reached over 9." came from clause cutting.
- Backend `features/f5_feed/feed.py` `_card`: evidence `values` are sent at every depth; `uncertainty` stays Advanced-only. Test `test_feed_layout_ranking_and_depth` asserts that Simple and Advanced carry the same values.
- `frontend/src/features/f5_feed/glance.ts` (new): type-aware glance builders (matchup; batting phase, entry, current and role; bowling phase, spell, opening over and pressure; checkpoint; outlook; chase and final over; target) plus a whole-first-sentence fallback; `where(scope)`; `MORE_ON_CARD` by depth. Live "1 runs" and "1 wickets" read in the singular.
- `for-you.tsx`:
  - the card uses `glance()`;
  - "Why it matters" shows the remaining record, the takeaway (AI observations folded), "Why {fan} sees this" and the limitations; the "In full" block was removed;
  - the New insight pill is about 40 px on phones;
  - labels are 11 px.
- `shared/cricket.ts`: `brief` replaced by `alertTitle`.
- `notifications.tsx`: compact banner above the score and an about 40 px strip.
- `companion.tsx`: "Whose app?" FanSwitch sheet; the banner sits before the header.
- `simulation.tsx`:
  - phone layout is remote plus app in one block, so stickiness ends after the app;
  - the fan card is hidden on phones;
  - the status uses short names;
  - the How it works link is 44 px.
- `compare.tsx`: "Why for {fan}", PairLine below 360 px, TourSpot ring and `data-tour` targets.
- `guide.tsx`: `narrow` copy and spot overrides (KI-059); GuideStart buttons no longer wrap.
- `stream.tsx`: overlay shows the glance takeaway.
- `ui.tsx`: Segmented fill tabs do not wrap.
- `summaries.tsx`: in the initial catch-up, an AI "what matters now" that restates the chase runs and balls points to Full catch-up instead; the text itself is unchanged.
- e2e:
  - `glance.spec.ts` rewritten (9 pure tests);
  - `replay.spec.ts` source assertion split into sample and scope.
- `.gitignore`: `*.mp4` and `/docs/*.mp4` rules restored, identical to HEAD; recordings kept.
- Attention audit (scratchpad script against the AI-off backend): see KI-061 and the validation log. No ranking or alert-policy change.
- Unchanged: dataset, prompts, prepared AI cache, ranking, alert policy; no new dependency.

## 2026-12-06 — M9.4 owner acceptance and release preparation (D-068)

- Owner approval recorded. The owner tested the production review build on their iPhone in Safari (owner-reported; Claude did not observe it).
- Known-issue decisions recorded: KI-058 resolved, KI-059 resolved, KI-060 accepted limitation, KI-061 accepted limitation. No code changes in this step.
- Review environment cleaned up:
  - servers on 3300 and 8100 stopped, including the orphan `next start` process;
  - `frontend/.next-phone/` and the temporary AI state deleted;
  - no "CreaseIQ" firewall rule present (read without admin rights);
  - the owner's 3000 and 8000 servers left running.

## 2026-12-06 — M9.4 release and closure (D-069)

- Commit `53e9d83` pushed to `main`. Vercel and Render both serve it, and production is verified (validation log).
- Closure records added: D-069, status, `CLAUDE.md`, deployment runbook (M9.4 release section and §17 results). Documentation only.
