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

## Current deployed architecture (M9.3 summary, as implemented)

This section summarises the system that runs today at https://creaseiq-live.vercel.app. The detailed sections above remain authoritative. Nothing in this section is proposed work.

```mermaid
flowchart LR
  subgraph OFF["Offline build (CLI, f0_data)"]
    CS["Cricsheet pinned snapshot<br/>cricsheet-2026-12-03"] --> NB["acquire · normalise · build"]
    NB --> DB[("DuckDB + Parquet<br/>build cricsheet-2026-12-03.s3")]
  end
  subgraph API["FastAPI modular monolith · Render Free · one instance, read-only data"]
    RE["Replay engine<br/>match state at the cursor"]
    TR["Triggers<br/>groups and lifecycle"]
    HI["History<br/>cutoff-safe matching, reliability, evidence"]
    CA["F3 match and F4 player<br/>intelligence candidates"]
    PF["F1 follows and preferences"]
    EV["F2 events and notifications"]
    FE["F5 relevance, ranking, grouping"]
    CU["F6 catch-up and summaries"]
    AI["Grounded AI<br/>prepared cache, then provider (local only), then grounding check"]
    FB["Deterministic fallback text"]
  end
  DB --> RE
  DB --> HI
  RE --> TR --> CA
  HI --> CA
  CA --> FE
  PF --> EV
  PF --> FE
  RE --> EV --> FE
  EV --> CU
  FE --> CU
  FE --> AI
  CU --> AI
  AI -. "no compatible text or check fails" .-> FB
  API <-->|"HTTPS JSON"| WEB["Next.js static site · Vercel Hobby<br/>persona and replay state in the browser session"]
```

How to read it:
- **Shared match work.** The replay engine, triggers, historical evidence and F3/F4 candidates are computed once per match position and cached. They do not depend on the fan.
- **Per-fan work.** F1 preferences decide relevance. F2 turns events into that fan's notifications. F5 ranks and groups the candidates into that fan's feed. F6 builds the catch-up from the interval between the fan's last-seen position and the current one.
- **AI.** AI only words what the engine already decided and computed. Every number comes from the deterministic layers.
- **Public deployment.** Dynamic generation is off and no provider key is set. The 12 prepared genuine Gemini records are served where their inputs match. Everything else shows deterministic text, labelled as such.
- **Hosting.** Vercel Hobby serves the static frontend. Render Free runs the API in Docker (0.1 CPU, 512 MB, one worker, no disk). The dataset installs from a versioned GitHub Release asset with a pinned SHA-256. UptimeRobot Free polls `/api/health` (monitor created by the owner). Hosting cost is zero.

Deliberate prototype decisions:

| Decision | Why |
|---|---|
| Historical replay instead of a live feed | Licensed live data is unavailable and costly. Replay exercises the same engine with real recorded events and makes demonstrations repeatable. |
| DuckDB over Parquet | Embedded, read-only, columnar and fast for the aggregate queries the evidence needs. No database server to run or pay for. |
| Deterministic cricket calculations | Statistics must be reproducible and correct. LLMs do not compute or round any number (data-integrity rules). |
| Structured evidence instead of open AI answers | Each insight carries its scope, sample size, reliability tier and source matches. The AI explains this evidence and may not add to it. |
| Explicit relevance and ranking policies | Versioned, inspectable and testable. "Why am I seeing this?" can show the actual reasons. |
| Modular monolith | One team, one deployable unit and one process cache. Services can be split out later where load requires it. |
| Browser-session state | No accounts are needed to evaluate the product. Personas are preference inputs, and nothing personal is stored on the server. |
| Prepared AI narration in public | Free hosting has no persistent disk and no paid key. Genuine prepared text keeps the tour's AI real without public spend. |
| Bounded caches and request protection | Rate limits, body and concurrency bounds, and an AI budget keep one small instance stable. |

## Proposed future production architecture — not implemented in the current prototype

> Everything below is a product and engineering proposal. None of it is built, provisioned or contracted. There is no partnership or integration with Dream11, FanCode or any streaming provider. Choices depend on real traffic, data-provider contracts, reliability needs and budget.

