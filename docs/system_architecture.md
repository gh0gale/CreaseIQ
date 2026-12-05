# System Architecture and Technology — P5

Status: approved on 3 December 2026 (D-039). The **Deviations** section below records what changed during M1.

## Shape

The system is a **modular monolith**: one backend API, one frontend, and separate logical intelligence components (I1–I8) inside the backend. It has:
- no microservices or message broker;
- no production authentication;
- no external vector database.

```
Browser (Next.js app)
  │  persona and replay session state live in the browser (Zustand, sessionStorage; implemented M5)
  │  HTTPS, JSON, typed contracts
  ▼
FastAPI backend (Python)
  ├─ app/              HTTP layer: thin routes (main.py) and typed API contracts (schemas.py)
  ├─ f0_data/         F0 data foundation: acquire → normalise → build (offline, CLI)
  ├─ shared/          db.py, catalogue.py; cricket/ (I1–I2 rules, state reducer, replay); history/ (I3–I4 evidence)
  └─ features/        flow.py, triggers.py, candidates.py, policy.py; f3_match/ (I5); f4_player/ (I6); later f5_feed/ (I7), ai (I8)
  │  read-only
  ▼
data/builds/<build_version>/cricket.duckdb  (built from the Parquet files in the same directory)
```

## Boundaries

- **Temporal boundaries are enforced by the backend.** Replay cursors and historical cutoffs are applied server-side (M2/M3). The browser never receives future deliveries or outcomes.
  - The public catalogue exposes no outcome data.
  - `match_outcomes` and the delivery tables are never read by the catalogue routes.
- **The runtime is read-only.** The API opens DuckDB with `read_only=True`. All writes happen offline in the build, so nothing depends on persistent runtime writes. This suits an ephemeral filesystem.
- **Data is versioned.** Each `build_version` equals `<snapshot_id>.s<schema_version>`. The build is idempotent:
  - an existing build is kept unless `--force` is given;
  - a new build is assembled in a temporary directory and then renamed into place.
- **Normalised facts and derived observations are kept separate.** M1 stores only normalised source facts. Derived analytical observations, such as per-innings checkpoints, are added from M2 as separate tables or views. They are computed on demand, not precomputed for every combination.
- **The AI adapter is provider-independent.** It arrives in M6 and keeps the provider behind an interface. No secrets are kept in code or documentation.

## Replay and derived data (M2, concrete)

- **Event timeline.** Each replay-eligible match is a fixed event sequence with stable ids: `start`, `i{n}-start`, `i{n}-b{seq}-stage` (participants confirmed), `i{n}-b{seq}` (result), `i{n}-end`, `end` (outcome). A position is an index into that sequence.
- **Stateless replay.** The server keeps no sessions. Each request replays events 0..position through one reducer (`shared/cricket/state.py`), so sequential play, seeking, stepping back and restarting give identical states. Per-match source data is loaded once and kept in a small LRU cache (64 matches). The browser holds the position and controls playback timing.
- **Temporal boundary.** The reducer reads only events up to the position; `match_outcomes` is read only by the final `end` event. The full match record is never sent to the browser.
- **Derived tables** (`f0_data/derive.sql`, built offline into the same DuckDB): `delivery_context` (before-delivery context and classification flags), `over_summaries` (over-level observations and end-of-over checkpoints), `batting_innings` (with batting-entry context), `bowling_innings`, `phase_aggregates`, `player_appearances` (inferred starters and recorded substitutes). Super overs are excluded. Measured: 2.5 s to derive; schema version 2 build is 182 MB on disk (DuckDB 165 MB; `delivery_context` ≈ 50 MB, the other derived tables ≈ 10 MB).
- **Two implementations, one definition.** The Python engine (replay) and the SQL (bulk observations) implement the same conventions; `python -m shared.cricket.consistency` compares them across all matches.

## Historical analytical engine (M3, concrete)

The engine lives in `backend/shared/history/`. It runs DuckDB queries over the derived tables.

