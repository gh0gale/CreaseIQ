# Code flow

How the repository is organised and how a request moves through it. Names below are the actual modules and functions. Update this file after any meaningful implementation change (`.claude/rules/code-organization.md`).

**Implemented:** F0 data foundation (M1); shared match state and replay (M2); shared historical evidence (M3); F3 match intelligence and F4 player intelligence (M4); F1 tracking and preferences, F2 events and notifications, F5 personalised feed ranking and grouping (M5); the shared AI provider, grounding validation, F5 AI explanations, F6 catch-up, match-so-far and post-match summaries, F1 natural-language preferences, and the KI-037 situation lifecycle (M6).

The fan-facing interface (F1–F6 companion) and the evaluator showcase were added in the combined M7–M8 cycle and redesigned in M7–M8-R as one continuous page: fans and the problem, the simulation (evaluator controls beside the real app in a phone frame), comparisons, Behind the Intelligence. The M1–M6 development console was removed.

**Not yet implemented:** deployment and final validation (M9).

No folders exist for the features that are not built yet.

## Repository tree

```text
backend/
  app/                    HTTP layer only
    main.py               create_app(): routes, input validation, dependency wiring; `/` redirects to the app (first CORS origin)
    protection.py         Protection ASGI middleware (M9.1): per-client rate limits, body cap, expensive-route concurrency;
                          SecurityHeaders (M9.2); opt-in LOG_CLIENT_ADDRESSES proxy-chain logging
    schemas.py            Pydantic response and request contracts
  f0_data/                F0 data foundation (offline, CLI)
    sources.py            Cricsheet sources, dataset lock, snapshot verification
    acquire.py            reproducible acquisition of the pinned snapshot
    normalise.py          Cricsheet JSON -> canonical table rows (pure)
    build.py              Parquet + DuckDB build, versioned by snapshot and schema
    schema.sql            normalised tables
    derive.sql            derived analytical tables (delivery_context, over_summaries, ...)
  shared/                 foundations used by more than one feature
    db.py                 read-only DuckDB access (Database, default_db_path)
    catalogue.py          outcome-free match, player and team catalogue queries
    cricket/              cricket rules, match state and replay (I1, I2)
      config.py           format configurations and phases (T20, ODI)
      conventions.py      scoring conventions (legal ball, ball faced, dots, rates, dismissal credit)
      state.py            event timeline (build_events) and state reducer (MatchState, replay)
      replay.py           ReplayService: timeline cache, navigation, state rendering
      consistency.py      dataset-wide check: Python engine v SQL derived tables
    history/              historical evidence (I3, I4)
      policy.py           thresholds, bands, eras, exclusions (POLICY_VERSION)
      scope.py            eligible-history CTE: cutoff, format, replay-match exclusion, quality filters
      metrics.py          metric registry: observation SQL, summed fields, parameters
      evaluate.py         aggregation, tiers, Wilson intervals, distributions, evidence record, sources
      matching.py         historical context from replay state; candidate ladders; selection rule
      service.py          HistoryService: evidence cache, compare(), analyse(), sources()
    ai/                   provider-independent AI layer (M6)
      provider.py         AIConfig (environment), AIProvider.generate(): cache, de-duplication, concurrency,
                          timeouts, bounded retries, schema check, one regeneration; Gemini REST transport
      grounding.py        check(): numbers, evidence ids, names, forbidden claims, future outcomes, caution wording
      store.py            Budget (SQLite daily ledger, UTC reset) and CacheStore (persistent cache + prepared artifact) (M9.1)
  features/               product features built on the shared foundations
    flow.py               IntelligenceService.generate(): entry point for F3 + F4
    triggers.py           trace(): trigger detection and lifecycle from one reducer pass
    candidates.py         candidate contract: Env, make(), evidence references, phase benchmarks, ai_evidence()
    policy.py             F3/F4 configuration (INTEL_POLICY_VERSION)
    f3_match/
      match.py            F3 match intelligence builders
    f4_player/
      roles.py            historical role derivation
      batting.py          entry, phase and current-innings batting intelligence
      bowling.py          opening over, spell, phase and pressure bowling intelligence
      matchup.py          automatic batter v bowler matchups
    f1_tracking/
      tracking.py         F1: Preferences, presets, resolve() -> UserContext (with participation), player status,
                          recommend(), participants(), team_names(), interpret() (natural-language proposal)
    f2_events/
      events.py           F2: EventLog (event detection plus situation lifecycle), decide_all(), notifications()
    f5_feed/
      feed.py             F5: score() (I7 ranking S, C = applicability + freshness), grouping, layout, build_feed()
      explanation.py      F5: explain(): evidence package, grounded AI explanation, deterministic fallback
    f6_summaries/
      summaries.py        F6: catch_up(), match_so_far(), post_match() (deterministic), narrate() (grounded AI)
  tests/                  pytest suites (engine, normalise, API, replay API, history, intelligence, AI budget, protection)
  tools/                  M9.1 operator CLIs
    prepare_ai.py         export validated AI records into ai_prepared.json (guided-tour narration)
    package_dataset.py    package / install (Docker build: https, size-bounded, archive SHA-256) / verify the DuckDB artifact
  dataset.lock.json       pinned Cricsheet archives (committed)
  dataset.artifact.json   checksum and counts of the packaged DuckDB build (M9.1)
  ai_prepared.json        prepared, re-validated AI narration shipped with the image (M9.1)
  Dockerfile              backend image (dataset verified at start, single worker)

frontend/src/
  app/                    Next.js routing only (all pages static)
    layout.tsx            static metadata from BRAND (title, description, metadataBase, Open Graph, Twitter card with /og.png), fonts, theme colour
    icon.svg, favicon.ico, apple-icon.png   brand symbol and its icon renditions (Next.js file conventions)
    globals.css           design tokens (warm off-white #F5F5F3, white surfaces, charcoal #171717, vermilion accent #CF3B1E, dark match surface #232931, semantic colours), focus, reduced motion, .btn/.card/.chip, arrive / drop-in / slide-in motion
    page.tsx              /  renders showcase/landing.tsx (the whole showcase)
    start/page.tsx        /start redirects to /#fans
    experience/page.tsx   /experience redirects to /#simulation
  features/               the fan app, by approved module
    f1_tracking/
      personas.ts         persona store (Zustand, sessionStorage "creaseiq-personas"): preferences, presets, per-persona per-match history (seen, tray, unread, catch-up)
      onboarding.tsx      CustomFanSetup: one compact form (name, NL proposal, teams, players, interests, depth, alerts) ending in F1 replay recommendations
      profile.tsx         Profile tab: follows, interests, depth, alerts, per-event alerts, NL proposal; exports SearchPicker, MatchPlayers, InterestPicker
      watchlist.tsx       Following tab: tracked players and live status, teams, participation of other follows, match-only watchlist
    f2_events/
      notifications.tsx   pushBanner / clearBanner (non-persisted banner store), NotificationBanner (in-app banner inside the phone), NotificationBell, NotificationCentre (alert mode, focus on a tapped alert)
    f3_match/
      match-overview.tsx  LiveScore (dark score card: score, chase need, batters, bowler, this over; details on demand), MatchOverview, Scorecard, ConventionalScoreboard
    f4_player/
      player-detail.tsx   PlayerDetail: live figures plus that player's F3/F4 candidates with evidence
    f5_feed/
      glance.ts           glance(card): type-aware glance wording (title, current line, takeaway, depth extras, source) built from evidence values and live facts; whole-first-sentence fallback; where(scope), MORE_ON_CARD
      for-you.tsx         useFeed (feed + banner + insight memory), useExplanations, insight memory (pinned insight, earlier insights, usePinnedInsight), InsightCard (three layers: glance from glance.ts, Why it matters frozen while open, Full analysis), Folded (More insights, Earlier insights, Background context), ForYou home screen, InsightDetail snapshot screen
    f6_summaries/
      summaries.tsx       SummaryCard (concise catch-up / match so far: overs missed, before → after score, runs and wickets while away, ChaseChange (needed from balls left, required-rate change), "You missed" moment, players while away at balanced or advanced detail, one AI "what matters now" line; full catch-up with every narrative section, players and timeline on demand), PostMatchReport
  showcase/               the evaluator layer around the app
    store.ts              workspace store (Zustand, sessionStorage "creaseiq-workspace-r"): match, cursor, playback, stop-at target, personas, view mode (default stream), guide step and tour (full or quick), Behind open; plus the latest replay state, feeds and explanations
    replay-driver.ts      useReplayDriver: the single owner of replay requests (state, step, seek, playback paced from send time with due events batched, pause at stop-at; latest wins)
    landing.tsx           / the page: nav, problem and fans (#fans), Simulation, how it works (#how), Behind (#behind), custom fan drawer
    fans.tsx              FAN_STORY copy, FanAvatar, FanCards (selectable fans with speech bubbles; preference line from real preferences), fanSummary
    simulation.tsx        #simulation: SingleView (workspace left, sticky phone right), DualView (two phones: Two fans, Score app vs CreaseIQ; or the stream concept), Playback, MoreControls, absence, match picker, scorecard
    phone.tsx             PhoneFrame: bezel, status bar, home indicator from sm up; below 640 px the app flows in the page (no frame, no inner scroll); TourSpot (walkthrough ring on the first visible data-tour target; scrolls the app or, on phones, the page)
    compare.tsx           MobileCompare (below 768 px): SharedMoment, one FanColumn per fan from its own useFeed and pinned insight (glance title, takeaway, "Why for"), PairLine below 360 px, TourSpot for the walkthrough, or ScoreAppColumn beside the fan
    stream.tsx            StreamView: simulated live stream on the match replay (illustrative ground and field, broadcast ScoreBar from replay state, the fan's alert banner (one-line strip on phones) and glance overlay; on phones the top insight sits below the field)
    companion.tsx         Companion: the fan app shell (header, bell, banner, tabs Home, Matches, Following, Profile, away screen, in-app screens)
    catalogue.tsx         Featured, Recommended, Browse (filters, search, pages; outcomes hidden)
    guide.tsx             CHECKPOINTS (IPL 1473458, full walkthrough of 15 stops in four parts; play-to and step-away targets), QUICK (six of those stops, shorter wording), stopsOf, currentStop, MORE entries, GuidePanel, GuideStart, startGuide(tour), leaveGuide (restores the evaluator's fan); semantic spot targets (name#ref), PlayTo reveal (fan's own New insight via for-you showNewInsight); GuideDock (fixed bottom walkthrough dock on phones, publishes --dock-h)
    behind.tsx            Behind the Intelligence: one ball through six clickable steps (data, this ball, history, insights, ranking for the fan, AI) with live values, ball stepper and fan switch; full ranking table, candidates and evidence explorer under "Technical detail"
  shared/
    brand.ts              BRAND (name CreaseIQ, tagline, production url, social description, disclaimer) and team badge colours
    cricket.ts            overs, ball labels (legal balls vs extras), ball marks, event text, figure lines; alertTitle (drops worded brackets and a trailing score), shortName, shortSubject
    ui.tsx                ScreenContext, Wordmark, TeamBadge, Sheet (in-app screen inside the phone, full screen on phones, page-level dialog elsewhere; children render only while open), Segmented (short labels on phones), useNarrow, Kind, Skeleton, Empty, ErrorNote
    evidence-explorer.tsx TierBadge, EvidenceDetail, Sources (paginated), withRecovery, EvidenceExplorer (analysis populations)
    source-badge.tsx      AI explanation / reused / verified facts, no AI / mock labels
    use-latest.ts         non-starving latest-wins request hook (with retry)
  lib/
    api.ts                typed API client and response types; send() waits once for /api/ready on 0/502/503/504 (cold start)
                          and retries, 429 shows Retry-After; aiStatusText() (enabled, disabled, budget used, reused only);
                          wakeState/onWakeChange feed shared/ui ServerStarting (startup notice with Retry, M9.2)

frontend/e2e/             Playwright suite (M9.1, KI-045): landing, tours, replay, availability states, responsive;
                          playwright.config.ts starts its own backend (port 8100, AI off) and production build (3200, .next-e2e)

research/p2/              P2 exploratory scripts (unchanged, standalone)
data/                     git-ignored: raw/<snapshot>/ and builds/<build_version>/
```

