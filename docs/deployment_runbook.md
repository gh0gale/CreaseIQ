# Deployment Runbook (M9.2, completely free deployment)

Status: **deployed** (owner, 2026-12-05). Frontend https://creaseiq-live.vercel.app (Vercel Hobby), backend
https://creaseiq-api.onrender.com (Render Free), dataset
https://github.com/gh0gale/creaseiq-data/releases/download/cricsheet-2026-12-03.s3/cricsheet-2026-12-03.s3.zip.
Verified release: commit `68f89b2` (closure: root redirect, HEAD on `/api/health`, D-061, D-062), on top of the
playback corrections verified at `596254e` (D-060). M9.2 complete (D-062). Total hosting and monitoring cost: zero (P-013, D-058). §4 records the account steps
as they were run; §17 the deployed verification.

## 1. Architecture

- **Frontend:** the Next.js app in `frontend/` on **Vercel Hobby**. Every route is prerendered as static content; the browser calls the API directly at `NEXT_PUBLIC_API_URL`.
- **Backend:** one FastAPI process on **Render Free** (Docker runtime, `backend/Dockerfile`, one instance, one uvicorn worker, no disk). It holds:
  - the read-only DuckDB build, installed into the image at build time;
  - the in-process replay and analytics caches;
  - the API protection middleware and security headers;
  - the AI provider in **cache-only mode**: `AI_ENABLED=false`, no provider key, serving the bundled prepared genuine narration (`backend/ai_prepared.json`) and verified deterministic text.
- **Dataset artifact:** `cricsheet-2026-12-03.s3.zip`, published as a versioned **GitHub Release asset** in a separate public data-only repository (the application repository is private and stays private).
- **State:** none durable. Render Free has an ephemeral filesystem, so `AI_STATE_PERSISTENT=false`; the AI ledger is not relied on for spending control, because the public service has no key and generation is switched off.

## 2. Free-tier limits (official documentation, read 2026-12-05)

