# Personalised AI Cricket Companion

Dream11 internship assignment. A replay-based product showcase of a personalised, proactive cricket companion for
IPL, men's T20I and men's ODI. The product is described in [docs/](docs/). Current state: **M9.2 complete**, deployed at https://creaseiq-live.vercel.app (Vercel Hobby; API
https://creaseiq-api.onrender.com on Render Free; public AI cache-only). See [docs/implementation_roadmap.md](docs/implementation_roadmap.md).
The interface uses the provisional name **CreaseIQ** (set in `frontend/src/shared/brand.ts`). It is an independent showcase with no
affiliation to Dream11, the IPL, the BCCI or the ICC.

## Requirements

- Python 3.14 and [uv](https://docs.astral.sh/uv/) 0.11 or later
- Node.js 24 and npm 11
- About 200 MB of free disk space for the raw archives and one analytical build

## Repository layout

```
backend/    FastAPI routes (app/), data foundation (f0_data/), shared cricket/history/db (shared/), F1/F2/F3/F4/F5 features (features/), tests, dataset.lock.json
frontend/   Next.js + TypeScript + Tailwind: app/ routes, features/ (F1–F6 fan companion), showcase/ (evaluator layer), shared/, lib/
docs/       Product requirements and P2–P6 design documents
research/   P2 exploratory scripts (data git-ignored)
data/       Git-ignored: raw/<snapshot>/ archives and builds/<version>/ analytical stores
```

How the code fits together (tree, entry points, flows): [docs/code_flow.md](docs/code_flow.md).

## Data setup (one-time)

Run these commands from `backend/`:

```bash
uv sync                                        # install locked Python dependencies

# 1. Acquire the pinned Cricsheet snapshot (verifies SHA-256 against dataset.lock.json).
uv run python -m f0_data.acquire              # downloads any missing file and refuses one that does not match the pin
#   If upstream has changed since the pin, restore the audited copies instead:
#   uv run python -m f0_data.acquire --from-dir ../research/p2/data/raw
#   To adopt the latest upstream data INTENTIONALLY (rewrites dataset.lock.json; review and commit it):
#   uv run python -m f0_data.acquire --refresh

# 2. Build the versioned analytical store (about 30 s). This is idempotent; add --force to rebuild.
uv run python -m f0_data.build
```

The build writes `data/builds/<snapshot>.s<schema>/` containing `parquet/`, `cricket.duckdb` and `build_info.json`.
The schema is defined in [backend/f0_data/schema.sql](backend/f0_data/schema.sql).

## Run locally

```bash
# Terminal 1: API on http://127.0.0.1:8000 (OpenAPI docs at /docs)
cd backend && uv run python -m uvicorn app.main:app --port 8000

# Terminal 2: UI on http://localhost:3000
cd frontend && npm ci && cp .env.example .env.local && npm run dev
```

Open http://localhost:3000.

The showcase is one page at `/` (`/start` and `/experience` redirect to its sections):

1. **The problem, through fans:** four fans (Aarav, Rajesh, Neha, Neutral) with what each wants from the same match, and **Create your own** (teams, players, interests, detail, alerts, optional plain-language setup, then recommended replays).
2. **The simulation:** a workspace on the left and the working app in a phone on the right. Views: **One fan**, **Two fans** (two phones, one replay) and **Score app vs CreaseIQ**. On a phone-sized screen the app fills the width and Two fans shows one phone at a time.
3. **How it works** and an optional **Behind the intelligence** section (open it from its button or the last guide steps).

**Guided tours:** press **Highlights** (top right) or **Quick highlights** beside the demo for a 90-second tour of six moments: a fan's preferences, a real alert, a historical matchup, two fans on the same balls, stepping away and coming back, and how the intelligence works. **Full walkthrough** (about 5 minutes) covers all 15 steps on RCB v MI (IPL, 2025-04-07) in four parts, opening on the Simulated stream view (the default view; the match is a replay and the field is illustrative): following a match on Aarav's phone, why it differs from a score app, different fans (two fans, then Rajesh steps away and comes back automatically) and full time (both fans' reports, Behind the intelligence). Leaving a tour returns your own fan. Each stop opens the right tab, spotlights the feature inside the phone and, where alerts are the point, plays the match itself so the real alerts (Kohli walking out, his 45 and his fifty) drop in as banners; at the fifty, Aarav's own New insight is revealed so the two fans' different top insights show side by side. Both tours end in Behind the intelligence at Bumrah's first over, where the Kohli v Bumrah evidence can be inspected. Pause, step or explore at any time; every stop is also listed for direct access. More scenarios under **Other scenarios**: Neha and Jadeja (IPL RCB v CSK), a T20I (India v England) and an ODI (Australia v India).

**Free exploration:** pick a fan and a match (**Change**), then use previous ball / play-pause / next ball and the speed control; the remote also has **Restart**; **More** adds steps by event, over and innings and jump to an over. Play and the walkthrough never run together: pressing Play leaves the walkthrough, starting the walkthrough pauses play. In the app: Home (live score, one top insight, More for you, recent moments, earlier insights), Matches, Following, Profile and the bell. The top insight stays put while the score updates; a newer one is offered as **New insight · Show**. Open any insight for every figure, **Why am I seeing this?** and **Evidence**.

After changing AI prompts (current: f5.explain.5, f6.summary.6), restart the API so new explanations use them; older cached text is keyed by prompt version and is not reused.

The result appears only at the final event. Playback timing is synthetic; all match facts come from the backend.

If the UI runs on another port, add it to `CORS_ORIGINS` (comma-separated) before starting the API.

Use `python -m …` rather than the `.venv` launcher executables. Some Windows Application Control policies block those executables.

## Checks

```bash
cd backend && uv run python -m pytest -q && uv run python -m ruff check .
cd backend && uv run python -m shared.cricket.consistency      # replays every match; compares with SQL-derived tables and source targets/margins (~2.5 min)
cd frontend && npx tsc --noEmit && npm run lint && npm run build
```

Browser tests (Playwright, 20 tests): the config starts its own backend on port 8100 (AI off, fresh state) and a production build on 3200 in `.next-e2e`, so they do not touch a running dev server.

```bash
cd frontend && npx playwright install chrome   # once
cd frontend && npx playwright test             # 19 tests
```

Deployment (completely free, deployed; app https://creaseiq-live.vercel.app, API https://creaseiq-api.onrender.com, whose root redirects to the app; uptime monitoring on `/api/health` via UptimeRobot Free, see the runbook): `backend/Dockerfile`, `render.yaml` (Render Free, no disk, public AI off) and [docs/deployment_runbook.md](docs/deployment_runbook.md), which lists the owner's account steps and the exact environment variables. Operator tools: `python -m tools.package_dataset package|install|verify` (dataset archive, build-time install and checksum) and `python -m tools.prepare_ai export --state <sqlite>` (prepared guided-tour narration).

## API

| Route | Purpose |
|---|---|
| `GET /api/health` | Liveness check |
| `GET /api/ready` | Returns 200 when the analytical build is loaded, otherwise 503 with instructions |
| `GET /api/dataset` | Build version, sources, checksums, licence, attribution, counts per competition |
| `GET /api/matches` | Match catalogue. Filters: `competition` (repeatable), `season`, `team_id`, `q`, `date_from`, `date_to`, `replay_available`; paginated with `page` and `page_size` (maximum 100) |
| `GET /api/matches/{match_id}` | Pre-match metadata only; the result is hidden |
| `GET /api/players?q=` | Player search (at least 2 characters), with match counts per competition |
| `GET /api/teams?q=` | Team search, including former franchise names |
| `GET /api/replay/{match_id}` | Replay metadata: pre-match details, format configuration (overs, quota, phases), limitations. 409 if the match is not available for replay |
| `GET /api/replay/{match_id}/state?position=N` | Match state after event N (0 = pre-match). Only facts revealed up to N; the result only at the final event |
| `GET /api/replay/{match_id}/step?position=N&unit=event\|delivery\|over\|innings&direction=forward\|back` | State at the next/previous event, delivery, over start or innings boundary |
| `GET /api/replay/{match_id}/seek?innings=I&over=O` | State at the start of over O (1-based) of innings I; 422 if that over was not bowled |
| `GET /api/replay/{match_id}/context?position=N` | Historical context derived by the backend at position N: cutoff, format, era or opposition class, striker, bowler, phase, chase state and last completed over |
| `GET /api/replay/{match_id}/analysis?position=N[&analysis=key…]` | Adaptive historical analyses for position N. Each returns its candidates from most to least specific, the evidence for each, and the selected candidate (or `insufficient`) |
| `GET /api/history/metrics` | Metric registry: parameters, unit, reliability thresholds, pooling rule and data-quality exclusions |
| `POST /api/history/query` | One metric for one scope, anchored to a replay match: `{metric_id, params, anchor_match_id, competitions?, era?, opposition_class?, at_anchor_venue?}`. The cutoff is always the anchor's start date; the client cannot set it. 422 for invalid parameters or forbidden pooling |
| `GET /api/history/evidence/{id}` | A cached evidence record. 404 once evicted: POST its `recovery` body to `/api/history/query` to recompute it (same id) |
| `GET /api/history/evidence/{id}/sources?page=&page_size=` | Paginated source matches behind an evidence record, most recent first (maximum 50 per page). 404 once the record has left the cache (recover as above) |
| `GET /api/replay/{match_id}/intelligence?position=N` | Active match and player intelligence candidates at position N, with selected evidence references and recent lifecycle entries |
| `GET /api/replay/{match_id}/intelligence/match` · `/players[?player_id=]` · `/matchups` | The same response filtered to match, player (optionally one player) or matchup candidates |

Replays are stateless on the server: the browser holds `(match_id, position)` and each request recomputes the state
deterministically, so separate browsers and personas never share replay state.

## Data licence and attribution

Ball-by-ball data and the player and venue register come from [Cricsheet](https://cricsheet.org) under the
[Open Data Commons Attribution License (ODC-By) 1.0](https://opendatacommons.org/licenses/by/1-0/). Each match archive's
`LICENSE.txt` and `README.txt` are preserved unmodified in the raw snapshot. All totals cover the available ball-by-ball
data only. They are not official career or competition records.

## Personalised feed (M5)

Preset personas (Aarav, Rajesh, Neha, Neutral) are preference inputs to the same engine as custom personas; preferences and each persona's notification history live in the browser session only.

| Route | Purpose |
|---|---|
| `GET /api/personas/presets` | Preset persona preferences with display names |
| `POST /api/personas/recommendations` | Replay-ready matches featuring the followed players or teams |
| `POST /api/replay/{id}/feed` | Ranked, grouped feed for one persona at a position (body: preferences, position, since, last_seen) |
| `POST /api/replay/{id}/events` | That persona's event decisions and notifications for (since, position] |

## Grounded AI and summaries (M6)

AI is optional. Without a key everything works and each explanation, summary and natural-language request shows the verified deterministic text with the label **Verified facts, no AI** and a reason. AI text is labelled **AI explanation** or **AI explanation (reused)**; numbers in fact tiles always come from the analytics, never from AI text.

**Setup (backend only; never put the key in `frontend/.env*`):**

1. Create a Gemini API key in Google AI Studio.
2. `cp backend/.env.example backend/.env` and set `GEMINI_API_KEY=` in `backend/.env` (git-ignored), or export it in the shell. Other settings (model, timeout, retries, concurrency, cache size, `AI_ENABLED`) are documented in `backend/.env.example`.
3. Restart the API and check `GET /api/ai/status`: `configured` should be `true` and `mock` `false`. The key is never returned.
4. Genuine check: open `/experience`, choose Aarav and IPL 1473458, jump to innings 1 over 7 (Kohli v Bumrah) and confirm the primary card shows **AI explanation**; then use **Simulated absence**, move on two overs and come back to see the narrated catch-up. `calls`, `regenerations`, `failures` (with `failure_kinds`) and token counts in `/api/ai/status` should increase. Verified in M6-V with `gemini-3.5-flash-lite`.
5. If the browser runs on another port than 3000, start the API with `CORS_ORIGINS=http://localhost:<port>`.

Cost control: only the primary card is explained automatically; supporting cards have **Explain with AI**. Routine per-over revisions (for example the chase card each over) reuse one explanation, labelled with the score it explains, until a wicket, a phase change or about two overs (T20) / five overs (ODI).

In the UI: For You shows the AI explanation under the primary card (others on demand); a catch-up narrates automatically, match-so-far and the post-match report on **Summarise with AI**; an explanation reused from an earlier moment says "As at …"; **Profile** (and onboarding) has a natural-language box ("I follow Kohli and RCB, keep it simple") that proposes changes you confirm or discard, and the watchlist lists only players already revealed in this match.

| Route | Purpose |
|---|---|
| `POST /api/replay/{id}/explanations` | AI explanations (or labelled fallbacks) for up to 4 visible card ids: `{preferences, position, card_ids}` |
| `POST /api/replay/{id}/summary` | F6 summary: `{preferences, position, kind: catch_up\|match_so_far\|post_match, last_seen?, narrate}`; deterministic facts plus optional narration; post-match only after the result |
| `POST /api/personas/interpret` | Natural-language preferences to a proposal (nothing is saved): `{text, current}` |
| `GET /api/replay/{id}/participants?position=N` | Players revealed in this match at N (temporary watchlist) |
| `GET /api/ai/status` | Provider, model, configured/mock flags, counters; no secrets |

## AI usage limits and M9.1 controls

**Public deployment (M9.2):** no provider key and `AI_ENABLED=false`. The 12 bundled prepared genuine records are reused for the guided tour on match 1473458; everything else shows verified deterministic text, labelled as such, and natural-language setup points to the manual settings. Local development keeps dynamic AI with the key in the git-ignored `backend/.env`.

- **Per call:** 12 s timeout, bounded retries, at most 2 concurrent provider calls, one bounded regeneration after a grounding failure, then the verified fallback. The interface never retries AI automatically.
- **Daily budget (application-wide):** `AI_DAILY_ATTEMPTS` (300) and `AI_DAILY_TOKENS` (600,000) in a SQLite ledger at `AI_STATE_PATH`; every attempt, retry and regeneration reserves before the call; resets at 00:00 UTC. When spent, or when the ledger cannot be written, the app shows verified facts labelled "AI limit reached" instead of calling the provider.
- **Persistent cache:** validated genuine AI output is stored in the same file and reused after restarts with no budget use; every stored record is re-checked against task, prompt version, model, dataset build and today's grounding rules. Mock output is never stored as genuine.
- **Prepared narration:** `backend/ai_prepared.json` ships the guided-tour explanations and summaries, so a fresh host shows them without a provider call.
- **Ephemeral storage:** with `AI_STATE_PERSISTENT=false` (or no state path) dynamic generation is disabled; prepared and verified content still works.
- **API protection:** per-client rate limits (429 with `Retry-After`), a 32 KB body limit and a bound on concurrent heavy requests (`app/protection.py`); `TRUSTED_PROXIES` must list the host's proxy range before per-client limits are relied on.
- `GET /api/ai/status` reports the state, budget counters and cache sizes; it never returns the key.