### Dependency direction

`app` depends on `features`, `shared` and `f0_data`. `features` depends on `shared` (including `shared.ai`). Among the features, only `features/flow.py` imports `f1_tracking`, `f2_events`, `f5_feed` and `f6_summaries`; those do not import each other or `flow.py` (they receive the F1 `UserContext` as an argument), except that `f5_feed/explanation.py` uses `f5_feed/feed.group_key` inside its own feature. There is no cycle. `shared.ai` imports nothing from `features`. `shared` depends on `f0_data` only for the build-version and lock helpers used by `db.py`. `f0_data` depends on `shared.cricket.conventions` for the dismissal allowlist. There are no cycles.

In the frontend, `app` depends on `showcase` and `features`. `showcase` depends on `features`, `shared` and `lib`; `features` depends on `shared` and `lib`. Two deliberate exceptions: `showcase/store.ts` (which imports only `lib` types) is read by `f3_match`, `f4_player` and `f5_feed` for the shared replay cursor and state, and `f1_tracking/onboarding.tsx` reuses `showcase/catalogue.tsx` (Featured, Recommended). `catalogue.tsx` imports only the F1 persona store, so there is no cycle.

## F0 — offline data acquisition and build

- **Purpose:** produce the versioned, read-only analytical store.
- **Input:** `backend/dataset.lock.json` and the pinned Cricsheet archives in `data/raw/<snapshot>/`.
- **Entry points:**
  - `python -m f0_data.acquire` (`acquire.main`, which calls `ensure_pinned` or `refresh`);
  - `python -m f0_data.build` (`build.main`, which calls `build`).
