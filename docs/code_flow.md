# Code flow

How the repository is organised and how a request moves through it. Names below are the actual modules and functions. Update this file after any meaningful implementation change (`.claude/rules/code-organization.md`).

**Implemented:** F0 data foundation (M1); shared match state and replay (M2); shared historical evidence (M3); F3 match intelligence and F4 player intelligence (M4); F1 tracking and preferences, F2 events and notifications, F5 personalised feed ranking, grouping and catch-up (M5).

**Not yet implemented:**
- grounded AI wording and F6 summaries (M6);
- the fan-facing interface (M7), the evaluator showcase (M8) and final validation (M9).

No folders exist for the features that are not built yet.

## Repository tree

```text
backend/
  app/                    HTTP layer only
    main.py               create_app(): routes, input validation, dependency wiring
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
  features/               product features built on the shared foundations
    flow.py               IntelligenceService.generate(): entry point for F3 + F4
    triggers.py           trace(): trigger detection and lifecycle from one reducer pass
    candidates.py         candidate contract: Env, make(), evidence references, phase benchmarks
    policy.py             F3/F4 configuration (INTEL_POLICY_VERSION)
    f3_match/
      match.py            F3 match intelligence builders
    f4_player/
      roles.py            historical role derivation
      batting.py          entry, phase and current-innings batting intelligence
      bowling.py          opening over, spell, phase and pressure bowling intelligence
      matchup.py          automatic batter v bowler matchups
    f1_tracking/
      tracking.py         F1: Preferences contract, presets, resolve() -> UserContext, player status, recommend()
    f2_events/
      events.py           F2: EventLog (incremental event detection), decide(), notifications(), situations()
    f5_feed/
      feed.py             F5: score() (I7 ranking S), grouping, layout, depth, build_feed(), catch_up()
  tests/                  pytest suites (engine, normalise, API, replay API, history, intelligence)
  dataset.lock.json       pinned Cricsheet archives (committed)

frontend/src/
  app/                    Next.js routing and the development console
    layout.tsx, page.tsx  framework files; page renders DevConsole
    dev-console.tsx       M1 development console: dataset, catalogue, match picker
    replay.tsx            replay viewer; hosts the intelligence panel and the evidence explorer
  features/
    intelligence/
      intelligence-panel.tsx   F3 + F4 candidates, updating automatically with the replay
    f1_tracking/
      personas.ts         persona store (Zustand, sessionStorage): preferences and per-persona, per-match history
      preferences-editor.tsx   follows, watchlist, interests, depth, alerts, event alerts, recommendations
    f2_events/
      notifications.tsx   in-app notification tray for one persona
    f5_feed/
      feed-panel.tsx      personalised feed, persona compare, step away / catch-up
  shared/
    evidence-explorer.tsx M3 evidence explorer, plus the shared TierBadge, Sources and withRecovery
    use-latest.ts         non-starving latest-wins request hook (feed and intelligence panels)
  lib/
    api.ts                typed API client and response types

research/p2/              P2 exploratory scripts (unchanged, standalone)
data/                     git-ignored: raw/<snapshot>/ and builds/<build_version>/
```

### Dependency direction

`app` depends on `features`, `shared` and `f0_data`. `features` depends on `shared`. Among the features, only `features/flow.py` imports `f1_tracking`, `f2_events` and `f5_feed`; those three do not import each other or `flow.py` (F2 and F5 receive the F1 `UserContext` as an argument), so there is no cycle. `shared` depends on `f0_data` only for the build-version and lock helpers used by `db.py`. `f0_data` depends on `shared.cricket.conventions` for the dismissal allowlist. There are no cycles.