### Product directions

The prototype shows how different fans could experience the same live match differently. Three product directions follow from it:
1. **A standalone web and mobile app** that fans open alongside a match, or instead of a score app.
2. **A second-screen companion** for fans watching the match elsewhere.
3. **An embeddable intelligence layer** that a sports-streaming or score platform integrates, with its cooperation and rights.

### What carries forward, and what must evolve

| Carries forward (prototype asset) | Production reuse |
|---|---|
| Cricsheet normalisation and scoring conventions (`shared/cricket/conventions.py`, `f0_data`) | High. The same conventions apply to a live provider once its fields are mapped. |
| Match-state reducer and event identities (`shared/cricket/state.py`) | High. It already processes events one at a time. Live events become appended events. |
| Trigger detection and lifecycle (`features/triggers.py`) | High. The reducer is incremental by design. |
| Historical matching, cutoff, reliability and evidence (`shared/history/`) | High. Historical data is not live data, so this layer can run against a larger analytical store. |
| F3/F4 candidates, policies and fallback wording | High |
| F1 relevance, F2 notification policy, F5 ranking and grouping | High. These are pure functions of preferences and candidates. |
| Grounded AI pipeline (`shared/ai/`: provider abstraction, grounding checks, cache, budget, fallback) | High. The single-process SQLite ledger and cache become shared stores. |
| F6 catch-up from a last-seen anchor | High. The anchor moves from the browser to the server. |
| Evidence exploration (evidence ids, paginated source matches) | High |

What must evolve:
- licensed real-time data ingestion, with ordering and corrections;
- persistent accounts and cross-device preference and attention state;
- real push and in-app delivery;
- shared caches and storage for many processes;
- dynamic grounded AI at scale with cost controls;
- concurrent processing of many matches and users;
- partner integrations;
- production monitoring.

### Proposed architecture

```mermaid
flowchart TB
  subgraph SRC["Sources (licensed)"]
    LP["Live data provider<br/>(licence required)"]
    HS["Historical archives<br/>(Cricsheet and licensed)"]
  end
  subgraph ING["Ingestion"]
    AD["Provider adapter<br/>map · validate · resolve ids"]
    EQ["Event log<br/>ordered per match, idempotent<br/>(Postgres outbox in the pilot; Kafka or Redpanda at scale)"]
    HB["Historical build<br/>Parquet in object storage"]
  end
  subgraph CORE["Intelligence core (today's modules)"]
    MS["Match-state worker<br/>reducer, corrections"]
    SI["Shared match intelligence<br/>triggers, evidence, F3/F4 candidates<br/>computed once per match event"]
    AN[("Analytical store<br/>DuckDB in the pilot; ClickHouse at scale")]
    PZ["Per-fan relevance<br/>F1 · F2 · F5 ranking, grouping, dedup"]
    GA["Grounded AI service<br/>shared cache · budgets · validation · fallback"]
    CU["Catch-up service (F6)"]
  end
  subgraph STATE["State"]
    PG[("PostgreSQL<br/>users, follows, preferences,<br/>notifications, last-seen anchors")]
    RD[("Redis<br/>shared cache, fan-out, rate limits")]
  end
  subgraph DEL["Delivery"]
    API2["API · REST + SSE/WebSocket"]
    PUSH["Push: FCM · APNs · Web Push"]
  end
  subgraph CLIENTS["Clients"]
    WEB2["Next.js web"]
    MOB["React Native app"]
    SDK["Partner embed / SDK"]
  end
  LP --> AD --> EQ --> MS --> SI
  HS --> HB --> AN --> SI
  SI --> PZ
  PG --> PZ
  PZ --> GA
  PZ --> PUSH
  PZ --> API2
  CU --> GA
  PG --> CU
  SI --> CU
  RD --- SI
  RD --- GA
  API2 --> WEB2
  API2 --> MOB
  API2 --> SDK
  PUSH --> MOB
  PUSH --> WEB2
```

### A. Live data ingestion