- **Sequence:**
  1. `sources.read_lock`, then `verify_snapshot` checks every archive against its SHA-256.
  2. `build.normalise_archives` reads each match JSON and calls `normalise.normalise_match`, which returns canonical rows and quality flags. Rows are written to Parquet with `write_parquet`.
  3. `build.build_dimensions` writes the competition, team, player and venue dimensions from the normaliser output and the Cricsheet registers.
  4. `build.load_duckdb` loads the Parquet files, applies `schema.sql`, runs `derive.sql` to create the derived tables, and writes `dataset_info`.
  5. The temporary directory is renamed to `data/builds/<snapshot_id>.s<SCHEMA_VERSION>/`.
- **Output:** `cricket.duckdb`, the Parquet files and `build_info.json`.
- **Consumers:** `shared/db.py` (`default_db_path` uses `build.build_version` and `sources.read_lock`).

## Runtime replay flow (shared/cricket)

- **Purpose:** the factual match state at any replay position, with no future leakage.
- **Input:** `match_id` and `position` (an index into the event timeline).
- **Entry points:**
  - `ReplayService.get(match_id)` returns a `Timeline`;
  - `ReplayService.state(tl, position)`, `step(...)` and `seek_over(...)` navigate and render it.
- **Sequence:**
  1. `app.main.get_timeline` validates the id, then calls `ReplayService.get`. An ineligible match gives 409, an unknown one 404.
  2. `ReplayService._load` reads the match, innings, deliveries, dismissals and replacements once, keeps them in an LRU cache of 64 matches, and calls `state.build_events`. That produces the fixed event list: `start`, `i{n}-start`, `i{n}-b{seq}-stage`, `i{n}-b{seq}`, `i{n}-end`, `end`.
  3. `app.main.checked` rejects a position past the end of the match (422).
  4. `state.replay(data, events, position)` applies events 0..position to a fresh `MatchState` through `MatchState.apply`. Scoring uses `conventions.py`. The match outcome is read only at the `end` event.
  5. `replay.render` builds the typed state view (`app.schemas.ReplayState`).
