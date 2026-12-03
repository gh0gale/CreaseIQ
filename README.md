# Personalised AI Cricket Companion

Dream11 internship assignment. A replay-based product showcase of a personalised, proactive cricket companion for
IPL, men's T20I and men's ODI. The product is described in [docs/](docs/). Current state: **M1 Application and data
foundation**. See [docs/implementation_roadmap.md](docs/implementation_roadmap.md).

## Requirements

- Python 3.14 and [uv](https://docs.astral.sh/uv/) 0.11 or later
- Node.js 24 and npm 11
- About 200 MB of free disk space for the raw archives and one analytical build

## Repository layout

```
backend/    FastAPI API (app/), data pipeline (pipeline/), tests, dataset.lock.json (pinned sources)
frontend/   Next.js + TypeScript + Tailwind development UI
docs/       Product requirements and P2–P6 design documents
research/   P2 exploratory scripts (data git-ignored)
data/       Git-ignored: raw/<snapshot>/ archives and builds/<version>/ analytical stores
```

## Data setup (one-time)

Run these commands from `backend/`:

```bash
uv sync                                        # install locked Python dependencies

# 1. Acquire the pinned Cricsheet snapshot (verifies SHA-256 against dataset.lock.json).
uv run python -m pipeline.acquire              # downloads any missing file and refuses one that does not match the pin
#   If upstream has changed since the pin, restore the audited copies instead:
#   uv run python -m pipeline.acquire --from-dir ../research/p2/data/raw
#   To adopt the latest upstream data INTENTIONALLY (rewrites dataset.lock.json; review and commit it):
#   uv run python -m pipeline.acquire --refresh

# 2. Build the versioned analytical store (about 30 s). This is idempotent; add --force to rebuild.
uv run python -m pipeline.build
```

The build writes `data/builds/<snapshot>.s<schema>/` containing `parquet/`, `cricket.duckdb` and `build_info.json`.
The schema is defined in [backend/pipeline/schema.sql](backend/pipeline/schema.sql).

## Run locally

```bash
# Terminal 1: API on http://127.0.0.1:8000 (OpenAPI docs at /docs)
cd backend && uv run python -m uvicorn app.main:app --port 8000

# Terminal 2: UI on http://localhost:3000
cd frontend && npm ci && cp .env.example .env.local && npm run dev
```

Use `python -m …` rather than the `.venv` launcher executables. Some Windows Application Control policies block those executables.

## Checks

```bash
cd backend && uv run python -m pytest -q && uv run ruff check app pipeline tests
cd frontend && npx tsc --noEmit && npm run lint && npm run build
```

## API (M1)

| Route | Purpose |
|---|---|
| `GET /api/health` | Liveness check |
| `GET /api/ready` | Returns 200 when the analytical build is loaded, otherwise 503 with instructions |
| `GET /api/dataset` | Build version, sources, checksums, licence, attribution, counts per competition |
| `GET /api/matches` | Match catalogue. Filters: `competition` (repeatable), `season`, `team_id`, `q`, `date_from`, `date_to`, `replay_available`; paginated with `page` and `page_size` (maximum 100) |
| `GET /api/matches/{match_id}` | Pre-match metadata only; the result is hidden |
| `GET /api/players?q=` | Player search (at least 2 characters), with match counts per competition |
| `GET /api/teams?q=` | Team search, including former franchise names |

## Data licence and attribution

Ball-by-ball data and the player and venue register come from [Cricsheet](https://cricsheet.org) under the
[Open Data Commons Attribution License (ODC-By) 1.0](https://opendatacommons.org/licenses/by/1-0/). Each match archive's
`LICENSE.txt` and `README.txt` are preserved unmodified in the raw snapshot. All totals cover the available ball-by-ball
data only. They are not official career or competition records.
