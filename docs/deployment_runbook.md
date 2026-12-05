# Deployment Runbook (M9.1)

Status: **prepared, not deployed.** Nothing has been provisioned or purchased, and no public URL exists. Hosting (P-013) is still awaiting a decision; section 3 gives the recommendation. M9.2 carries out the deployment once it is approved.

## 1. Architecture as deployed

- **Frontend:** the Next.js app in `frontend/`. Every route is prerendered as static content. The browser calls the API directly at `NEXT_PUBLIC_API_URL`.
- **Backend:** one FastAPI instance, run from `backend/Dockerfile`. It holds:
  - the read-only DuckDB build;
  - the in-process replay and analytics caches;
  - the API protection middleware;
  - the AI provider with its budget ledger and cache.
- **Persistent state:** one SQLite file at `AI_STATE_PATH`. It holds the daily AI budget ledger and the runtime AI cache, and must sit on a persistent disk.
- **Instances:** exactly one backend instance. The ledger, rate limiter and caches are designed for a single instance. Two instances would each enforce their own limits.

## 2. Measured resource needs

The backend was measured in Docker with a 512 MB memory limit and 1 CPU, with AI disabled.

| Measure | Result |
|---|---|
| Memory at startup | 64 MiB |
| Peak memory under load | 320 MiB |
| Load | 2,922 requests from 4 concurrent clients across the four featured matches (feeds for three fans, intelligence and analysis) |
| Errors | 0 |
| Out-of-memory kills | none |
| Latency | p50 112 ms, p95 1.6 s, max 3.6 s |

- **Dataset:** `cricket.duckdb` is 172 MB (171,978,752 bytes). The packaged archive is 40 MB.
- **Image:** `python:3.14-slim` plus DuckDB, FastAPI and uvicorn.
- **Conclusion:** 512 MB is enough for one instance. 256 MB is not recommended.

## 3. Hosting options (P-013, for decision)

Prices and limits come from the providers' official pages, checked on 2026-12-05. Some of those pages contradicted each other, so confirm them on the live pricing pages before purchase.

| Option | Backend | Frontend | Monthly cost | Dynamic AI safe? |
|---|---|---|---|---|
| **Free** | Render Free: 512 MB; sleeps after 15 min idle and takes about 1 min to wake; **no persistent disk** | Vercel Hobby (personal, non-commercial use) | $0 | **No.** Run with `AI_STATE_PERSISTENT=false`: tours use the prepared narration, everything else uses verified text. |
| **Low cost (recommended)** | Render Starter: 512 MB, always on, plus a 1 GB disk ($0.25/GB) | Vercel Hobby | about $7.25 | **Yes,** within the daily budget (section 7). |
| Alternative | Fly.io: a 512 MB shared machine (about $3.69 to $4.39) plus a 1 GB volume ($0.15/GB) | Vercel Hobby | about $4 to $5 | Yes, with the volume holding `AI_STATE_PATH` |
| Alternative | Railway Hobby: $5 plan with $5 usage included; volumes $0.15/GB | Vercel Hobby | $5 or more | Yes, with a volume |
| Not recommended | Google Cloud Run or Hugging Face Spaces: ephemeral disk (Spaces Docker now needs a paid plan) | n/a | $0 or more | Only with the ledger disabled, as in the Free option |

The Free option is safe from runaway cost because it never calls the provider. Any option that calls the provider needs the persistent ledger.

Sources:

