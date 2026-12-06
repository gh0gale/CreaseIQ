<p align="center">
  <img src="frontend/src/app/icon.svg" width="88" alt="CreaseIQ symbol">
</p>

<h1 align="center">CreaseIQ</h1>
<p align="center"><b>Your match, understood.</b><br>A personalised, proactive AI cricket companion: a working prototype built for the Dream11 internship assignment.</p>

<p align="center"><b><a href="https://creaseiq-live.vercel.app">Open the live demo → creaseiq-live.vercel.app</a></b><br>
No account and no setup needed. The free server sleeps when idle, so the first visit can take about a minute.</p>

![CreaseIQ: same match, different fans, different needs](frontend/public/og.png)

CreaseIQ is an independent showcase. It has no affiliation with Dream11, the IPL, the BCCI, the ICC or any team. The matches are replays of recorded historical matches: there is no live video, and the drawn field is illustrative.

## Contents

[The problem](#the-real-fan-problem) · [The solution](#the-solution) · [Try it](#how-to-experience-the-prototype) · [Features](#core-product-features) · [How the intelligence works](#how-the-intelligence-works) · [Architecture](#current-system-architecture) · [Data](#historical-dataset-and-methodology) · [AI](#grounded-ai) · [Prototype vs product](#prototype-versus-future-product) · [Future architecture](#proposed-production-architecture) · [Roadmap](#future-roadmap) · [Run locally](#local-setup) · [Validation](#deployment-and-validation) · [Limitations](#honest-limitations) · [Attribution](#data-attribution-and-acknowledgements)

## The real fan problem

Cricket fans follow the same match but care about different things:
- the players they follow;
- their team;
- particular duels, situations and moments.

Score apps give everyone the same scorecard and the same alerts. The context that matters to one fan is buried. Why does this over matter for my player? Has this bowler troubled this batter before? Is this chase actually hard? And a fan who steps away comes back to a score with no explanation of what changed.

## The solution

CreaseIQ is a contextual, personalised and attention-aware companion. For each fan it helps them:
- **Track** what matters to them: followed players and teams, alerts at the level they choose;
- **Understand** why the current situation matters: chase pressure, phase, matchups, turning points;
- **Analyse** the real historical evidence behind each insight, with the sample size and the source matches;
- **get notified** only about relevant moments, and **catch up** after stepping away with a personal summary of what they missed.

It is not a scorecard, a generic chatbot or a fantasy tool. The engine decides what is relevant and proves it with data. AI only explains it.

## How to experience the prototype

Open https://creaseiq-live.vercel.app and press **Highlights** (top right) or **90-second highlights**.

**Quick highlights (six stops, RCB v MI, IPL 2025-04-07):**
1. **Meet Aarav.** See his preferences: he follows Bumrah and Kohli and wants the numbers behind each duel.
2. **A real, relevant alert.** Kohli walks out, and the alert arrives because Aarav follows him.
3. **The Kohli–Bumrah matchup.** The historical record of this duel before this match, with the evidence behind it.
4. **Two fans, same balls.** Aarav and Rajesh (a busy Mumbai Indians supporter) watch the same moment. Their top insights differ.
5. **Step away and come back.** Rajesh misses 33 balls and gets a personal catch-up.
6. **Behind the intelligence.** Follow one insight from the raw evidence to the AI explanation.

Also available:
- **Full walkthrough:** 15 stops, about 5 minutes. It adds the score-app comparison, the post-match reports and a rewind check.
- **Other scenarios:** Neha and Jadeja (IPL), a T20I chase (India v England) and an ODI (Australia v India).
- **Free exploration:** choose any preset or create your own fan, pick a match, then play, step or jump to any over.

## Core product features

| Module | What it does in the prototype |
|---|---|
| **F1 Tracking** | Follow players and teams; a temporary watchlist of players revealed in the match; preset and custom fans; optional plain-language setup (dynamic AI locally) |
| **F2 Events and notifications** | Detects arrivals, milestones, wickets, spells and match situations; decides per fan whether to alert (all, important or Silent mode); groups and deduplicates |
| **F3 Match intelligence** | Checkpoint benchmarks, chase difficulty, phase outlook, final-over context, each against comparable historical matches |
| **F4 Player intelligence** | Batting and bowling in comparable situations, entry points, roles, and head-to-head matchups |
| **F5 Personalised feed** | Ranks and groups insights for this fan. One top insight stays put while the score updates. "Why am I seeing this?". Evidence on demand. |
| **F6 Catch-up and summaries** | What changed while you were away (score before and after, key events, your players); match-so-far and post-match reports |

Showcase layer: a simulated broadcast view, interactive phone mock-ups, **Two fans** side by side, **Score app vs CreaseIQ**, guided tours and **Behind the intelligence**. These help an evaluator see the product. They are not part of the fan product.

## How the intelligence works

The facts come from deterministic computation over real ball-by-ball data. The language model never computes a number.

1. **Match state.** A deterministic reducer replays recorded deliveries up to the cursor. The browser never receives future balls or the result.
2. **Triggers.** As the state changes, analytical groups start, revise and end. Examples: a batter arriving, a chase, a bowler's spell, a matchup.
3. **Historical evidence.** For each active group, the history layer finds comparable past situations, from the narrowest scope (this venue, this opposition) to broader ones, and discloses which scope was used. Hard rules:
   - only matches that ended before this match began;
   - formats are never mixed (T20 and ODI stay separate);
   - the replay match itself is excluded;
   - minimum sample sizes apply;
   - a reliability tier and uncertainty come with every figure.
4. **Candidates.** F3 and F4 turn facts and evidence into insight candidates, each with fallback wording, limitations and source matches. If the evidence is insufficient, the insight is withheld, not guessed.
5. **Personalisation.** Each fan's follows, interests, depth and alert mode score and rank the shared candidates. Notifications follow the fan's mode.
6. **Explanation.** A grounded AI explanation is used where one is available and passes validation. Otherwise the verified deterministic text is shown, labelled as such.

Details: [intelligence system design](docs/intelligence_system_design.md), [policies](docs/intelligence_policies.md), [metric catalogue](docs/metric_catalogue.md).

## Current system architecture

A modular monolith: one FastAPI backend with feature modules F1 to F6, and one Next.js frontend. No message broker, no external database server, no authentication.

```mermaid
flowchart LR
  CS["Cricsheet snapshot"] --> B["Offline build<br/>normalise · derive"] --> D[("DuckDB + Parquet")]
  D --> R["Replay engine<br/>state at cursor"] --> T["Triggers"] --> C["F3/F4 candidates"]
  D --> H["History: cutoff-safe<br/>evidence + reliability"] --> C
  C --> P["F1/F2/F5 per-fan relevance,<br/>alerts, ranking"]
  R --> P
  P --> S["F6 catch-up and summaries"]
  P --> A["Grounded AI (prepared cache;<br/>provider locally) + validation"]
  S --> A
  A -. "unavailable or rejected" .-> F["Deterministic text"]
  P --> API["FastAPI · Render Free"]
  S --> API
  API <--> W["Next.js · Vercel Hobby<br/>session state in the browser"]
```

Replays are stateless on the server: the browser holds `(match, position)`, and every request recomputes the state deterministically. Shared match work is cached once per position. Per-fan ranking is cheap and runs per request.

More detail:
- [docs/system_architecture.md](docs/system_architecture.md): current architecture and the design decisions behind it;
- [docs/code_flow.md](docs/code_flow.md): code map and end-to-end trace.

### Technology and why

| Technology | Role |
|---|---|
| Next.js 16, React 19, TypeScript | Statically rendered showcase and fan app |
| Tailwind CSS 4 | The dark sports-media visual system |
| Zustand | Persona and replay state in the browser session (no accounts) |
| Python 3.14, FastAPI, Pydantic | Thin typed API over the feature modules |
| DuckDB over Parquet | Embedded read-only analytical store for the historical evidence queries |
| Gemini (`gemini-3.5-flash-lite`, REST) | Grounded explanations, summaries and preference interpretation, behind a provider abstraction |
| SQLite (standard library) | Local AI budget ledger and persistent generation cache |
| Pytest, Ruff, Playwright | Backend tests and lint; browser flows |
| Docker, Render Free, Vercel Hobby | Free hosting |
| GitHub Releases | Versioned dataset archive with a pinned SHA-256 |
| UptimeRobot Free | External check on `/api/health` |

Deliberate prototype decisions:
- **Replay instead of a live feed.** Real events, repeatable demonstrations, and no data licence needed.
- **Deterministic numbers, structured evidence and explicit ranking policies.** Results are correct, inspectable and testable.
- **A monolith before microservices.**
- **Session state instead of accounts.**
- **Prepared AI on free hosting.**
- **Bounded caches, rate limits and an AI budget.**

The full rationale is in the [architecture document](docs/system_architecture.md#current-deployed-architecture-m93-summary-as-implemented).

## Historical dataset and methodology

| Competition | Matches | Replay-eligible | Span |
|---|---|---|---|
| IPL | 1,243 | 1,177 | 2008-04-18 to 2026-05-31 |
| Men's T20I | 3,660 | 3,253 | 2005-02-17 to 2026-12-02 |
| Men's ODI | 2,627 | 2,099 | 2002-06-27 to 2026-12-01 |
| **Total** | **7,530** | **6,529** | 2,512,539 deliveries, 5,699 players |

Notes:
- **Source.** The pinned [Cricsheet](https://cricsheet.org) snapshot `cricsheet-2026-12-03`, built as `cricsheet-2026-12-03.s3`.
- **Replay eligibility.** Shortened, DLS-revised, tied, no-result and inconsistent matches stay in history but are not offered for replay.
- **Replay.** A replay reproduces the recorded ball-by-ball progression. Playback timing is synthetic.
- **Totals.** All totals cover the available ball-by-ball data. They are not official career records.

Methodology: [data feasibility report](docs/data_feasibility_report.md), [data requirements](docs/data_requirements.md).

## Grounded AI

Gemini receives a structured evidence package (facts, evidence ids, sample sizes, limitations) and is asked to:
- explain why an insight matters, at the fan's chosen depth;
- narrate a catch-up;
- write match-so-far and post-match summaries;
- turn plain-language preferences into a proposal the fan confirms.

A deterministic grounding check rejects:
- numbers that are not in the evidence;
- unknown players or evidence ids;
- pitch, weather, prediction or certainty claims;
- references to future outcomes.

After one bounded retry, the verified fallback is used. Gemini never calculates the cricket facts.

**On the public deployment:**
- **Prepared records only.** The 12 genuine Gemini records generated and validated earlier are reused, and only where their inputs match. They are labelled **AI explanation (reused)**.
- **No new calls.** Dynamic generation is disabled, no provider key is configured, and the number of public provider calls is zero.
- **Elsewhere.** All other moments show deterministic text labelled **Verified facts, no AI**. Plain-language setup points to the manual settings.

Locally, dynamic generation works with a key in the git-ignored `backend/.env`, under a daily budget (300 attempts, 600,000 tokens), a 12 s timeout and at most 2 concurrent calls.

## Prototype versus future product

**Today (implemented):**
- the intelligence engine, personalisation, notifications policy, catch-up and grounded AI, running on real historical data in replay;
- a showcase that lets one evaluator see several fans experience one match.

**Simulated:**
- the live stream (it is a replay);
- the broadcast field (it is drawn);
- push notifications (they are in-app banners);
- the phones (they are mock-ups in a web page).

**Proposed directions, not built and with no partnership implied:**
1. A standalone web and mobile app.
2. A second-screen companion while watching elsewhere.
3. An embeddable intelligence layer for a streaming or score platform.

The engine layers carry forward largely unchanged:
- normalisation and scoring conventions;
- the match-state reducer;
- triggers;
- the history and evidence layer;
- the candidate builders;
- relevance, ranking and notification policies;
- the grounded AI pipeline;
- the catch-up logic.

What must be built:
- licensed live ingestion with corrections;
- accounts and cross-device state;
- real push delivery;
- shared caches and stores;
- dynamic AI at scale;
- partner integrations;
- production monitoring.

## Proposed production architecture

> Proposed future architecture. It is not implemented in the current prototype. Full design: [docs/system_architecture.md, "Proposed future production architecture"](docs/system_architecture.md#proposed-future-production-architecture--not-implemented-in-the-current-prototype).

```mermaid
flowchart LR
  LP["Licensed live data"] --> AD["Provider adapter<br/>ids · dedup · order · corrections"] --> EL["Event log per match<br/>(Postgres pilot → Kafka at scale)"]
  EL --> MS["Match-state worker"] --> SI["Shared match intelligence<br/>once per event"]
  HB[("Historical Parquet +<br/>DuckDB pilot → ClickHouse")] --> SI
  SI --> PZ["Per-fan relevance, ranking, alerts"]
  PG[("PostgreSQL: users, follows,<br/>notifications, last-seen")] --> PZ
  PZ --> GA["Grounded AI service<br/>shared cache · budgets · fallback"]
  PZ --> PU["Push: FCM · APNs · Web Push"]
  PZ --> RT["API: REST + SSE"]
  RD[("Redis: shared cache,<br/>rate limits, fan-out")] --- SI
  RT --> CL["Next.js web · React Native app · partner SDK"]
  PU --> CL
```

Key decisions:
- **Expensive work runs once per match event.** Historical queries and candidates run once per event, and each fan only re-ranks the shared candidates.
- **Explanations are shared only when compatible.** They are cached by candidate, evidence ids and versions, the match context they describe, any fan-specific context that changes the wording (such as which followed player it is framed around), explanation depth, prompt version and model. A cached text is reused only after the same compatibility check as today. Generation is limited to primary insights and catch-ups.
- **Real-time delivery:**
  - SSE for an open app;
  - FCM, APNs and Web Push in the background;
  - grouping and per-over caps against alert fatigue;
  - expiry for stale pushes.
- **Mobile.** React Native (Expo), because it shares TypeScript, API types and stores with the web app.
- **Start small:**
  - a monolith plus a worker and Postgres for the pilot;
  - Redis as soon as there are two instances;
  - Kafka or Redpanda and ClickHouse only when concurrency requires them;
  - no Kubernetes as a starting requirement.

| Component | Prototype | Pilot | Higher scale |
|---|---|---|---|
| Backend | FastAPI monolith | Monolith + worker | Split ingestion and notifications |
| Users and auth | Browser session | PostgreSQL + managed auth (e.g. Supabase) | Postgres replicas |
| Historical analytics | DuckDB | DuckDB per instance | ClickHouse |
| Live events | Replay | Adapter + Postgres event log | Kafka or Redpanda |
| Shared cache | In-process LRU | Redis | Redis cluster |
| Real time | Request per step | SSE | SSE + fan-out |
| Notifications | In-app (simulated) | FCM, APNs, Web Push | + delivery queue |
| AI | Gemini, prepared, budgeted | Shared-cache generation | Multi-provider |
| Observability | UptimeRobot, Render logs | OpenTelemetry + managed metrics | Prometheus and Grafana |

The full table (reasons, trade-offs and when each piece becomes necessary) is in the architecture document.

## Future roadmap

Proposed only, with no dates. Dependencies and evaluation metrics are in [docs/implementation_roadmap.md](docs/implementation_roadmap.md#future-product-roadmap-proposed-not-scheduled).

1. **Live-data foundation:** licensed feed, ordered idempotent ingestion, corrections, real-time state.
2. **Standalone product:** accounts, persistent preferences, real-time web, React Native app, cross-device state.
3. **Notifications and attention:** push, delivery policy, persistent catch-up, feedback and snooze.
4. **Dynamic grounded AI:** shared caching, budgets, quality monitoring.
5. **Streaming integration:** embeddable companion and overlays, a partner API or SDK (needs a partner and rights).
6. **Scale and improvement:** more concurrent matches, a broker and a columnar store where needed, ranking refinement.

Proposed measures:
- notification relevance and fatigue;
- important moments surfaced;
- insight usefulness;
- catch-up comprehension;
- time to understand a situation;
- evidence correctness;
- AI grounding rate;
- event-to-delivery latency;
- AI cost per useful explanation.

None has been measured yet.

## Local setup

Requirements:
- Python 3.14 and [uv](https://docs.astral.sh/uv/) 0.11 or later;
- Node.js 24 and npm 11;
- about 200 MB of disk space.

```bash
git clone https://github.com/gh0gale/CreaseIQ.git && cd CreaseIQ/backend

# Backend data (from backend/): pinned snapshot, verified by SHA-256, then the analytical build (~30 s)
uv sync
uv run python -m f0_data.acquire
uv run python -m f0_data.build
#   (--from-dir ../research/p2/data/raw restores the audited copies; --refresh adopts new upstream data deliberately)

# Terminal 1: API on http://127.0.0.1:8000 (OpenAPI at /docs)
cd backend && uv run python -m uvicorn app.main:app --port 8000
# Terminal 2: UI on http://localhost:3000
cd frontend && npm ci && cp .env.example .env.local && npm run dev
```

Notes:
- **Optional AI.** Put `GEMINI_API_KEY` in `backend/.env` (copied from `backend/.env.example`; git-ignored). Never put the key in `frontend/.env*`. `GET /api/ai/status` shows the state and never the key.
- **CORS.** If the UI runs on another port, add it to `CORS_ORIGINS`.
- **Windows.** Use `python -m …` rather than the `.venv` launchers (KI-020).

Layout:
- `backend/app` holds the routes and schemas;
- `f0_data` is the offline build;
- `shared/` holds the cricket, history, db and AI code;
- `features/` holds F1 to F6 and the flow;
- `frontend/src` contains `app/` (routes and metadata), `features/` (fan app), `showcase/` (evaluator layer), `shared/` and `lib/`.

Code map: [docs/code_flow.md](docs/code_flow.md). API reference: the OpenAPI page at `/docs`.

## Deployment and validation

**Deployment (total cost zero):**
- App: Vercel Hobby, https://creaseiq-live.vercel.app.
- API: Render Free, https://creaseiq-api.onrender.com, Docker, one instance. Its root redirects to the app.
- Dataset: a GitHub Release asset, checksum-verified during the build.
- Monitoring: UptimeRobot Free on `/api/health`.
- Runbook: [docs/deployment_runbook.md](docs/deployment_runbook.md).

**Local checks:**

```bash
cd backend && uv run python -m pytest -q && uv run python -m ruff check .
cd frontend && npx tsc --noEmit && npm run lint && npm run build
cd backend && uv run python -m shared.cricket.consistency   # replays every match against the SQL-derived tables (~2.5 min)
cd frontend && npx playwright test     # 22 tests; starts its own API (port 8100) and build (port 3200)
```

**Last recorded results:**
- Backend: 106 tests passed, Ruff clean.
- Browser: 22 Playwright tests passed locally.

**Measured on the deployed site on 2026-12-05.** These measurements are not guarantees for every network.
- Playback: 0.50, 1.00, 2.00 and 4.90 events per second at 0.5×, 1×, 2× and 5×.
- Two-fan guided stop: completed in 9.8 s.
- Step-away and catch-up stop: completed in 17.4 s.
- Browser suite run against production: 16 of 20 passed unchanged, including the full 15-stop walkthrough. The other 4:
  - **1 expected AI-label difference.** The test expects the local "AI off" label. Production correctly shows the prepared text labelled "AI explanation (reused)".
  - **3 network-dependent interaction differences.** The tests click faster than the round trip to the deployed API (about 250 ms), so clicks are coalesced (KI-056, KI-057). All 3 passed with clicks spaced 0.9 s apart.
- AI provider calls on the public deployment: zero.

## Honest limitations

All of the following are accepted by the product owner. They are not fixed.
- Prepared AI covers only the 12 guided-tour moments.
- Some AI wording is imperfect, and semantic validation is heuristic.
- Preferences and pinned insights live in the browser session.
- A single backend instance, with per-process caches.
- Visitors may share one rate-limit identity behind the host's proxy (KI-043).
- Render Free sleeps when idle; the wake-up time was not measured.
- First loads of non-warmed matches are slow (about 11–14 s).
- After Pause, a request already sent can advance one or two events.
- Rapid repeated clicks are coalesced.
- Feed feedback and notification snooze are deferred.

Operational limits and their mitigations: [docs/deployment_runbook.md](docs/deployment_runbook.md).

## Data attribution and acknowledgements

Ball-by-ball data and the player and venue register come from [Cricsheet](https://cricsheet.org) under the [Open Data Commons Attribution License (ODC-By) 1.0](https://opendatacommons.org/licenses/by/1-0/). Each match archive's `LICENSE.txt` and `README.txt` are preserved unmodified in the raw snapshot.

Team colours and abbreviations are original treatments, not official logos. AI explanations use Google Gemini. CreaseIQ is a provisional product name for this independent showcase.