| Module | Role |
|---|---|
| `policy.py` | Versioned thresholds, bands, eras, Full Member dates and data-quality exclusions |
| `scope.py` | The single `hm` CTE of eligible historical matches. It applies the cutoff (`end_date < replay start date`), the format, the competition, the exclusion of the replay match, the per-metric data-quality exclusions, and the optional venue, era and opposition-class filters. Pooling ODI with T20 raises an error |
| `metrics.py` | The metric registry: observation SQL, summed fields and validated parameters |
| `evaluate.py` | Per-competition and combined aggregates in one `GROUPING SETS` query; reliability tiers; Wilson intervals; distributions; the evidence record; paginated source matches |
| `matching.py` | Builds the typed context from the backend replay state; defines the per-analysis candidate ladders; applies the deterministic selection |
| `service.py` | The bounded in-process LRU evidence cache (2,048 entries); evidence lookup by id; player-name resolution |

**Rules:**
- All SQL is parameterised with named parameters. There is no user SQL, and user text never reaches the SQL text.
- `match_outcomes` is read only for historical matches that are strictly before the cutoff.
- The evidence id is a hash of: the dataset version, the metric id and version, the policy version, the scope (cutoff, replay match, competitions, filters and exclusions) and the parameters. A change to any of them changes the id, and the cache is keyed by that id. There is no Redis.
- **Schema version 3:** `delivery_context.team_dot` was added, and dismissal kinds are classified by explicit allowlist.

**Measured (local, warm OS cache):**

| Measure | Value |
|---|---|
| Single evidence query | 11–50 ms |
| Full replay-position analysis (8–10 analyses, 14–35 candidates), new position | median 351 ms, p90 415 ms, max 474 ms |
| Same analysis, cached | 4–7 ms |
| Evidence entry | about 2.4 KB serialised |
| Process memory after 22 analyses (519 cached entries) | 251 MB (peak 301 MB), of which 95 MB is after startup |
| New storage | none (the build is unchanged in size at 181.6 MB) |

## Contextual match and player intelligence (M4, concrete)

The intelligence layer lives in `backend/features/` and reads history only through `HistoryService.compare()` /
`evidence()` (no SQL of its own).

| Module | Role |
|---|---|
| `policy.py` | Per-format windows and thresholds, chase classification bands, role rules (INTEL_POLICY_VERSION) |
| `triggers.py` | One reducer pass to the requested position. After each event, `observe` lists the groups the revealed state supports with a coarse context key; groups appear, get revisions when the key changes, and end. Pure function of (timeline, position), so seek and sequential play agree and seeking back drops later groups |
| `candidates.py` | Shared candidate contract (`Env`, `make`), selected-evidence references (values withheld unless usable) and phase benchmarks |
| `f3_match/match.py`, `f4_player/{roles,batting,bowling,matchup}.py` | Candidate builders: I5 match intelligence and I6 player intelligence, with deterministic text |
| `flow.py` | Entry point `IntelligenceService.generate`: builds active candidates, lifecycle list and stats; bounded (match, position) response cache (256) |

Evidence ids are keyed by analytical context, not position, so routine deliveries reuse cached evidence. Candidate ids
hash (match, group, revision, context key, policy version, dataset version), which deduplicates repeated requests.

**Measured (local, full sequential playback of 8 matches, 5,154 positions, one process):**

| Measure | Value |
|---|---|
| Routine positions (no new evidence query, 78%) | median 12.5 ms, p90 34 ms |
| Significant positions (≥1 query) | median 177 ms, p90 340 ms, max 0.9 s; median 5 queries, max 53 (first position of an innings) |
| Same position again (response cache) | < 0.01 ms; with only the evidence cache warm 12 ms |
| Full T20 match playback (≈500 positions) | 21–35 s of server time in total; ODI ≈ 1,100–1,200 positions in 47–56 s |
| Response size | median 57–62 KB, max 84 KB |
| Process memory after the 8 playbacks | 383 MB (peak 454 MB) |

## Technology (versions locked)

| Layer | Choice | Locked version | Lock file |
|---|---|---|---|
| Runtime | Python | 3.14 (`requires-python >=3.14`) | `backend/pyproject.toml` |
| Package manager | uv | 0.11.19 (tool) | `backend/uv.lock` |
| API | FastAPI / Starlette / Pydantic | 0.165.1 / 1.10.0 / 2.14.4 | `backend/uv.lock` |
| Server | Uvicorn | 0.55.0 | `backend/uv.lock` |
| Analytical store | DuckDB (reading and writing Parquet) | 2.0.1 | `backend/uv.lock` |
| Tests and lint | Pytest 9.2.0, Ruff 0.17.6, httpx (TestClient) | — | `backend/uv.lock` |
| Frontend | Next.js / React / TypeScript | 16.5.0 / 19.3.1 / 5.x | `frontend/package-lock.json` |
| Styling | Tailwind CSS | 4.3.3 | `frontend/package-lock.json` |
| Client state | Zustand (sessionStorage persistence) | see lock | `frontend/package-lock.json` |
| Icons | lucide-react (added M7–M8) | see lock | `frontend/package-lock.json` |
| Node | Node.js 24.16, npm 11.13 | — | — |