- [Render pricing](https://render.com/pricing)
- [Render compute plans](https://render.com/docs/compute-plans)
- [Vercel limits](https://vercel.com/docs/limits)
- [Vercel fair use](https://vercel.com/docs/limits/fair-use-guidelines)
- [Fly.io pricing](https://fly.io/docs/about/pricing/)
- [Railway plans](https://docs.railway.com/pricing/plans)
- [Cloud Run pricing](https://cloud.google.com/run/pricing)
- [Hugging Face Spaces](https://huggingface.co/docs/hub/en/spaces-overview)
- [Gemini pricing](https://ai.google.dev/gemini-api/docs/pricing)
- [Gemini rate limits](https://ai.google.dev/gemini-api/docs/rate-limits)
- [Gemini billing](https://ai.google.dev/gemini-api/docs/billing)

## 4. Secrets

- **The only secret** is `GEMINI_API_KEY`. Set it in the host's secret settings for the backend only.
- **Never** put it in:
  - git;
  - the frontend or any `NEXT_PUBLIC_*` variable;
  - Docker build arguments;
  - logs.
- **Scan result (M9.1):** the key pattern appears nowhere in tracked files or in any commit in the git history. No rotation is required.
- **Rotation:**
  1. Create a new key in Google AI Studio.
  2. Update the host secret.
  3. Restart the backend.
  4. Delete the old key.

## 5. Backend environment

`backend/.env.example` documents every variable. Production values:

| Variable | Value |
|---|---|
| `CORS_ORIGINS` | the exact frontend origin |
| `AI_ENABLED` | `true` |
| `GEMINI_API_KEY` | the secret |
| `AI_STATE_PATH` | `/state/ai_state.sqlite3` |
| `AI_STATE_PERSISTENT` | `true` (`false` on the Free option) |
| `AI_DAILY_ATTEMPTS` | `300` |
| `AI_DAILY_TOKENS` | `600000` |
| `AI_MAX_CONCURRENCY` | `2` |
| `RATE_LIMIT_ENABLED` | `true` |
| `TRUSTED_PROXIES` | see section 8 |

`CRICKET_DB_PATH` and `PORT` are set by the image.

## 6. Frontend environment

- Set `NEXT_PUBLIC_API_URL` to the backend's public HTTPS URL. It is baked in at build time, so changing it needs a rebuild.
- Vercel settings:
  - root directory: `frontend`;
  - framework: Next.js;
  - build and start commands: the defaults.

## 7. AI budget and Gemini billing safeguards

- **Application ledger** (`shared/ai/store.py`):
  - Each provider attempt reserves one attempt and an estimated token count before the call. This covers first tries, retries and regenerations.
  - After the call, the reported usage replaces the estimate.
  - Cache hits cost nothing.
- **Reset:** the ledger day is the UTC calendar day and resets at 00:00 UTC.
- **When the ledger is unreadable or the limit is reached:** no call is made. Users get cached AI text or the verified deterministic text. `/api/ai/status` reports `generation` and today's usage, and shows no secrets.
- **Measured cost:** one complete pass of both guided tours plus two match reports used 20 attempts and 78,283 tokens. At the `gemini-3.5-flash-lite` rates on Google's pricing page ($0.30 per million input tokens and $2.50 per million output tokens), a full daily budget of 600,000 tokens costs well under $1 a day.
- **Provider-side safeguards:**
  - Keep the key on a project at the lowest billing tier. Google applies tier spend caps at the billing account level.
  - Add a Google Cloud budget alert on the billing account.
  - Do not raise the tier for this showcase.

## 8. API protection (KI-043)

- **Where:** `app/protection.py`.
- **What it enforces:**
  - per-client token buckets, answering 429 with `Retry-After`. Sustained rates per minute: general 1,200, heavy 900, AI 60;
  - a 32 KB body limit (413);
  - at most 6 concurrent heavy and AI requests across all clients (503 with `Retry-After`);
  - limiter state bounded to 10,000 clients.
- **Field bounds:** positions, ids, list lengths and the 500-character statement are bounded in the Pydantic contracts.
- **Client identity behind a proxy:** `X-Forwarded-For` is honoured only when the direct peer is in `TRUSTED_PROXIES`.
  - Without it, every visitor behind the host's load balancer shares one bucket. Limits then act per proxy, not per client.
  - In M9.2, confirm the host's proxy range from the access log before setting it. A candidate for Render is the private range its proxy connects from.
  - KI-043 stays open until per-client limiting has been verified on the chosen host.

## 9. Dataset delivery

1. Package: `python -m tools.package_dataset package`. This writes `dist/cricsheet-2026-12-03.s3.zip` (40 MB) and a manifest, and pins `backend/dataset.artifact.json` (SHA-256 `aaf1dc69…`, 171,978,752 bytes, schema 3).
2. Upload the archive as a private release asset or to object storage. It is not committed: `/dist/` is ignored.
3. Build the image with `--build-arg DATASET_URL=<url>`, or mount the folder read-only at `/data`.
4. At start, the container runs `python -m tools.package_dataset verify`. A wrong size or checksum stops it before it serves anything.

Additional rules:

- The database is opened read-only.
- The archive carries the Cricsheet ODC-By attribution in `NOTICE.txt`.
- Do not refresh the archives for deployment.

## 10. Prepared AI narration

- `backend/ai_prepared.json` (24 KB, 12 records) holds genuine provider output for the guided tours:
  - the Kohli arrival, Bumrah's spell and the Kohli v Bumrah matchup;
  - the 7-over checkpoint and Kohli's fifty;
  - Mumbai Indians' chase;
  - Rajesh's catch-up from 379 to 453;
  - both match reports.
- Every record is checked again before use:
  - identity: task, prompt version, provider, model and dataset build;
  - schema;
  - grounding against the live facts.
- A record that fails any check is never shown.
- To rebuild it after a prompt or dataset change:
  1. Run a backend with a fresh `AI_STATE_PATH`.
  2. Play both tours once.
  3. Run `python -m tools.prepare_ai export --state <file>`.

## 11. Build and start

| Part | Commands |
|---|---|
| Backend | `docker build -t creaseiq-api backend`. The container runs `uvicorn app.main:app --host 0.0.0.0 --port $PORT --no-proxy-headers --workers 1` after dataset verification. |
| Frontend | `npm ci && npm run build && npm start`, or Vercel's defaults |

## 12. Health checks

- `/api/health` checks that the process is up.
- `/api/ready` checks that the dataset is open and returns 503 until it is. Use it as the host health check.

## 13. Cold start and availability in the UI

- On a network error or a 502, 503 or 504, the frontend waits on one shared readiness poll for up to 90 seconds, then retries once. This covers the free tier's wake-up delay.
- 429 responses show a "retry in N s" message and are not retried automatically.
- AI states are worded plainly: enabled, switched off, allowance used up, or paused on this host.

## 14. Emergency stop for AI

1. Set `AI_ENABLED=false`.
2. Restart the backend.

The provider is no longer called. Cached and prepared text are still served, and all other features keep working. Setting `AI_DAILY_ATTEMPTS=0` has the same effect.

## 15. Logs and monitoring

- The access log comes from uvicorn.
- AI failures are logged by kind, with the task and short reasons only. Prompts, outputs and the key are never logged.
- Watch `/api/ai/status` for `budget`, `generation` and `failure_kinds`.

## 16. Rollback

- Redeploy the previous image or commit.
- The ledger and runtime cache survive, because the state file stays on the disk.
- Records from an older prompt version are not reused, because every record is keyed by prompt version.

## 17. Smoke test after deploy

1. `/api/ready` returns 200.
2. `/api/ai/status` shows `generation: enabled` (or `ephemeral_storage` on the Free option) and the prepared count is 12.
3. The landing page loads and the dataset figures are shown.
4. Quick highlights run end to end, and the catch-up shows "AI explanation (reused)".
5. A burst of requests from one client gets a 429 with `Retry-After`.
6. Run the Playwright suite against the deployment, with the base URL overridden.

## 18. Browser tests

- Run `cd frontend && npx playwright test`. It starts its own backend on port 8100 (AI off, fresh state) and a production build on port 3200. It never touches a running dev setup.
- It uses the locally installed Chrome.
- There are 19 tests:
  - the landing page, custom setup and the statement with a mocked AI response;
  - recommendations;
  - the quick tour and the restore after leaving it;
  - the full 15-step tour with semantic targets;
  - replay controls, the pinned insight, details and evidence;
  - two fans, alerts and Silent mode;
  - the report and no future leak on rewind;
  - Behind the intelligence;
  - four availability states;
  - four viewport sizes;
  - accessibility basics.

## 19. Persistence and backups

- The state file only holds the budget ledger and the cache, so losing it costs regeneration, not data.
- Back it up only if the budget history matters.

## 20. Scaling limits

- This is a single instance only.
- More traffic means a larger instance, not more instances.
- Running several instances would need a shared ledger and limiter (for example a small database), which is out of scope.

## 21. Not done in M9.1

- No deployment, provisioning, DNS, billing changes, or purchase.
- No authentication (out of scope for the showcase).
- The trusted-proxy range and the Render build-argument behaviour are to be confirmed on the chosen host in M9.2.

## 22. Security checklist (M9.1 status)

| Item | Status |
|---|---|
| Gemini key only in the backend environment (git-ignored `backend/.env` locally, host secret in production); never in `NEXT_PUBLIC_*`, logs, API responses or the image | Verified: `/api/ai/status` returns no key; `.dockerignore` excludes `.env`; key pattern absent from the tree and the full git history, so no rotation is needed |
| No secrets, databases, AI state or recordings tracked | Verified with `git ls-files` and `git check-ignore -v` |
| CORS limited to configured origins (`CORS_ORIGINS`), no wildcard with credentials | Configured; set the exact Vercel origin in M9.2 |
| Rate limits, body cap and expensive-route concurrency (KI-043) | Implemented and tested; per-client limits depend on `TRUSTED_PROXIES` being set to the host proxy range (unverified, M9.2) |
| Input bounds (ids, positions, list and text lengths) | Pydantic contracts and route parameters; 422 on violation (tested) |
| AI spend bounded application-wide, fail-safe when the ledger fails | Implemented and tested; Gemini project-level quota or budget alert to be set by the owner in M9.2 |
| Database read-only at runtime; dataset checksum verified at start | Verified |
| Container runs as a non-root user (uid 10001), single worker, no proxy headers trusted by uvicorn | Configured in `backend/Dockerfile` |
| Error responses do not leak stack traces or secrets; provider failures logged by kind only | Verified by review of the provider logging |
| No authentication, accounts or personal data collected | By design (showcase scope) |
| Not covered | Security headers and CSP for the frontend, dependency audit in CI, WAF or DDoS protection beyond the host's defaults |