- **Output:** the `ReplayState` JSON.
- **Consumers:** `/api/replay/{id}/state|step|seek`, `history.matching` (context) and `features.triggers` (which uses the same reducer).

## Historical evidence flow (shared/history)

- **Purpose:** reliable historical comparisons for a replay context, with scope and sample disclosure.
- **Input:** a `HistoricalContext` (built from the replay state) or an explicit `HistoryQuery`.
- **Entry points:**
  - `HistoryService.compare(metric_id, candidates)`;
  - `HistoryService.evidence(metric, scope, params)`;
  - `HistoryService.analyse(tl, position)`.
- **Sequence:**
  1. `matching.context_from_state(tl, st)` (or `build_context(tl, position)`) derives:
     - the cutoff (the replay match start date) and format;
     - competition, venue, era and opposition class;
     - phase, score, the last completed-over checkpoint and the chase state;
     - the current striker and bowler.
  2. `matching.ladder(ctx, metric_id, params, venue)` and `chase_ladder(...)` return ordered `Candidate`s, from most to least specific. Each candidate is a (label, `Scope`, params, relaxed) tuple.
  3. `HistoryService.evidence` keys each candidate by `evaluate.evidence_id`. That id hashes the dataset, metric, policy, scope and parameters, so routine positions hit the cache (2,048 entries).
  4. On a cache miss, `evaluate.evaluate` binds `scope.matches_cte(scope)` (the hard constraints) to the metric SQL from `metrics.py`. It then computes:
     - per-competition and combined aggregates;
     - the tier (`tier_for`);
     - the Wilson interval, distribution and matched ranges;
     - data-quality exclusions;
     - the `recovery` query.
  5. `matching.select(tiers)` picks the first candidate rated Standard or better, else the first Limited one, else none. The values never influence the selection.
- **Output:** evidence records (`app.schemas.Evidence`) and the analysis listing (`AnalysisResponse`).
- **Consumers:**
  - `/api/history/*`;
  - `/api/replay/{id}/context|analysis`;
  - `features.candidates.compare`.

## F3 / F4 intelligence flow (features)

**Entry point:** `features.flow.IntelligenceService.generate(timeline, position)`. One instance is created in `app.main.create_app` (`app.state.intel`).

1. **Cache.** Look up `(match_id, position)` in the bounded response cache (256 entries).
2. **Triggers.** `features.triggers.trace(tl, position)` replays events 0..position once. After each event:
   - `matching.context_from_state` gives the historical context;
   - `observe(state, ctx, encounters)` lists the trigger groups the revealed state supports. Match groups come from `observe` and `_progression`; player groups come from `_players`.
   - A group (`Group`) starts when its trigger first holds, gets a new revision when its context key changes, and ends with the status `historical` or `completed`.
   - The result, `Trace`, holds the final state, the context, the active groups, the ended groups and the revealed delivery sequence.
3. **Builders.** For each active group, sorted by key, call `BUILDERS[group.category](env, group)`. `Env` (in `features/candidates.py`) carries the timeline, trace, history service and cursor.
4. **Inside each builder:**
   - read live facts from `env.st` and `env.delivered(innings)`;
   - build a candidate ladder with `env.ladder` or a specialised ladder;
   - call `candidates.compare(...)`, which calls `HistoryService.compare`. It returns the selected evidence reference; values are withheld unless the tier is usable;
   - write the deterministic headline and explanation;
   - call `candidates.make(...)`.
5. **`make()` assembles the typed candidate:**
   - id, trigger, facts and wording;
   - evidence and quality;
   - scope and limitations;
   - relevance, significance and lifecycle;
   - dedupe key and validity.
