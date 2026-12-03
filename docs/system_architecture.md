# System Architecture and Technology — P5

Status: approved on 3 December 2026 (D-039). The **Deviations** section below records what changed during M1.

## Shape

The system is a **modular monolith**: one backend API, one frontend, and separate logical intelligence components (I1–I8) inside the backend. It has:
- no microservices or message broker;
- no production authentication;
- no external vector database.

```
Browser (Next.js app)
  │  persona and replay session state live in the browser (Zustand from M5)
  │  HTTPS, JSON, typed contracts
  ▼
FastAPI backend (Python)
  ├─ app/          HTTP layer: health, catalogue, dataset info; later replay and intelligence routes
  ├─ pipeline/     acquire → normalise → build (offline, CLI)
  └─ (M2+)         engine/ (I1–I2), context/ (I3–I4), intelligence/ (I5–I6), feed/ (I7), ai/ (I8)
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
| Node | Node.js 24.16, npm 11.13 | — | — |

### Approved but deferred

These are not installed yet. Each will be added in the milestone that first needs it, to avoid installing dependencies early:

| Dependency | Milestone that first needs it |
|---|---|
| shadcn/ui, Lucide | M7 |
| Zustand | M5 |
| Recharts | M4 or M7 |
| Playwright | M7–M9 |

## Deviations from the proposed stack

| Item | Deviation | Reason |
|---|---|---|
| Polars | Not used | `polars` 2.2.0 hung on import on this Windows/Python 3.14 machine (it blocked for minutes). DuckDB alone handles NDJSON-to-Parquet conversion and every query. "Polars where useful" can be revisited if a later need arises. |
| `.venv` launchers | Run as `python -m pytest` and `python -m uvicorn` | Windows Application Control blocks the `.venv\Scripts\*.exe` launchers on this machine. |
| shadcn/ui, Lucide, Zustand, Recharts | Deferred (see above) | They are not needed for the M1 development interface. |

## Deployment (conditional)

- **Candidates:** Vercel for the frontend, and Render or an equivalent service for the backend. The final choice depends on the measured dataset size, resources and budget.
- **Measured in M1:**
  - the build directory is 126 MB (the DuckDB file is 112 MB including primary-key indexes; Parquet is 9.3 MB);
  - a clean build takes about 28 s;
  - API queries take 2–35 ms locally.
- **Deployment options:** ship the prebuilt read-only DuckDB file with the backend image, or rebuild it from Parquet at deploy time. Either way, no runtime writes are needed.