In the frontend, `app` depends on `features`, `shared` and `lib`; `features` depends on `shared` and `lib`.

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
5. **F2 decisions.** `situations(candidates, since, position)` turns F3 situation candidates triggered in the window into events. `decide(event, ctx)` adds user relevance and the notify decision: Silent never notifies, an explicit event alert overrides the mode, otherwise the Minimal, Balanced or Detailed rule applies. Match significance (routine, notable, important, critical) is the same for every persona.
6. **Notifications.** When `since` is given, `notifications(decided, since, position)` groups notified events in `(since, position]` by delivery; more than 3 groups in one interval become one consolidated notification that always lists every important or critical item.
7. **F5 feed.** `build_feed(...)`:
   - `score(candidate, ctx, position, last_seen)` computes S = 0.35U + 0.25M + 0.20C + 0.15E + 0.05N with reasons;
   - candidates are grouped (`_group_key`: one situation group per innings, one group per player, matchups by lifecycle group); the best member leads, the others become `related`;
   - layout: overview, 1 primary, up to 3 supporting, background (up to 8), hidden count; `_gate` keeps insufficient evidence out of prominent slots unless significance is high; critical items lead;
   - `_card` presents the same facts and limitations at every depth; depth only changes the takeaway, explanation and evidence detail;
   - `catch_up(...)` covers `(last_seen, position]` when at least 24 positions were missed: events by innings, score changes, tracked players' interval figures against their totals.
8. **Output:** `app.schemas.FeedResponse` (about 12–22 KB, against about 60 KB for the full M4 intelligence response) with `stats.generation_ms`.

**Other F1 routes:** `GET /api/personas/presets` returns `PRESETS` (Aarav, Rajesh, Neha, Neutral: preference inputs only) with display names; `POST /api/personas/recommendations` calls `recommend(db, prefs)`, which finds replay-ready matches by actual participants (inferred XI minus replacements) and names the follows it cannot match.

**Why these files:** one file per approved module (F1, F2, F5), each holding validation, context, analysis and output construction for that module in processing order. Event detection and notification decisions stay together in `events.py` because notifications are built only from detected events; ranking, grouping, layout and catch-up stay together in `feed.py` because they share the scoring and snapshot data. No helper, manager or utils files were added.

## API layer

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

## Frontend consumption

1. `app/page.tsx` renders `DevConsole`.
2. `DevConsole` (`app/dev-console.tsx`) loads `/api/ready`, `/api/dataset` and the catalogue, and opens `ReplayPanel`.
3. `ReplayPanel` (`app/replay.tsx`) holds the position, calls `/api/replay/{id}/state|step|seek`, and renders the scoreboard. It passes `matchId` and `position` to three panels:
   - `FeedPanel` (`features/f5_feed/feed-panel.tsx`) seeds presets from `/api/personas/presets` into the persona store (`features/f1_tracking/personas.ts`, sessionStorage). Each persona column builds its body with `requestBody(history, prefs, position)`, posts `/api/replay/{id}/feed`, and passes the response to `applyFeed`, which deduplicates notifications by event id, prunes them after a seek back, bounds the tray (30) and delivered ids (400), and keeps the catch-up. Two columns compare personas on the same facts. "Step away" freezes the viewed baseline; "Come back" requests the catch-up;
   - `IntelligencePanel` (`features/intelligence/intelligence-panel.tsx`) requests `/api/replay/{id}/intelligence`;
   - `EvidenceExplorer` (`shared/evidence-explorer.tsx`) calls `/api/replay/{id}/analysis`.
   The feed and intelligence panels use `useLatest` (`shared/use-latest.ts`): a new position never aborts the request in flight, and when it finishes one request is sent for the newest position. Fast playback therefore updates at the backend's pace instead of starving (the M4 debounce plus abort could cancel every request during 10× playback).
4. The panels use `Sources`, which pages `/api/history/evidence/{id}/sources`. When the cached evidence has been evicted, `withRecovery` replays the `recovery` query first.
5. All API calls and types live in `lib/api.ts`. The frontend computes no statistics.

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
8. The response has 13 candidates and needed 37 evidence queries (cold cache). The frontend `IntelligencePanel` shows it under "Matchups". Its "inspect" link opens the evidence and its source matches.