- **Provider adapter.** One adapter per licensed provider maps the provider's schema to today's normalised delivery model. It resolves player and team identities through a maintained registry, as Cricsheet's people register does today. Unresolved identities are held for review, never guessed.
- **Idempotence and ordering.** Each event gets a stable key (match, innings, over, ball, provider revision). Duplicates are dropped. Events are ordered per match, and late or out-of-order events wait in a short buffer.
- **Corrections.** A provider correction (a changed run, extra or dismissal) produces a new revision. The match-state worker replays from the last checkpoint before the corrected ball, which is cheap because the reducer is deterministic. Affected candidates are re-issued, and notifications already sent are corrected only when the meaning changed.
- **Lifecycle and provenance.** Matches move through scheduled, toss, live, innings break, completed and abandoned. Every fact carries its source, revision and received time, so freshness is visible.
- **Historical ingestion stays separate.** Periodic, versioned builds keep the cutoff rules. Live matches enter history only after completion and verification.
- **Dependency.** Live data needs a commercial licence. Scraping is not proposed.

### B. Event streaming and match-state processing

- **Pilot.** The modular monolith plus a background worker. Events go to an append-only Postgres table, processed per match in order by a transactional outbox or a job queue. A few concurrent matches do not justify a broker.
- **At scale.** Kafka or Redpanda partitioned by match id gives durable ordered logs, consumer replay for recovery, and independent consumers (state, intelligence, notifications). Introduce it when the number of concurrent matches, consumers or the need for replay outgrows the outbox, not before.
- **Rules for both.** Idempotent consumers keyed by event revision. Bounded worker concurrency. Backpressure by lagging rather than dropping. Reconciliation jobs compare the derived state with provider summaries.

### C. Data storage

| Store | Owns | Why |
|---|---|---|
| PostgreSQL (Supabase is a reasonable managed start: Postgres with authentication) | Users, fan profiles, follows, watchlists, preferences, notification records and delivery status, last-seen anchors, catch-up acknowledgements, AI usage ledger, match registry and live event log in the pilot | Relational integrity, transactions and per-user row security |
| Redis | Shared intelligence and evidence cache, in-flight deduplication, rate-limit counters, real-time fan-out | Replaces today's per-process LRU caches and rate limiter once more than one instance runs (KI-053) |
| Object storage with Parquet | Raw and normalised historical archives, versioned builds | Cheap, reproducible, already today's build format |
| Analytical store | Historical evidence queries | DuckDB stays suitable for offline builds, development and a low-traffic pilot (read-only replicas per instance). ClickHouse, or another columnar server, when many instances run concurrent history queries. |

Generated insights are stored with their evidence ids, policy and prompt versions, so any notification can be traced to its inputs. Vector databases are not proposed: retrieval is structured (player, phase, scope, cutoff), and that structure is the product's integrity guarantee.

### D. Real-time intelligence processing