### Approved but deferred

These are not installed yet. Each will be added in the milestone that first needs it, to avoid installing dependencies early:

| Dependency | Milestone that first needs it |
|---|---|
| shadcn/ui | Not adopted in M7–M8: the few controls needed are plain Tailwind components in `frontend/src/shared/ui.tsx` |
| Recharts | Not adopted in M7–M8: the three charts are small SVG/div components; no decorative charts |
| Playwright | M9 (M7–M8 browser checks used a scripted headless Chrome over CDP, not committed) |

## Deviations from the proposed stack

| Item | Deviation | Reason |
|---|---|---|
| Polars | Not used (approved, P-026 closed) | `polars` 2.2.0 hung on import on this Windows/Python 3.14 machine (it blocked for minutes). DuckDB alone handles NDJSON-to-Parquet conversion and every query. "Polars where useful" can be revisited if a later need arises. |
| `.venv` launchers | Run as `python -m pytest` and `python -m uvicorn` | Windows Application Control blocks the `.venv\Scripts\*.exe` launchers on this machine. |
| shadcn/ui, Recharts | Not installed (D-051) | Lucide and Zustand are installed; the prompt allowed shadcn and Recharts only where useful, and nothing needed them. |

## Deployment (conditional)

- **Candidates:** Vercel for the frontend, and Render or an equivalent service for the backend. The final choice depends on the measured dataset size, resources and budget.
- **Measured in M1:**
  - the build directory is 126 MB (the DuckDB file is 112 MB including primary-key indexes; Parquet is 9.3 MB);
  - a clean build takes about 28 s;
  - API queries take 2–35 ms locally.
- **Deployment options:** ship the prebuilt read-only DuckDB file with the backend image, or rebuild it from Parquet at deploy time. Either way, no runtime writes are needed.
- **M9.2 decision (P-013, D-058):** completely free hosting: Vercel Hobby (frontend), Render Free (backend: Docker, 0.1 CPU, 512 MB, one instance, no disk, spins down when idle), the dataset archive as a free versioned GitHub Release asset in a separate public data repository, and public AI in cache-only mode (no key, `AI_ENABLED=false`, the 12 prepared genuine records plus verified deterministic text). The dataset is installed and checksum-verified during the Docker build (`tools.package_dataset install`). At 0.1 CPU the container is ready about 17 s after start; Render adds about a minute when waking. Deployed 2026-12-05 (D-059 to D-061): playback paced from step send time with batched due events, single-flight intelligence and a background warm-up of the walkthrough match (`WARM_REPLAY`); the API root redirects to the app; `/api/health` (GET, HEAD) is the external uptime-monitor target (UptimeRobot Free, owner-configured) and `/api/ready` the host's readiness check.
- **M9.1 preparation (approved; superseded for hosting by M9.2):**
  - prepared configuration: Vercel for the frontend, one Render Docker web service for the backend (`render.yaml`, `backend/Dockerfile`) with a 1 GB disk at `/state` for the AI ledger and cache; nothing is provisioned;
  - the DuckDB build (172 MB) is packaged as `dist/cricsheet-2026-12-03.s3.zip` (40 MB) and verified by checksum at container start (`tools.package_dataset verify`, `dataset.artifact.json`);
  - measured in Docker at 512 MB / 1 CPU: 64 MiB at start, 320 MiB peak under a mixed load of 2,922 requests with no errors, p95 1.6 s;
  - the API is single-instance by design: the daily AI budget (SQLite), the persistent cache and the rate limiter (`app/protection.py`) live on that instance;
  - without persistent storage, dynamic AI generation is disabled and the prepared narration (`ai_prepared.json`) plus verified fallbacks are served;
  - procedures: [deployment_runbook.md](deployment_runbook.md).

## M6 grounded AI and summaries (implemented)