| Service | Limit that matters here | Source |
|---|---|---|
| Render Free web service | 0.1 CPU, 512 MB; `plan: free` must be set (omitting it creates a paid instance); spins down after 15 minutes without traffic and takes about a minute to spin up; ephemeral filesystem, no disks; one instance; may be restarted at any time | [render.com/docs/free](https://render.com/docs/free), [blueprint spec](https://render.com/docs/blueprint-spec) |
| Render Hobby workspace | 750 free instance hours a month (exhausted: free services suspended, not billed); 500 pipeline minutes a month; 5 GB outbound bandwidth a month. **With no payment method on the workspace, overages suspend services or builds instead of billing.** Keep the workspace without a payment method. | [render.com/pricing](https://render.com/pricing), [render.com/docs/free](https://render.com/docs/free) |
| Render Docker builds | service environment variables are passed to the build as Docker build arguments; health check must answer 2xx within 5 s; a new deploy must become healthy within 15 minutes | [render.com/docs/docker](https://render.com/docs/docker), [health checks](https://render.com/docs/health-checks) |
| Vercel Hobby | free, no billing cycle; exceeding a limit pauses the feature or project, it is not billed; 100 GB fast data transfer a month; personal, non-commercial use; private repositories owned by a personal account can be connected | [vercel.com/docs/plans/hobby](https://vercel.com/docs/plans/hobby), [limits](https://vercel.com/docs/limits) |
| GitHub Releases | release assets in a public repository download without authentication | — |
| Gemini | not used by the public deployment (no key, generation off) | — |

## 3. Measured at Render Free limits (local Docker, `--cpus=0.1 --memory=512m`, M9.2)

| Measure | Result |
|---|---|
| Container start to `/api/ready` 200 (dataset checksum 5.7 s, imports, DuckDB open) | about 17 s |
| Memory after the guided-tour requests | 125 MiB of 512 MiB (M9.1 peak under sustained load at 1 CPU: 320 MiB) |
| First feed after a cold start | 1.1 s at position 0, 5–6 s at positions 40 and 108; first match feed in a fresh process up to 11 s |
| Warm feed median | about 0.3 s |
| Prepared explanation at position 40 (cold) | 4.8 s; later hits are memory cache hits |
| `/api/ready` while heavy requests run | at most 0.19 s (inside Render's 5 s health-check limit) |
| Provider calls with AI off | 0; 5 prepared hits (2 explanations, catch-up 379→453, 2 match reports) |

Playback and walkthrough on the deployed site (M9.2 corrections, production measured 2026-12-05 before the fix; after
the fix measured locally with 250 ms added to every API call, about the production round trip from the evaluator):

| Measure | Production before | After (local, 250 ms latency) |
|---|---|---|
| Replay events per second at 0.5× / 1× / 2× / 5× | 0.40 / 0.75 / 1.30 / 2.10 | 0.50 / 1.00 / 2.00 / 5.00 |
| Absence stop 379→453 (74 events) incl. catch-up | about 35 s at 2 events/s | 16.5 s |
| Cold first feed of a match, two fans at once (0.1 CPU Docker) | 11.7 s | 6.5 s (single-flight + `DUCKDB_THREADS=1`); about 0.3 s once `WARM_REPLAY` has run (52 s in the background after start) |
| Uncached first feed of a match on Render (both fans) | 19 s | not yet measured after deployment |

The playback driver times each step from when the previous one was sent and, when the round trip exceeds the interval,
advances the events that are due in one request (`/step?count=`, at most 12, never past a walkthrough stop). Each
fan's feed still covers every event since the previous one it saw, so no alert is skipped. Requests stay one in flight.

Expect Render's own spin-up (about a minute) on top of the container start. The frontend waits up to 90 s for `/api/ready`, then offers Retry (§12). Confirm the real figure after deployment.

## 4. Owner actions, in order

Nothing here can be done from this repository; each needs the owner's account. Never paste passwords, tokens or keys into chat.

1. **Approve and publish the data artifact** (public redistribution under ODC-By, §9).
   1. On GitHub, create a new **public** repository under your personal account, for example `creaseiq-data`. Do not push the application code to it.
   2. Add `dist/data-release/README.md` from this machine as its README (it carries the attribution, licence, identity and checksums).
   3. Create a release with tag `cricsheet-2026-12-03.s3`, title `cricsheet-2026-12-03.s3`, and attach `dist/cricsheet-2026-12-03.s3.zip` (40,118,114 bytes).
   4. Copy the asset link. It has the form `https://github.com/<you>/creaseiq-data/releases/download/cricsheet-2026-12-03.s3/cricsheet-2026-12-03.s3.zip`. Use this version-specific link, never a `latest` link.
2. **Approve the M9.2 commit**, then commit and push the changes listed in the M9.2 report to `main` of the private application repository.
3. **Render (backend).**
   1. Sign up at render.com with GitHub. Do **not** add a payment method.
   2. Install the Render GitHub app with access to the private application repository only.
   3. New → Blueprint → select the repository and branch `main`. Render reads `render.yaml` and shows one service, `creaseiq-api`, plan **Free**, no disk. Cancel if any other plan or a disk appears.
   4. When asked for the `sync: false` values, set `DATASET_URL` to the link from step 1.4 and `CORS_ORIGINS` to the planned Vercel origin. This is only a first guess: step 5 must replace it with the real one, or every browser request is blocked.
   5. Apply. The first build downloads and verifies the dataset; the log must show `dataset verified` twice (build and start). Copy the service URL, for example `https://creaseiq-api.onrender.com`.
   6. Open `<service URL>/api/ready` in a browser: it must show `{"ready":true,...}`.
4. **Vercel (frontend).**
   1. Sign up at vercel.com with GitHub on the Hobby plan. Do not start a Pro trial.
   2. Add New → Project → import the private repository. Root Directory: `frontend`. Framework: Next.js. Build settings: defaults.
   3. Environment variable `NEXT_PUBLIC_API_URL` = the Render service URL from step 3.5 (no trailing slash). Deploy.
   4. Settings → Deployment Protection: make sure the production domain is public (Vercel Authentication may stay on for previews only). Open the production URL in a private window: it must load without a Vercel login.
5. **CORS (required).** In Render → creaseiq-api → Environment, set `CORS_ORIGINS` to the exact origin shown in the Vercel address bar, scheme included, no trailing slash, no quotes (deployed value: `https://creaseiq-live.vercel.app`). Several origins are comma-separated. Save and let Render redeploy. Check: `curl -i -H "Origin: <origin>" <service URL>/api/ready` must show `access-control-allow-origin: <origin>`. Without that header the browser drops every response and the page shows the startup-timeout notice even though the API is up.
6. **Proxy observation (KI-043).** In Render, set `LOG_CLIENT_ADDRESSES=true`, save, open `<service URL>/api/ready` twice from one browser and once from a phone on mobile data, then copy the three `client address:` log lines into the M9.2 thread (they hold IP addresses; share only with the reviewer). Then delete the variable. The trusted range is decided from those lines (§8).
7. **Send the two URLs** (frontend and backend) back for the deployed verification (§17).

## 5. Backend environment (Render)

| Variable | Value | Purpose | Required | Sensitive |
|---|---|---|---|---|
| `DATASET_URL` | version-specific release asset URL (§4.1) | Docker build argument: the dataset installed and verified into the image | yes | no |
| `CORS_ORIGINS` | exact Vercel production origin | the only browser origin allowed to call the API | yes | no |
| `AI_ENABLED` | `false` | no new provider calls on any route (F1, F5, F6, retries, regenerations) | yes | no |
| `AI_PROVIDER` | `gemini` | identity of the prepared records (must match them) | yes | no |
| `AI_MODEL` | `gemini-3.5-flash-lite` | identity of the prepared records (must match them) | yes | no |
| `AI_STATE_PERSISTENT` | `false` | the filesystem is ephemeral; generation stays off even if a key were added | yes | no |
| `RATE_LIMIT_ENABLED` | `true` | API protection | yes | no |
| `TRUSTED_PROXIES` | empty until §8 is done | which peers may supply `X-Forwarded-For` | no | no |
| `DUCKDB_THREADS` | `1` | one DuckDB thread: cold first feed at 0.1 CPU 15.8 s to 10.2 s (§3) | no | no |
| `WARM_REPLAY` | walkthrough moments (`render.yaml`) | background precompute after start, server cache only (§3) | no | no |
| `LOG_CLIENT_ADDRESSES` | unset (`true` only during §4.6) | logs the proxy chain for `/api/ready` | no | logs contain IP addresses |
| `GEMINI_API_KEY` | **not set** | — | must be absent | yes |

Set by the image, not on Render: `CRICKET_DB_PATH=/data/cricket.duckdb`, `AI_STATE_PATH=/state/ai_state.sqlite3`, `PYTHONPATH=/app`. Render sets `PORT` (default 10000); the container binds `0.0.0.0:$PORT`. Defaults kept: rate limits per client per minute 1,200 general, 900 heavy, 60 AI; 32 KB bodies; 6 concurrent heavy requests; `AI_PREPARED_PATH` = the bundled `ai_prepared.json`. DuckDB runs with its defaults on one read-only connection; no tuning was needed at 512 MB.

## 6. Frontend environment (Vercel)

| Variable | Value | Purpose | Sensitive |
|---|---|---|---|
| `NEXT_PUBLIC_API_URL` | the Render service URL | API origin, baked in at build time (a change needs a redeploy) | no (public by design) |

No other variable; no secret ever goes into a `NEXT_PUBLIC_*` variable. Security headers come from `next.config.ts`.

## 7. Public AI mode (cache-only)

- `AI_ENABLED=false` and no key: `AIProvider.generation()` returns `disabled` and no route can reach the transport. Verified with the production image: `calls: 0`, budget `attempts_used: 0`.
- The 12 prepared records are served when a request's identity (task, prompt version, provider, model, dataset build, and the card, fan and interval inside the key) matches, and they pass schema and grounding checks against today's facts. They cover the guided tour on IPL match 1473458: Kohli's arrival, Bumrah's spell, Kohli v Bumrah, the 7-over checkpoint, Kohli's fifty, Mumbai's chase, Rajesh's catch-up 379→453, and both match reports (KI-055).
- Everything else shows verified deterministic text labelled as such ("AI explanation (reused)" versus "verified facts").
- Natural-language preference setup shows that it is switched off on the public demo and points to the manual settings, which work in full.
- Local development keeps dynamic AI: `backend/.env` (git-ignored) still holds the key and `AI_ENABLED=true`; nothing in the deployment reads it (`.dockerignore` excludes `.env`).
- Emergency rule: never set `GEMINI_API_KEY` on Render or Vercel.

## 8. API protection on Render (KI-043)

- Enforced by `app/protection.py`: per-client token buckets (429 with `Retry-After`), a 32 KB body limit (413), at most 6 concurrent heavy requests (503 with `Retry-After`), limiter state bounded to 10,000 clients, Pydantic bounds on every field and replay position.
- **Client identity.** Render's documentation does not describe its proxy addresses or forwarded headers. Until observed, `TRUSTED_PROXIES` stays empty: forwarded headers are never trusted (spoofing has no effect), and every visitor arriving through the same Render proxy address shares one bucket. With a handful of evaluators the general limit (1,200 a minute, burst 120) is far above normal use; a shared 429 is possible only under heavy simultaneous use.
- **To enable per-visitor limits:** from the §4.6 log lines, if the `peer` is a private address and the real client appears as the right-most `x-forwarded-for` entry, set `TRUSTED_PROXIES` to the smallest range covering the observed peers (for example `10.0.0.0/8`). Then check: a request with a forged `X-Forwarded-For: 203.0.113.9` must still resolve to the real address (the right-most untrusted entry is used). If the chain does not look like that, leave it empty and keep KI-043 open.

## 9. Dataset artifact

- Identity (`backend/dataset.artifact.json`): build `cricsheet-2026-12-03.s3`, schema 3, snapshot `cricsheet-2026-12-03`; `cricket.duckdb` 171,978,752 bytes, SHA-256 `aaf1dc6923b9ecc25c642cf2874208c3a7f9de00a08c3de637977e41e9512f4d`; archive `cricsheet-2026-12-03.s3.zip` 40,118,114 bytes, SHA-256 `d290381afe5430acaea5a1856de094c75b9666ef453e53b5789537d89fa28814`; 7,530 matches, 2,512,539 deliveries, 5,699 players.
- Contents (checked): `cricket.duckdb`, `build_info.json`, `NOTICE.txt` only; no state, secrets or local files.
- Licence: Cricsheet match data and the People Register are under the Open Data Commons Attribution License 1.0 ([cricsheet.org/licensing](https://cricsheet.org/licensing/), [register](https://cricsheet.org/register/)). Redistribution of derived databases is allowed with attribution and the licence named; `NOTICE.txt` and the data README carry both.
- Build-time install: `python -m tools.package_dataset install --url $DATASET_URL --dest /data` accepts only `https://`, streams the download, stops above the pinned size, checks the archive SHA-256, extracts only the three expected files by base name, and verifies the database. Any mismatch fails the build.
- Start: `python -m tools.package_dataset verify` runs again before uvicorn starts; `/api/ready` answers 503 until the database is open.
- The archives are never refreshed for deployment; repackage only with `python -m tools.package_dataset package` from the same build.

## 10. Prepared AI narration

- `backend/ai_prepared.json`: 12 records (9 explanations at `f5.explain.5`, 1 catch-up and 2 match reports at `f6.summary.6`), `gemini-3.5-flash-lite`, dataset `cricsheet-2026-12-03.s3`, all source `ai`, no mock output. Verified in the production image with AI off and no key.
- Not expanded in M9.2 (owner decision, D-058). No provider calls were made in M9.2.

## 11. Build and start

| Part | How |
|---|---|
| Backend | Render builds `backend/Dockerfile` with `DATASET_URL` as a build argument. Local equivalent: `docker build --build-arg DATASET_URL=<url> -t creaseiq-api backend`. The container runs `uvicorn app.main:app --host 0.0.0.0 --port $PORT --no-proxy-headers --workers 1` as uid 10001 after dataset verification. |
| Frontend | Vercel default for Next.js (`npm install`, `next build`); locally `npm ci && npm run build && npm start`. |

Deploys are manual (`autoDeployTrigger: off`) to save pipeline minutes; use Render's Manual Deploy after a push.

## 12. Cold start and availability in the UI

- On a network error or a 502, 503 or 504, every request waits on one shared poll of `/api/ready` (every 3 s, at most 90 s), then retries once.
- While it waits, the page shows "Starting the demo server. Free hosting sleeps when idle, so the first visit can take about a minute." If the server is not ready in time it says so and offers **Retry** (reload). There is no automatic loop beyond that and no keep-alive service.
- 429 shows "retry in N s" and is not retried automatically.

## 13. Health checks

- `/api/health` (GET or HEAD): liveness only. Returns `{"status":"ok"}` from the process with no database, replay,
  AI or warm-up work and no operational detail; for external uptime monitoring.
- `/api/ready` (GET): readiness. 200 once the dataset is open and verified, 503 with a reason before; Render's health
  check path (`render.yaml`) and the frontend's wake poll. Not changed by the root redirect.
- `/` (GET or HEAD): 307 to the app, the first `CORS_ORIGINS` entry (server configuration only; 404 if none is set).
  Temporary, so a later domain change is not cached. Only the root is redirected; `/api/*`, `/docs`, `/redoc` and
  `/openapi.json` are unchanged.

## 14. Emergency stop

- Public AI is already off. To take the API down, suspend the Render service; the frontend then shows the startup notice and Retry.

## 15. Logs and monitoring

- Render's log view shows the uvicorn access log and the start-up verification. AI failures (none expected with AI off) are logged by kind only.
- `/api/ai/status` shows `generation: disabled`, `calls: 0` and the prepared count (12).
- `WARM_REPLAY` logs `warm-up done in N s` once after each start (§3).

### External availability monitoring (UptimeRobot Free, owner action)

Status: **created by the owner** (2026-12-05, D-062), as configured below. Claude has no access to the UptimeRobot
dashboard; the monitor's state is the owner's to check.

| Setting | Value |
|---|---|
| Plan | Free (50 monitors, 5-minute interval, no card) |
| Monitor type | HTTP(s) |
| Friendly name | CreaseIQ Backend |
| URL | `https://creaseiq-api.onrender.com/api/health` (not `/`, not the Vercel site) |
| Monitoring interval | 5 minutes |
| Request method | default (HEAD) works once D-061 is deployed; GET also works (Advanced settings) |
| Alert contact | the owner's account email |
| Everything else | defaults (2xx/3xx count as up; 30 s timeout; retries before a down alert) |

Facts behind it (official pages read 2026-12-05):
- UptimeRobot HTTP monitors send HEAD by default and switch to GET on the first retry; 2xx and 3xx count as up; the
  Free plan allows commercial use (help.uptimerobot.com, uptimerobot.com/pricing).
- Render spins a free web service down after 15 minutes without inbound HTTP traffic; waking takes about a minute;
  750 free instance hours per workspace per calendar month, shared by all free services in the workspace; when they
  run out, Render suspends all free web services until the next month; Render may restart a free service at any time
  (render.com/docs/free). Render's free-tier page and acceptable-use policy say nothing about uptime monitors; the
  policy forbids unreasonable load. One request every 5 minutes is ordinary monitoring traffic.
- A 5-minute monitor keeps this service awake, so it uses about 720–744 hours a month on its own: close to the
  workspace's 750. **Any other free Render web service in the same workspace would then run out of hours**, and all of
  them would be suspended until the next month. Use the monitor only if this is the workspace's only free web service,
  or pause it when another free service is needed.
- Monitoring is not a dependency: the app still handles a sleeping or restarting backend with the startup notice,
  the bounded 90 s readiness poll and Retry (§12). Restarts and suspension stay possible. No self-pinging, scheduled
  keep-alive job or traffic generator is used, and rate limits apply to the monitor like any client.

### Branding and link previews (M9.3, D-064)

- Static only: `app/favicon.ico`, `app/icon.svg`, `app/apple-icon.png` and `public/og.png` are served by Vercel with the prerendered HTML. Link previews need no JavaScript, no API, no dataset and no Gemini, so they work while Render sleeps.
- Metadata uses `metadataBase` https://creaseiq-live.vercel.app: `og:image` and `twitter:image` resolve to https://creaseiq-live.vercel.app/og.png (1200x630, PNG), `twitter:card` is `summary_large_image`, the home page has a canonical link.
- Deploy: a frontend change only (Vercel redeploys on push to `main`). No Render redeploy.
- Check after deploy: `curl -sI https://creaseiq-live.vercel.app/og.png` (200, `image/png`), the same for `/favicon.ico`, `/icon.svg`, `/apple-icon.png`; `curl -s https://creaseiq-live.vercel.app/ | grep -E 'og:|twitter:|canonical'` (production origin only, no localhost).
- Verified on the deployed site at commit `9bb7b7c` (2026-12-05): all four assets 200 with the right type (`og.png` 1200x630), metadata and canonical on the production origin only, no localhost. Third-party preview caches not checked.
- Platforms cache previews. To refresh or test: the Facebook Sharing Debugger ("Scrape Again"), the LinkedIn Post Inspector, and for WhatsApp or Slack a URL variant such as `https://creaseiq-live.vercel.app/?v=2`. Previews already shown in old messages do not change.

### Frontend and backend release (M9.4, D-068)

- M9.4 changed both services. The backend feed sends evidence values at every depth. The new frontend builds its glance wording from them; on an older backend it falls back to the first headline sentence. The older frontend shows the extra values only in its Evidence panel. Either order is safe, and a short mismatch is harmless.
- Order used: push to `main`. Vercel deploys the frontend automatically and Render serves the same commit. Render's blueprint sets manual deploys; see the note under §17. Rollback: Vercel "Promote" the previous deployment first, then Render "Rollback" if needed (§16).
- Check after release: a feed at Simple depth carries `values` on usable evidence and `uncertainty: null`; `/api/ai/status` still shows generation disabled, prepared 12, calls 0.
- Verified at commit `53e9d83` (2026-12-06): see §17 and the validation log.

## 16. Rollback

- Render: Rollback to the previous deploy in the dashboard. Vercel: Promote the previous deployment. Nothing is stored between deploys.

## 17. Deployed verification (after §4)

1. `/api/ready` 200; `/api/ai/status` shows `enabled: false`, `configured: false`, `generation: disabled`, store prepared 12, `calls: 0`.
2. Response headers: `x-content-type-options`, `x-frame-options`, `referrer-policy`; `access-control-allow-origin` only for the Vercel origin.
3. Quick highlights end to end, with the catch-up and match reports labelled "AI explanation (reused)".
4. Full walkthrough, custom fan, other formats, evidence, stream, two phones, score app, mobile.
5. A cold start after 15 idle minutes: time to first page data, then another tour. **Not yet verified** (stopped at
   the owner's request): with no visit for 16 minutes or more, open the site and time the startup notice, read
   `warm-up done in N s` and the memory graph in Render, then run Quick highlights.
6. Probe: `python <probe> https://<api> https://<frontend>` (the M9.2 probe script; no load test).
7. Afterwards `/api/ai/status` still shows `calls: 0`.

Results on the deployed site (Playwright in Chrome and direct API calls, 2026-12-05):
- Commit `3104dfa` + CORS correction: initial requests, readiness, dataset, presets and replay load; no CORS errors.
- Commit `596254e` (D-060): replay events per second 0.50 / 1.00 / 2.00 / 4.90 at 0.5× / 1× / 2× / 5×, speed changes
  apply while playing; two-phone stop Done at 9.8 s (both 94/1 after 8.4 overs; Aarav Kohli 51 off 29, Rajesh the
  8-over checkpoint; Aarav alerted at 45 and 50, Rajesh not); absence 379→453 in 17.4 s with the 33-ball catch-up
  (84/3 → 159/4) and its reused AI narration; visitor speed restored; `calls: 0`; no failed requests or console errors.
- The browser suite run against the deployed site: 16 of 20 passed as written, including the full 15-stop walkthrough;
  of the other 4, one is the expected AI-label difference (production serves prepared AI, labelled "AI explanation
  (reused)", where the test expects the local AI-off label), and three are network-dependent interaction differences
  (clicks faster than the 250 ms round trip coalesce, KI-056, KI-057) that passed with clicks 0.9 s apart. Custom fan by manual search, recommendations, the IPL,
  T20I and ODI scenarios, evidence with source matches (all before the replay match), mobile 390×844: passed.
- Commit `68f89b2` (D-062): GET and HEAD `/` 307 with `location: https://creaseiq-live.vercel.app/`; GET and HEAD
  `/api/health` 200; `/api/ready` 200 ready with `cricsheet-2026-12-03.s3`; the app origin gets
  `access-control-allow-origin`, another origin does not; preflight 200; frontend 200; `/api/ai/status` generation
  disabled, not configured, 12 prepared records, 0 calls and attempts; `count=999` on `/step` rejected with 422.
- Cold start after idle: not verified (step 5); accepted as a known limitation (D-062).

M9.4 release, commit `53e9d83` (2026-12-06; production smoke in headless Chrome and direct API calls, plus the owner's own iPhone test before release):
- Vercel served the new frontend; the JavaScript contains the new strings. Render served the new feed payload: values on all 8 evidence references at Simple and Balanced depth, `uncertainty` null below Advanced. Claude did not trigger the Render deploy. Although `render.yaml` sets manual deploys, the new payload was live within minutes of the push, so check the service's auto-deploy setting in the dashboard.
- `/api/health` 200, `/api/ready` ready (`cricsheet-2026-12-03.s3`), root 307 to the app. CORS allows only the Vercel origin. Security headers present.
- `/api/ai/status`: `enabled: false`, `configured: false`, generation disabled, prepared 12, calls 0, attempts 0, failures 0, before and after the smoke run.
- Phone emulation at 390 px, with no failed requests and no page errors:
  - One fan: app header, glance with its "Past record" source line, no overflow.
  - Alert banner does not overlap the score.
  - Stadium view: no overflow.
  - Guided comparison at 94/1: Aarav "Kohli: 51 off 29", Rajesh "After 8 overs: 85/1".
  - Catch-up appears.
  - Highlights tour runs 1/6 to 6/6.
- Desktop at 1440 px: one and two phones, no overflow.
- Favicon, icon, touch icon and `og.png` are byte-identical to the repository. Title, canonical link and `og:image` are unchanged.
- Rate limiting: `RATE_LIMIT_ENABLED=true` in `render.yaml` is unchanged and the service's environment was not edited. Not exercised live, to avoid loading production.

## 18. Browser tests

- `cd frontend && npx playwright test` starts its own backend on port 8100 (AI off, fresh state) and a production build on port 3200 (`.next-e2e`). 20 tests: landing, custom setup (mocked AI and public AI-off wording), recommendations, quick and full tours, replay, evidence, two fans and Silent mode, report and rewind, Behind the intelligence, four availability states including the startup notice, four viewports, accessibility basics.

## 19. Scaling limits

- One free instance by design. More traffic would need a paid instance; that requires a new decision (zero-cost requirement, D-058).

## 20. Security checklist (M9.2)

| Item | Status |
|---|---|
| No provider key on Render or Vercel; public generation off | Configured (`render.yaml`, §5); verified in the production image: no key in the environment, `calls: 0` |
| No secret in the image or the frontend bundle | `.dockerignore` excludes `.env`; image scanned for the key pattern: none; frontend has only `NEXT_PUBLIC_API_URL` |
| No secrets, databases, AI state or recordings tracked | Verified with `git ls-files` and `git check-ignore -v` |
| CORS limited to the production origin | `CORS_ORIGINS`, GET and POST only, no credentials |
| Security headers | API: `nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy: no-referrer`. Frontend: `nosniff`, `DENY`, `strict-origin-when-cross-origin`, a restrictive `Permissions-Policy`. No CSP: Next.js inline bootstrap scripts need per-request nonces, which a static prerendered site cannot carry; a CSP without them would break the page (accepted residual) |
| Dataset read-only, checksum-verified at build and start | Verified (read-only mount and `/data` owned by root in the image; DuckDB opened read-only) |
| Non-root container, one worker, proxy headers not trusted by uvicorn | Verified (`uid=10001(app)`) |
| No stack traces or future replay information in responses | Error handlers return short messages; the API never exposes the final position or later deliveries |
| Dependency audit | `npm audit`: 0 vulnerabilities; `pip-audit` on the exported runtime requirements: no known vulnerabilities |
| Root redirect | Target from server configuration only; Host, forwarded headers and query strings are ignored (tested) |
| Monitoring endpoint | `/api/health` returns only `{"status":"ok"}` |
| Proxy logging | `LOG_CLIENT_ADDRESSES` is not in `render.yaml` and defaults off; owner to confirm it is absent in the dashboard |
| Not covered | WAF or DDoS protection beyond Render's and Vercel's defaults; per-visitor rate limits (KI-043: the API is reached through Cloudflare and Render's proxy, whose addresses are undocumented and were not observed) |