1. A validated live event arrives and is appended for its match.
2. The match-state worker updates the authoritative state, which is the same reducer as today.
3. Triggers decide which groups are active. Historical evidence is retrieved or reused through context-keyed evidence ids, which already make routine balls cache hits.
4. F3/F4 builders create candidates from facts only, with reliability tiers and limitations.
5. Withheld or low-reliability evidence never contributes numbers (today's policy).
6. Per fan, F1 relevance scores the candidates against follows, interests and the match context.
7. F5 ranks, groups and deduplicates them, with novelty and freshness windows. Each candidate has a lifecycle (active, revised, ended) and an expiry.
8. The top insights are selected.
9. An explanation is reused if one exists for the same candidate, depth and prompt version, otherwise generated if eligible (see G), otherwise the deterministic text is used.
10. Insights reach fans through the feed (pull), SSE (open sessions) or push (see F).

Steps 2 to 5 run **once per match event**. Steps 6 to 8 are cheap per-fan functions over a shared candidate set. Fans with identical preference signatures can share results. Expensive historical queries never run per fan.

### E. Persistent personalisation

- **Accounts.** Email or OAuth sign-in through the managed auth provider. Short-lived access tokens. Row-level authorisation so a fan reads only their own records.
- **Stored per fan.** Follows (players, teams), temporary match watchlists, explanation depth, notification mode (all, important, silent), interests, and last-seen position per match and device, synced across devices.
- **Privacy.** Collect only cricket preferences, as today. No age, income, location or inferred sensitive traits.
- **Learning (future, opt-in).** Explicit useful or not-useful feedback, notification dismissals and user-controlled relevance sliders adjust the ranking weights within the published policy. No hidden profiling.

### F. Real-time delivery and notifications

| Pattern | Technology |
|---|---|
| Ordinary requests, evidence and history | REST (today's contracts) |
| Live score and insight updates in an open app | Server-Sent Events first (one-way, simple, proxy-friendly). WebSocket only if two-way real-time interaction is added. |
| Android push | Firebase Cloud Messaging |
| iOS push | Apple Push Notification service (directly or through FCM) |
| Browser push | Web Push (VAPID) |

The notification pipeline follows today's F2 policy:
1. detect the event;
2. check relevance;
3. apply the fan's mode;
4. deduplicate and group;
5. respect Silent mode and quiet hours;
6. pick the channel (in-app if the app is open, otherwise push);
7. record the delivery.

Rapid sequences, such as two wickets in an over, collapse into one grouped alert with a cap per fan per over. Pushes carry an expiry so stale alerts are not delivered late. Failed deliveries retry with backoff, and token errors deactivate the device.

### G. Production grounded AI

- Keep the existing separation of computation, evidence retrieval, relevance and wording. The provider stays behind today's abstraction: Gemini, or another provider with structured output.
- **Generate only when it adds value:** for a fan's primary insight, a catch-up or a summary. Supporting cards keep deterministic text unless a fan asks for an explanation (today's behaviour).
- **Share explanations only where compatible.** Key the cache by:
  - the candidate and its revision;
  - the evidence ids and their dataset, metric and policy versions;
  - the match context the text describes (position or state revision, so stale facts are never shown as current);
  - any materially relevant fan-specific context, such as which followed player or team it is framed around;
  - explanation depth, prompt version and model.

  Fans with the same key share one explanation. Before reuse, re-run today's compatibility and grounding checks. Do not call the provider for each delivery to each fan.
- **Controls.** In-flight deduplication, concurrency limits, per-user and application-wide budgets, provider quotas, prompt versioning, grounding validation (numbers, names, ids, banned speculation, no future facts) and a deterministic fallback.
- **Monitoring.** Track latency, cost per useful explanation, fallback rate and grounding failures by kind.
- **Attention-aware.** The prototype keeps a top insight in place until the fan chooses the newer one. This already limits regeneration, and it should carry forward.

### H. Catch-up at production scale

- **Anchor.** Persist the last acknowledged event per fan, match and device. The server takes the furthest acknowledged across devices.
- **On return.** Compute the interval (anchor, now]. The summary covers:
  - the score before and after;
  - wickets and milestones of followed players;
  - the most relevant events, from today's F6 selection;
  - the current situation.

  These are deterministic facts with an optional grounded narration.
- **Safety.** The summary never includes events after the current live position. It marks the catch-up acknowledged and suppresses notifications it already covered.

### I. Standalone web and mobile clients

- **Web.** Keep Next.js, evolving today's fan app (`frontend/src/features`) from the showcase into the product. The evaluator layer (`showcase/`) stays out of the product.
- **Mobile.** Recommended: **React Native (Expo)**. It shares TypeScript, the API types in `lib/api.ts`, Zustand stores and the domain logic with the web app, so one team keeps one language. Flutter is a strong alternative if a separate mobile team prefers it, but it would duplicate types and logic in Dart.
- **Client behaviour:**
  - a shared typed API contract;
  - persistent sign-in;
  - SSE while the app is in the foreground and push in the background;
  - on reconnect, resynchronise from the last event id;
  - an offline cache of the last state;
  - attention state (last seen) synced to the server.

### J. Sports-streaming integration

- **Offer.** A backend intelligence API plus an embeddable component or SDK for overlays, minimal alerts and a viewer-controlled detail level, all synchronised to the platform's match-event clock.
- **Ownership.** The partner owns video, playback controls and user identity. Preferences come from the partner with consent. CreaseIQ never needs to host or redistribute video.
- **Requirements.** Integration needs the platform's cooperation and rights. The drawn field in today's prototype is only an illustration of a broadcast overlay.

### K. Scalability and operations

- **Scaling.**
  - Stateless API instances behind a load balancer, with shared state in Postgres and Redis.
  - Separate workers for match state, intelligence and notifications when the load requires it.
  - Analytical pre-aggregation (phase and matchup tables, as `phase_aggregates` is today) and indexes for hot queries.
- **Resilience.**
  - Bounded concurrency and backpressure everywhere.
  - Health and readiness checks, as today.
  - Graceful degradation: deterministic text when AI is unavailable, and a score-only mode when history is slow.
- **Deployment.**
  - Containers on a managed platform (for example Cloud Run, Fly.io or Render paid plans) for the pilot.
  - Kubernetes is not a starting requirement.
  - Split modules into services only when one needs independent scaling or release (likely ingestion and notifications first).

### L. Security, privacy and observability

- **Security.**
  - Managed authentication and per-user authorisation.
  - Secrets in the platform secret manager, never in code (as today).
  - Schema validation at every boundary and TLS everywhere.
  - Rate limits per user and per IP behind a known proxy chain, which resolves today's KI-043.
  - AI budgets per user.
- **Privacy.**
  - Preference privacy and data retention limits.
  - Account deletion and data export.
  - Provider licence terms respected in storage and display.
- **Observability.**
  - Structured logs.
  - OpenTelemetry traces across ingestion, intelligence and delivery.
  - Metrics and alerts in Prometheus and Grafana, or a managed equivalent.
  - Database backups with tested restores.
- **No claims.** No compliance certification or availability guarantee is claimed.

### Recommended future stack

| Responsibility | Prototype today | Pilot (first production) | At higher scale | Why, and the simpler alternative |
|---|---|---|---|---|
| Web frontend | Next.js 16, React 19, Tailwind, Zustand | Same, as a product app | Same | Already built. No reason to change. |
| Mobile | Phone mock-up in the web page | React Native (Expo) | Same | Shares TypeScript, types and stores. Flutter if a separate mobile team prefers it. |
| Backend API | FastAPI modular monolith | Same, with a background worker | Split ingestion and notifications into services | The domain code is already modular. Split only for independent scaling. |
| Authentication | None (browser session) | Supabase Auth or another managed OAuth | Same | Do not build authentication in-house. |
| User data | sessionStorage | PostgreSQL (Supabase) | Postgres with read replicas | Relational and transactional, with row security |
| Historical analytics | DuckDB file, read-only | DuckDB per instance | ClickHouse | DuckDB holds up until many instances need concurrent history queries. |
| Raw historical storage | GitHub Release archive | Object storage with Parquet | Same | Same format as today |
| Live ingestion | Replay of recorded events | Provider adapter plus Postgres event log | Kafka or Redpanda | A broker only when partitions, replay or many consumers need it |
| Background work | In-process warm-up thread | Job queue (for example Postgres-backed) | Stream consumers | Simplest reliable option first |
| Shared cache | Per-process LRU dicts | Redis | Redis cluster | Needed as soon as there are two instances |
| Real-time updates | Polling the replay API | SSE | SSE plus a fan-out service | One-way updates are enough. WebSocket only for two-way features. |
| Notifications | In-app banners (simulated) | FCM, APNs, Web Push | Same, with a delivery queue | These are the platform standards. |
| Grounded AI | Gemini, prepared and cached, budgeted | Same pipeline with a shared cache | Multi-provider behind the abstraction | Cost and quality controls already exist. |
| AI usage accounting | SQLite ledger (one instance) | Postgres ledger | Same | Shared across instances |
| Monitoring | UptimeRobot Free on `/api/health`, Render logs | OpenTelemetry, managed metrics and logs | Prometheus and Grafana or managed | Start managed, add tooling with need. |
| Testing | Pytest, Ruff, Playwright | Same, plus contract tests and provider-replay tests | Plus load tests | Replays of recorded matches stay the regression suite. |
| Deployment | Vercel Hobby, Render Free, Docker | Vercel plus a managed container platform | Autoscaled containers | No Kubernetes until operations require it |