6. **Response.** `_lifecycle(trace)` adds the superseded, historical and completed entries. The service then adds stats and caches the response.

**F3 match intelligence** (`features/f3_match/match.py`):

| Builder | Group category |
|---|---|
| `b_preview` | `match.preview` |
| `b_target` | `match.target` |
| `b_checkpoint` | `match.checkpoint` |
| `b_outlook` | `match.first_innings_outlook` |
| `b_chase` (uses `classify`, `chase_ladder`) | `match.chase` |
| `b_final_over` | `match.final_over` |
| `b_progression` | `match.progression.*` |
| `b_phase` | `match.phase` |
| `b_resources` | `match.resources` |
| `b_innings_complete` | `match.innings_complete` |
| `b_match_complete` | `match.complete` |

Team outcome evidence is described as a historical frequency, never as a win probability.

**F4 player intelligence** (`features/f4_player/`):

| File | Builders |
|---|---|
| `roles.py` | `b_role`; also `derive_roles` and `role_evidence` |
| `batting.py` | `b_entry`, `b_bat_phase`, `b_bat_current` |
| `bowling.py` | `b_opening`, `b_spell`, `b_bowl_phase`, `b_pressure` |
| `matchup.py` | `b_matchup` |

`exposure_by_phase` and `phase_benchmarks` (in `candidates.py`) supply the benchmark-relative contribution used by both batting and bowling.

- **Output:** `app.schemas.IntelligenceResponse`.
- **Consumers:**
  - `/api/replay/{id}/intelligence` and its `/match`, `/players` and `/matchups` filters, which use `IntelligenceService.select`;
  - `features.flow.personalise` (M5 feed), and later M6 grounded wording.

## M5 personalised flow (F1, F2, F5)

**Principle:** candidate generation is shared and persona-independent (`IntelligenceService.generate`, cached per match and position). Personalisation only selects, ranks, groups, decides alerts and builds the catch-up. The backend keeps no persona state: the browser sends the preferences and its history fields with every request.

**Entry points** (`features/flow.py`):
- `personalise(intel, log, tl, position, prefs, since, last_seen)`: the full feed (`POST /api/replay/{id}/feed`);
- `persona_events(log, tl, position, prefs, since)`: F2 alone (`POST /api/replay/{id}/events`).

**Sequence of `personalise`:**
1. **Shared candidates.** `IntelligenceService.generate(tl, position)` (unchanged M4 code, including triggers, significance signals, lifecycle and dedupe keys).
2. **Events.** `EventLog.at(tl, position)` (`f2_events/events.py`) holds one incremental reducer per match (LRU, 32 matches, one lock per match). It advances from the last detected position, or rebuilds from 0 after a seek back, and yields the state at the cursor plus every event detected up to it. Detection is prefix-deterministic, so a skipped interval never loses a factual event.
3. **F1 context.** `resolve(prefs, tl, st)` (`f1_tracking/tracking.py`) validates the follows against the revealed roster only. It returns a frozen `UserContext` with the tracked players and their status, the followed teams, unmatched follows, watchlist expiry and `relevance(player_ids, team_ids, team_level)` (direct, indirect, general or low).
4. **Snapshots.** `snapshot(st, tl, tracked)` (`f5_feed/feed.py`) for the cursor; a second one at `last_seen` (via `shared.cricket.state.replay`) when a catch-up baseline is earlier than the cursor.
5. **F2 decisions.** Situations are detected inside the `EventLog` pass (M6, KI-037), not from F3 candidates: each situation has a stable id and a lifecycle (new, changed, ended) with band materiality and a cooldown in legal balls. `decide_all(events, ctx, fmt)` adds user relevance and the notify decision in position order: Silent never notifies, an explicit event alert overrides the mode, otherwise the Minimal, Balanced or Detailed rule applies, and a per-type cooldown suppresses repeated routine or notable alerts (never important or critical ones, never tracked players). "Ended" records are never notified. Match significance is the same for every persona.
6. **Notifications.** When `since` is given, `notifications(decided, since, position)` groups notified events in `(since, position]` by delivery; more than 3 groups in one interval become one consolidated notification that always lists every important or critical item.
7. **F5 feed.** `build_feed(...)`:
   - `score(candidate, ctx, position, last_seen)` computes S = 0.35U + 0.25M + 0.20C + 0.15E + 0.05N with reasons;
   - candidates are grouped (`group_key`: one situation group per innings, one group per player, matchups by lifecycle group); the best member leads, the others become `related`;
   - layout: overview, 1 primary, up to 3 supporting, background (up to 8), hidden count; `_gate` keeps insufficient evidence out of prominent slots unless significance is high; critical items lead;
   - `_card` presents the same facts, limitations and evidence values at every depth (the glance wording needs the values, D-067); depth only changes the takeaway, explanation and uncertainty detail;
   - the catch-up is passed in from F6 (below); `build_feed` only places it in the response.