- **Backend:** `shared/ai/provider.py` (configuration from the environment, Gemini REST transport over the standard library, cache, de-duplication, concurrency, retries, fallback status) and `shared/ai/grounding.py`; `features/f5_feed/explanation.py`; `features/f6_summaries/summaries.py`; `features/f1_tracking/tracking.interpret`. One `AIProvider` instance lives on `app.state.ai`. No new Python or npm dependency was added.
- **Routes:** `POST /api/replay/{id}/explanations`, `POST /api/replay/{id}/summary`, `POST /api/personas/interpret`, `GET /api/replay/{id}/participants`, `GET /api/ai/status` (never returns the key).
- **Secrets:** `GEMINI_API_KEY` is read only by the backend, from the environment or the git-ignored `backend/.env`. The frontend talks only to the backend.
- **Measured (local, without a key; mocked transport where stated):** feed first request 0.8–1.4 s cold, 6–8 ms for a second persona; explanations without a provider 5–10 ms (no model call); explanations with the mock transport 0.2–1.9 s uncached (dominated by regenerating the candidate at the trigger position) and reused across positions within a revision; across positions 40–159 of IPL 1473458 the mock received 33 calls for 25 distinct visible card sets; summaries 4–65 ms; Python traced memory 22 MB for the run. Genuine provider latency and token use are not measured (no key).

## M6-V genuine AI verification

- **Provider verified:** Gemini `generateContent`, model `gemini-3.5-flash-lite`, header authentication (`x-goog-api-key`), structured JSON output, through the application routes. Model latency 1.1–7.2 s per call (median about 2.3 s); 220–4,943 input and 124–651 output tokens per call. Local preparation before the call: under 10 ms when cached, 0.27–0.55 s after a seek (candidate regeneration at the anchor position).
- **Request volume:** primary card only plus anchored revisions: 11 mocked calls for positions 40–159 of IPL 1473458 (33 in M6), 11 for positions 300–419 (34).
- **Existing limits:** key backend-only; concurrency 2 with a 2 s slot wait; 12 s timeout; at most 1 retry and 1 regeneration; in-process cache of 512 results; at most 4 cards per explanation request.
- **Before public deployment (KI-043, before M9 closes):** per-client rate limits on the AI routes, a daily request or token budget and a spend alert.

## M5 personalisation (implemented)

- **Backend:** `features/f1_tracking/tracking.py`, `features/f2_events/events.py`, `features/f5_feed/feed.py`, orchestrated by `features.flow.personalise`. Candidate generation stays shared and cached (`IntelligenceService`); personalisation runs per request and keeps no persona state. New routes: `POST /api/replay/{id}/feed`, `POST /api/replay/{id}/events`, `GET /api/personas/presets`, `POST /api/personas/recommendations`. Details: `docs/code_flow.md`.
- **Bounded memory:** intelligence responses 256 (LRU), event logs 32 matches (LRU, per-match lock), evidence 2,048, timelines 64; browser tray 30 notifications and 400 delivered ids per persona and match.
- **Measured (local, one process):** full sequential playback of IPL 1473458 (512 positions) and ODI 1466426 (1,198 positions) for two personas each: feed median 5–6 ms, p95 166–422 ms, max 1.3 s (cold generation at significant positions); responses median 14–16 KB, max 21 KB; process memory 97 MB at start, 393 MB after both matches.

## M7–M8 product interface (implemented, awaiting review)

- **One app, two layers.** `frontend/src/features/` holds the fan companion by module (F1–F6); `frontend/src/showcase/` wraps it with the evaluator workspace, guide, comparisons, absence controls and Behind the Intelligence. Routes: `/`, `/start`, `/experience` (all statically prerendered).
- **State.** Workspace store (`showcase/store.ts`: match, cursor, playback, personas, mode, guide) is separate from the persona store (`features/f1_tracking/personas.ts`: preferences and per-persona, per-match history). Both persist to sessionStorage only. Replay requests have a single owner (`showcase/replay-driver.ts`) with latest-wins handling; feed, explanation and narration requests use `useLatest`.
- **No hidden-view requests.** Tabs mount only when selected and sheets render content only while open.
- **Backend changes in this cycle:** grounding gained an over-hedge check and an interpretive-descriptor check (`shared/ai/grounding.py`); prompts moved to `f5.explain.3` and `f6.summary.5`; AI evidence packages include the subject; match-so-far required rates are rounded to two decimals. API URLs and response shapes are unchanged.
- **AI calls from the interface:** the primary card is explained automatically (cached by card revision, depth and preferences); supporting cards, match-so-far and post-match narration are on demand; catch-up narration is automatic on return. No eager multi-persona generation: Two fans explains each visible primary card only.