8. **Output:** `app.schemas.FeedResponse` (about 12–22 KB, against about 60 KB for the full M4 intelligence response) with `stats.generation_ms`.

**Other F1 routes:** `GET /api/personas/presets` returns `PRESETS` (Aarav, Rajesh, Neha, Neutral: preference inputs only) with display names; `POST /api/personas/recommendations` calls `recommend(db, prefs)`, which finds replay-ready matches by actual participants (inferred XI minus replacements) and names the follows it cannot match.

**Why these files (M5):** one file per approved module (F1, F2, F5), each holding validation, context, analysis and output construction for that module in processing order. Event detection and notification decisions stay together in `events.py` because notifications are built only from detected events; ranking, grouping, layout and catch-up stay together in `feed.py` because they share the scoring and snapshot data. No helper, manager or utils files were added.

## M6 grounded AI and summaries (shared/ai, F5, F6, F1)

**Principle:** AI only selects and words facts that deterministic code produced. It never computes a number, and the frontend renders fact tiles from the analytical output. Every AI path has a deterministic fallback; a provider failure never breaks the feed.

**Shared provider** (`shared/ai/provider.py`). `AIProvider.generate(GenerationRequest)`:
1. unavailable (disabled or no key): returns status `unavailable` with no network call;
2. cache lookup by `sha256(task, prompt version, provider, model, cache_key)`: hit gives source `ai_cached` (or `mock_cached`);
3. in-flight de-duplication: an identical request waits for the first one;
4. concurrency slot (`AI_MAX_CONCURRENCY`); no slot within `AI_SLOT_WAIT_SECONDS` gives `busy`;
5. transport call (Gemini `generateContent`, JSON schema output, timeout); retryable errors (timeout, 429, 5xx) retried up to `AI_MAX_RETRIES` with backoff; authentication and bad-request errors are not retried;
6. schema check, then the caller's `validate` (grounding); on failure, one regeneration with the errors as feedback; a second failure gives `invalid_output`;
7. a valid result is cached (bounded LRU) with metadata (latency, attempts, tokens, model).

M9.1 order (supersedes the list above where they differ): memory cache, then the persistent store and the prepared artifact (`shared/ai/store.py`; every record is re-validated against task, prompt version, provider, model, dataset build, source `ai`, the schema and the caller's grounding check), then `generation()` (unavailable when disabled, unconfigured or when the state file is not persistent), the input-size bound, in-flight de-duplication, the concurrency slot, and before each attempt (retries and regenerations included) an atomic `Budget.reserve`; `settle` swaps the estimate for reported usage. A denied reservation gives `budget_exhausted` and the deterministic fallback. Only genuine `ai` results are written to the store; mock output never is. `explain()` asks `provider.may_answer` so stored answers are served while generation is off.
M6-V: before validation, an overlong string is cut back to its last whole sentence within `maxLength` (`_fit`; Gemini does not enforce `maxLength`); a successful regeneration keeps the first rejection reasons in `meta.rejected`; failures are counted by kind (`failure_kinds`) and logged with the task and reason only.

**Grounding** (`shared/ai/grounding.py`): `check()` rejects numbers absent from the package (allowing rounding and percentage forms), unknown evidence ids, match players not in the package, pitch, weather, prediction, probability and causal language, references to later outcomes before the result, and limited evidence without cautious wording.

**F5 explanations** (`features/flow.explain_cards` -> `f5_feed/explanation.explain`), `POST /api/replay/{id}/explanations`:
1. resolve the requested card ids among the candidates at the position (a stale id gives a `stale` fallback);
2. eligibility: no usable evidence (factual or insufficient card) or no provider gives the deterministic text, with no model call;
3. `anchor()` (M6-V): for routine per-over revisions (chase, checkpoint, first-innings outlook, progression, current batting) walk the group's revisions from the trigger trace and keep the earlier anchor until a wicket, phase change, innings change or 12 (T20) / 30 (ODI) legal balls; other cards anchor at their own trigger. The candidate and its complementary cards are regenerated as at the anchor position, so the explanation holds no later facts and is shared by every revision with that anchor;
4. `package()`: fan focus, match context at the anchor (batting and bowling team names included), card facts, eligible evidence per metric (`candidates.ai_evidence`: values, sample, scope, uncertainty, numerator and denominator; withheld values never included) and up to 2 complementary cards of the same group at the anchor;
5. `_generate()`: cache key from match, cutoff, anchor dedupe key, policy version, evidence, complementary ids, depth and fan focus (not the position); validation closure; fallback on any failure. `as_of` carries the anchor position, score and overs; the UI labels the text "explains the situation at <score> (<overs> ov)".

**F6 summaries** (`features/flow.summarise` and `personalise` -> `f6_summaries/summaries.py`), `POST /api/replay/{id}/summary`:
- `catch_up(...)` decides the size from the interval: `result` (completed while away), `expanded` (innings change), `contextual` (at least 12 legal balls in T20, 30 in ODI), `short` (a significant event: important or critical, direct relevance, or a tracked player), otherwise none;
- `match_so_far(...)` on a first visit after the start; `post_match(...)` only once the completion event is reached;
- `_summary` builds events by innings, score changes with interval figures separate from totals, tracked players' interval against total, required runs and rate then and now;
- `narrate(...)` asks the provider for a structured narrative over the summary and relevant evidence, validated by `grounding.check` (supplied evidence, candidate and event ids are valid references); otherwise the deterministic summary stands alone.

**F1 natural-language preferences** (`tracking.interpret`), `POST /api/personas/interpret`: the model extracts mentions and settings; names must occur in the statement; each is resolved with the catalogue search (unique match, ambiguous options or unresolved; a full name with no hit, such as "Jasprit Bumrah", is retried by surname and kept where the initials match); the result is a proposal with a change list. Nothing is saved until the user confirms in the UI. Without a provider, the endpoint says so and manual settings remain.

**Why these files:** the provider and grounding are shared by F1, F5 and F6, so they live in `shared/ai/`. Each feature keeps its own prompt, schema, package and fallback beside its logic (`explanation.py`, `summaries.py`, `tracking.interpret`). Catch-up moved from F5 to F6, its approved module.

## API layer

Every `/api` request first passes `app/protection.py` (inside CORS): token bucket per client and route class (general, heavy analytics, AI), 429 with `Retry-After`, 413 above `MAX_BODY_BYTES`, a shared concurrency bound for heavy and AI routes (503 with `Retry-After`). `X-Forwarded-For` is used only when the peer is in `TRUSTED_PROXIES`.

`app/main.py` validates the path and query parameters (`MatchId`, `Position`, `EvidenceId` and the Pydantic bodies), resolves the timeline with `get_timeline`, and calls one entry point:

| Route | Entry point |
|---|---|
| `/api/health`, `/api/ready`, `/api/dataset` | `Database` state and info |
| `/api/matches`, `/api/players`, `/api/teams` | `shared.catalogue` |
| `/api/replay/{id}`, `/state`, `/step`, `/seek` | `ReplayService` |
| `/api/history/metrics`, `/query`, `/evidence/{id}`, `/evidence/{id}/sources` | `HistoryService` |
| `/api/replay/{id}/context`, `/analysis` | `matching.build_context`, `HistoryService.analyse` |
| `/api/replay/{id}/intelligence[/match\|/players\|/matchups]` | `IntelligenceService.generate`, `select` |
| `POST /api/replay/{id}/feed` | `features.flow.personalise` |
| `POST /api/replay/{id}/events` | `features.flow.persona_events` |
| `GET /api/personas/presets`, `POST /api/personas/recommendations` | `f1_tracking.PRESETS`, `recommend` |
| `GET /api/replay/{id}/participants` | `f1_tracking.participants` (revealed players only) |
| `POST /api/replay/{id}/explanations` | `features.flow.explain_cards` |
| `POST /api/replay/{id}/summary` | `features.flow.summarise` |
| `POST /api/personas/interpret` | `f1_tracking.interpret` |
| `GET /api/ai/status` | `AIProvider.status` (no key or secret is returned) |

## Frontend consumption (M7–M8, redesigned M7–M8-R)

Routes: `/` is the whole showcase; `/start` and `/experience` redirect to its `#fans` and `#simulation` anchors. The fan app and the evaluator showcase are one app: the showcase wraps the same `features/` components, and every phone (single, two fans, score app comparison) renders the same `Companion`.

1. **Workspace state.** `showcase/store.ts` (`useWorkspace`) holds the match, cursor, playback, stop-at target, active and comparison personas, view mode, guide step and Behind toggle, plus the latest replay state, feeds and explanations (not persisted, read by Behind). Persona preferences and per-match history stay in `features/f1_tracking/personas.ts` (`usePersonas`). Selecting a fan card only sets `active`.
2. **Replay.** `showcase/replay-driver.ts` (`useReplayDriver`, mounted once by `simulation.tsx`) is the only caller of `/api/replay/{id}`, `/state`, `/step` and `/seek`. It fetches state whenever the store cursor differs from the loaded state (latest wins), drives playback with a timer timed from when the previous step was sent (when the round trip is longer than the interval, one `/step?count=n` advances the events that are due, at most 12 and never past `stopAt`) and pauses at `stopAt` ("Play to Kohli's fifty"); a walkthrough's pace is `playSpeed`, so the visitor's own speed is kept. Guide checkpoints, controls and seeks only move the cursor.
3. **Feed, banner and memory.** `Companion` calls `useFeed(persona, match, position)` so a phone keeps receiving on every tab. For each response it: applies `applyFeed` (deduplication, pruning after a seek back, tray and unread bounds, catch-up); diffs the tray and passes the new notifications to `pushBanner` (F2), after `clearBanner` drops a banner about a moment beyond the cursor; updates the insight memory (`remember`); and stores the feed for Behind. `NotificationBanner` renders the newest arrival inside the phone (hidden while away or Silent), counts the rest of a burst, auto-hides, and on tap opens `NotificationCentre` with that alert expanded.
4. **Attention-aware For You.** The insight memory keeps one pinned insight per persona and match: it is replaced in place by a newer revision of the same group, retired to "Earlier insights" (at most five, each with the score at which it was last current) when its group leaves the feed, or swapped when the fan taps "New insight". A rewind drops memory from later positions. Only the pinned card is explained automatically (`useExplanations`); "More for you" rows and earlier insights open `InsightDetail`, a frozen snapshot (card, explanation, position, score) that states its moment and offers "Back to latest". AI for a non-pinned card is requested on demand and not published to Behind.
5. **Summaries.** `SummaryCard` renders the deterministic catch-up or match-so-far at once (match so far folded by default). Narration (`/summary`, `narrate: true`) is automatic only for a return from absence; the default view shows its headline and "what matters now", "Full catch-up" adds every section, players and the timeline. Refresh asks for a new deterministic match-so-far (`narrate: false`). `PostMatchReport` loads on demand after the result.
6. **Other tabs.** Matches uses `showcase/catalogue.tsx`. Following and Profile use the F1 components; a player opens `PlayerDetail`. Detail views open as in-app screens over the shell (`ScreenContext` in `shared/ui.tsx`), so they stay inside the phone.
7. **Views.** One fan (workspace beside the phone); Two fans (two `Companion`s, independent histories, one cursor; below 768 px `showcase/compare.tsx` shows one shared moment and both fans side by side from their own feeds); Score app vs CreaseIQ (`ConventionalScoreboard` inside its own phone beside the fan's app); Simulated stream (`showcase/stream.tsx`, the default view: live overlays for the active fan over an illustrative field, no video). Two-phone views mark each screen `.phone-compact`, which `LiveScore` uses to show only score lines and the chase. Behind (`showcase/behind.tsx`) is a page section rendered only when opened.
8. **Hidden views do not request.** Tabs mount only when selected, sheets render children only while open, Behind mounts only when expanded.
9. **Evidence.** "Evidence" in an insight detail lists the card's evidence; "Full record and source matches" opens `EvidenceDetail` and `Sources`; `withRecovery` replays the typed `recovery` query if the cache evicted the record.
10. All API calls and types live in `lib/api.ts`. The frontend computes no statistics; it only formats overs and ball labels.

## End-to-end trace: replay event to intelligence candidate

This trace is the actual output for IPL match 1473458 at position 40 (event `i1-b20-stage`, innings 1, over 4).

1. The browser calls `GET /api/replay/1473458/intelligence?position=40`.
2. `get_timeline` returns the cached `Timeline`, and `checked` accepts position 40.
3. `IntelligenceService.generate`: the cache misses, so it calls `trace(tl, 40)`.
4. In `trace`, event `i1-b20-stage` is a `stage` event. It confirms V Kohli (`ba607b88`) on strike to JJ Bumrah (`462411b3`), and adds `(1, ba607b88, 462411b3)` to `encounters`.
5. `observe`, then `_players`, emits group `inn1:matchup:ba607b88:462411b3`:
   - category `player.matchup`;
   - context key `('early',)`;
   - trigger "new batter-bowler encounter";
   - trigger position 40, revision 1.
6. `BUILDERS["player.matchup"]` is `features.f4_player.matchup.b_matchup(env, group)`:
   - The ladder `env.ladder("matchup", {"batter", "bowler"}, venue=False)` has 3 candidates.
   - `candidates.compare` calls `HistoryService.compare("matchup", ladder)`.
   - "All IPL" is selected, with era and opposition relaxed:
     - evidence `ev_10ea011a9dec85424bf407c0`;
     - 95 balls over 16 matches, Standard;
     - dates 2013-04-04 to 2024-04-11, before the cutoff 2025-04-07.
   - The pooled IPL + T20I candidate is added as separately labelled supporting evidence.
   - This match's facts come from `env.delivered(1)`.
7. `candidates.make` returns candidate `ic_65e5eae8cfbb35d49a51`:
   - quality `standard`;
   - dedupe key `inn1:matchup:ba607b88:462411b3#1`;
   - signal `new_encounter`;
   - headline: "V Kohli v JJ Bumrah: 140 runs off 95 balls, 5 dismissals, strike rate 147.37, dot balls 37.9%, 15 fours and 5 sixes."
8. The response has 13 candidates and needed 37 evidence queries (cold cache). In the frontend, the candidate reaches fans through the F5 feed (`features/f5_feed/for-you.tsx`) and the player sheet (`features/f4_player/player-detail.tsx`), and evaluators see it in Behind the Intelligence (`showcase/behind.tsx`). "Full record and source matches" opens the evidence and its source matches.
