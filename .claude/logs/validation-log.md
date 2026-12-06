# Validation Log

Record only commands actually run and results actually observed.

---

## 2026-12-03 — M0 initialisation (lightweight check)

- **Scope:** Presence, organisation and internal consistency of initialisation files. No application code exists, so no tests apply.
- **Checks run (bash):**
  - Listed all non-git files: 22 files present (3 docs, `CLAUDE.md`, `.gitignore`, 6 rules, 3 skills, 3 agents, 4 context, 2 logs).
  - Frontmatter check: every `SKILL.md` and agent file starts with `---` and has a `name:` field — 6/6 OK.
  - Markdown links in `CLAUDE.md` resolved against the filesystem — 0 missing.
  - Backtick paths to `.claude/*.md` and `docs/*.md` across `CLAUDE.md` and `.claude/` — one missing (`validation-log.md`), fixed by creating this file.
  - Secret/personal-data scan (`api key`, `password`, email patterns) over `CLAUDE.md` and `.claude/` — no matches.
  - `git status --short` — all files untracked; no commits made.
- **Not checked:** Whether this IDE environment auto-loads `.claude/rules`, skills and agents. That is confirmed only when a new session lists them (manual step).
- **Issues found:** 1 (missing log file), resolved.
- **Result:** Pass.

---

## 2026-12-03 — P1 documentation integration (lightweight check)

- **Checks run (bash):** Markdown links in `CLAUDE.md` resolve (0 missing); backtick `.claude/*.md` and `docs/*.md` paths across `CLAUDE.md` and `.claude/` resolve (0 missing); every D-/P- ID referenced in `status.md` and `known-issues.md` is defined in `decisions.md` (0 undefined).
- **Result:** Pass. No tests apply (no application code).

---

## 2026-12-03 — P2 exploratory audit (lightweight sanity checks)

- **Commands:** `python research/p2/scripts/load.py` (7,530 matches, 2,512,539 deliveries, 0 parse errors); `coverage.py`; `analytics.py` sanity section; `candidates.py`.
- **Results:** 0 of 8,866 standard T20 innings exceed 120 legal balls; target = first-innings total + 1 in 6,974/6,994 non-DLS matches (20 mismatches); 26 T20 and 14 ODI bowler-innings exceed quota; 0 innings with more than 10 falls; 0 run-outs credited to bowlers; 0 unresolved player registry IDs; 0 duplicate match IDs (186 same-day T20I double-headers verified as distinct by content).
- **Not checked:** external cross-validation of player career totals against another source (not done to avoid scraping).
- **Result:** Findings credible for feasibility purposes; anomalies recorded as KI-015.

---

## 2026-12-03 — M1 milestone check

- **Acquisition:** `python -m pipeline.acquire --from-dir ../research/p2/data/raw` imported 7 files, all SHA-256 equal to the P2 report; re-run reports all present/verified; deleting `ipl_json.zip` and re-running fetched it from Cricsheet and it matched the pinned checksum. `--refresh` and the mismatch path not run (would replace the audited pin).
- **Build:** `python -m pipeline.build --force`: 27.6 s; 7,530 matches (IPL 1,243 / T20I 3,660 / ODI 2,627), 2,512,539 deliveries — identical to P2. Replay-eligible 1,177 / 3,256 / 2,099 — identical to P2 standard counts. Players per competition 809 / 4,839 / 2,026 — identical to P2. Quality checks all 0 (orphan deliveries, matches without deliveries, unresolved people, delivery players missing from Register, missing venue ids, unknown team ids). 5,699 players (5,682 listed participants + 17 referenced only as fielders/replacements). Re-run without `--force` keeps the existing build.
- **Size:** build dir 126 MB (cricket.duckdb 112 MB incl. PK indexes; Parquet 9.3 MB).
- **Difference from P2:** "method" exclusion count 378 vs 375 reported as "D/L method" in P2 (P2 table counted D/L only; 3 matches use other methods). Eligibility totals unchanged.
- **Backend tests:** `python -m pytest -q` — 11 passed (5 normalisation rules, 6 API incl. outcome-leakage key scan, counts, pagination, validation, 503 when not ready). `ruff check` — pass.
- **Frontend:** `tsc --noEmit`, `npm run lint`, `npm run build` — pass.
- **Integration:** uvicorn + `next start`; `/api/ready` 200; CORS header for http://localhost:3000, none for foreign origin; browser check: catalogue loads 7,530 matches, IPL filter → 1,243, match metadata shows "Result hidden", player search "Jadeja" returns counts; no console errors.
- **Latency (127.0.0.1, warm, 3 runs):** health 1.5 ms; matches page 8 ms; filtered search 6–31 ms; players 20–35 ms; teams 10 ms; dataset 7 ms; match detail 5–26 ms. (`localhost` via curl adds ~200 ms IPv6 fallback.)
- **Not run:** Playwright (deferred), load testing, deployment.

---

## 2026-12-03 — M2 milestone validation

- **Build:** `python -m pipeline.build --force` (schema 2): 31.5 s total, derive step 2.5 s; 182.3 MB build dir (DuckDB 164.7 MiB). Growth vs M1 +56 MB: delivery_context ≈ 50 MB, over_summaries 5.2, batting_innings 2.1, bowling_innings 1.0, player_appearances 1.0, phase_aggregates 0.5 (DuckDB block estimate). Quality checks all 0. Replay-eligible IPL 1,177 / T20I 3,253 / ODI 2,099.
- **Dataset-wide consistency (`python -m engine.consistency`):** 7,530 matches in 137.4 s (18.2 ms/match). Python engine and SQL derived tables agree on every innings total, batting line (position, runs, balls, 4s, 6s, dots, out) and bowling line (legal balls, runs, wickets, dots, overs). Recorded-target and margin checks: 3 source disagreements (T20I 1457218 target 169 vs 166+1; 1491604 by 8 wickets vs 6 in hand; 1495657 by 46 runs vs 45). All three reclassified `source_inconsistency`; after the rebuild 0 discrepancies among replay-eligible matches.
- **Representative matches (final state from engine):** IPL 1473458 RCB 221/5 (20) v MI 209/9 (20), target 222, RCB won by 12 runs; Kohli 67 (42), Patidar 64 (32); Krunal Pandya 4/45. IPL 1473489 RCB 213/5 v CSK 211/5, target 214, RCB won by 2 runs; Mhatre 94 (48), Jadeja 77* (45); impact players Suyash Sharma and S Dube revealed at their recorded deliveries. T20I 1512772 India 253/7 v England 246/7, target 254, India won by 7 runs; Samson 89 (42), Bethell 105 (48). ODI 1466426 Australia 264 all out (49.3) v India 267/6 (48.1), target 265, chase ended target_reached, India won by 4 wickets; Kohli 84 (98), Shami 3/48. Recorded targets equal first-innings total + 1 in all four; result margins match the reconstruction (source cross-check above).
- **Leakage sweep:** every position of the four matches (2,732 states): no result before the final event; no non-starter (substitute) named before their recorded involvement; over summaries contain exactly the deliveries up to the position. 0 violations.
- **Tests:** `python -m pytest -q` 24 passed (engine conventions, overs/phases, totals, run-out of non-striker, retired hurt/resume, striker only at stage, no premature bowler/batter, substitute reveal, result only at end, seek = step = state, back navigation, restart, early chase, innings transition, 409/404/422 validation, M1 tests). `ruff check .` pass.
- **Frontend:** `tsc --noEmit`, `npm run lint`, `npm run build` pass. Browser (dev server on 3001; port 3000 held by a stray `next start` from M1): started T20I 1512772 replay, played at 10× for 5 s (41 events, ≈122 ms per event cycle including request and render), paused (position stable), sought innings 2 over 18, stepped back one over (16.0 ov), stepped a ball, jumped innings to the end: result "India won by 7 runs · Player of the match: SV Samson". No console errors. Fixed during check: ball strip over notation, "at the crease" label after a delivery, dismissal text "b X".
- **Latency (127.0.0.1, curl):** replay init (meta, cold) 24–34 ms; first state of an uncached match 21–26 ms; cached state 2–7 ms (T20 pos 480: 4 ms, 28 KB; ODI final pos 1197: 7 ms, 38 KB); step 2.5–3 ms; seek 4–5 ms; occasional 26 ms outliers.
- **Not run:** Playwright, multi-browser automation (independence follows from the stateless design: no server session state), load testing.

---

## 2026-12-03 — M3 validation

- **Build:** `python -m pipeline.build` (schema 3): 31.5 s, 181.6 MB, quality checks all 0.
- **Consistency (after team dot and allowlists, schema-3 equivalent derive):** `python -m engine.consistency`: 7,530 matches in 137.4 s; 3 discrepancies, all non-eligible `source_inconsistency` T20Is (1457218, 1491604, 1495657); 0 replay-eligible.
- **Tests:** `python -m pytest -q` 35 passed (M3: cutoff excludes same day, future and the replay match; ODI/T20 and team-metric pooling rejected; one observation per match for outcomes; source-inconsistent match excluded from outcomes but kept for deliveries; per-competition totals sum to combined; SR and dot % equal summed numerator/denominator; insufficient withholds values; identities constant across candidates; scope labels; parameter validation; deterministic evidence; ids change with cutoff, dataset and params; cache hit; API 422 for pooling, ODI scope on a T20 anchor, client cutoff and missing params; 404 unknown evidence). `ruff check .` pass.
- **Frontend:** `npx tsc --noEmit`, `npm run lint`, `npm run build` pass. Browser interaction not performed (browser tool disconnected).
- **Live server:** uvicorn on port 8011: `/api/ready` reports s3; analysis at IPL 1473458 position 497 200 in 0.77 s (cold process); CORS preflight for POST from an allowed origin returns GET, POST and Content-Type; POST query returns evidence.
- **Representative results (replay cutoffs):** see the M3 report §9. Matches P2 where definitions agree: Kohli v Bumrah 95 balls, 140 runs, 5 dismissals (P2 primary-match note); Kohli v Jadeja 148 balls; Kohli v Zampa 245 ODI balls; Buttler v Hardik 104 balls (P2's 62 + 45 counted all deliveries; M3 counts balls faced, 60 + 44); Bumrah 0 final overs defending 12–18.
- **Performance (warm OS cache):** single evidence 11–50 ms; position analysis cold median 351 ms, p90 415 ms, max 474 ms; cached 4–7 ms; 519 cache entries ≈ 1.2 MB serialised; process memory 95 MB after startup, 251 MB after workload (peak 301 MB).
- **Not run:** browser automation, load testing.

---

## 2026-12-03 — M4 validation

- **Tests:** `python -m pytest -q` 46 passed (M4: seek vs sequential identical candidates and lifecycle; seek back drops later groups, no trigger after the cursor, evidence dates before the cutoff; Kohli–Bumrah matchup detected, 95 balls, stable id across routine deliveries, cached repeat; insufficient evidence carries no values; ODI evidence ODI-only; pooled evidence only for individual metrics; classification needs Standard evidence and a narrow interval; role rules; chase ladder exact then rate band, matched ranges; final-over roles and denominators; checkpoint survivorship counts; phase-batting distinct matches equal matches with balls faced; API filters, 422, evidence recovery after cache clear returns the same id). `ruff check .` clean.
- **Frontend:** `npx tsc --noEmit`, `npm run lint`, `npm run build` pass.
- **Generalisation:** full sequential playback of every position of 8 matches (4 featured; IPL 980901 2016, T20I 1538454 Oman v Malaysia, ODI 1144483 2019, T20I 287865 2007) without errors; 22–24 candidate categories per match. One defect found and fixed: `team.checkpoint` distribution when no innings reached the over.
- **Performance:** routine positions median 12.5 ms (p90 34); significant positions median 177 ms (p90 340, max 0.9 s), median 5 evidence queries (max 53); cached response < 0.01 ms; responses median 57–62 KB; memory 383 MB (peak 454) after 5,154 generated positions.
- **Not run:** browser interaction (no browser automation tool available this session), load testing, Playwright.

---

## 2026-12-04 — M4-R restructuring verification

- **Tests:** `python -m pytest -q` 46 passed (baseline 46). `python -m ruff check .` clean (11 import-order fixes applied by `--fix`).
- **Frontend:** `npx tsc --noEmit`, `npm run lint`, `npm run build` pass.
- **Behaviour comparison:** a temporary `git worktree` at HEAD 6c12916 (pre-restructure) and the new tree generated intelligence for every 7th position of 6 matches (IPL 1473458, 1473489, 980901; T20I 1512772, 287865; ODI 1466426), with replay state and history analysis every 70th position: 643 records. The JSON (timing fields removed) is byte-identical once `intel/policy.py` is replaced by `features/policy.py` in one chase-explanation string (203 occurrences). Candidate and evidence ids are unchanged. Worktree removed.
- **CLI:** `python -m f0_data.build --help`, `python -m f0_data.acquire --help`, `python -m shared.cricket.consistency --help` start. No rebuild or consistency run (SQL and conventions unchanged).
- **Live API (uvicorn, port 8011):** ready reports s3. These return 200: health, replay meta, state, step, seek, matches, history metrics, context, analysis, intelligence (+ `/matchups`, ODI `/match`), evidence by id and sources. Position 99999 returns 422. Kohli v Bumrah at position 40: evidence `ev_10ea011a9dec85424bf407c0`, 95 balls, cutoff 2025-04-07. Server stopped afterwards.
- **Not run:** browser interaction, full dataset consistency check, data rebuild.

---

## 2026-12-04 — M5 validation

- **Tests:** `python -m pytest -q` 57 passed (46 earlier + 11 in `test_personalisation.py`: prefix-deterministic event detection across seeks; tracking of revealed players only; same event, same facts, different alert outcomes per persona, Silent and explicit overrides; skipped intervals preserved and consolidated; no flood on first request or seek back; layout, ranking, depth and grouping with no duplicate cards and feed < 40 KB; personas differ and the backend holds no persona state; catch-up interval and threshold; validation (422) and endpoints; event log bounded; notifications grouped by delivery). `python -m ruff check .` clean.
- **Frontend:** `npx tsc --noEmit`, `npm run lint`, `npm run build` pass.
- **Live playback (uvicorn, port 8011):** every position of IPL 1473458 (512) and ODI 1466426 (1,198), Aarav and Rajesh, sequential `since`: feed median 6 / 5 ms, p95 422 / 166 ms, max 1,330 / 574 ms; response median 16.2 / 14.5 KB, max 21.3 / 20.5 KB; notified items Aarav 103 / 56, Rajesh 11 / 1; process memory 97 MB at start, 346 MB after the IPL match, 393 MB after the ODI. Skip 375 to 400 returned 2 situation notifications in 47 ms.
- **Browser (headless Chrome through the DevTools protocol; `next start` on port 3011, API on port 8000 with `CORS_ORIGINS` set to that origin):** opened a replay, presets seeded, 8 overs stepped, feed rendered; compare Aarav v Rajesh showed different primary cards with the same overview; 10× playback for 8 s: the feed overview updated in 16 of 16 samples (no starvation); step away for 5 overs then come back showed the catch-up; notification tray filled; sessionStorage holds one key (about 7 KB); no console errors or warnings. Two UI defects found and fixed (see the implementation log), then the build and the run were repeated. All servers started for validation were stopped.
- **Not run:** manual exploratory testing, other browsers and mobile widths, load testing, Playwright, data rebuild, full consistency check (no SQL or convention change).

---

## 2026-12-04 — M6 validation

- **Environment:** no AI key set and no `backend/.env`; every AI result below is either a labelled fallback or a mocked transport (`mock`). No genuine provider call was made.
- **Tests:** `python -m pytest -q` 81 passed (57 earlier + 24 in `test_ai.py`: unavailable fallback; mock then cached; combined and limited evidence; unsupported numbers, evidence ids, players, pitch/prediction claims and over-long fields rejected after one regeneration; invalid schema regenerated; retryable errors retried, authentication not; insufficient evidence never sent; cache isolation by persona and depth; stale cards; chase explanation as of trigger 391; ODI; catch-up size policy; personas differ; first visit, rewind and post-match; narration grounding; natural-language proposals with ambiguity; situation lifecycle and no repeats across a jump; Silent and titles; tracking boundaries and team names). `python -m ruff check .` clean.
- **Frontend:** `npx tsc --noEmit`, `npm run lint`, `npm run build` pass.
- **Notification volume** (full sequential replays, scratchpad `m6/notify_volume.py`): Aarav Detailed IPL 1473458 103 → 51 items, IPL 1473489 91 → 39, T20I 1512772 91 → 42, ODI 1466426 56 → 34; Aarav Balanced rose (23 → 35 on IPL 1473458). Full table in `docs/intelligence_policies.md`.
- **Performance** (scratchpad `m6/perf.py`, TestClient, one process): feed first request 769–1,352 ms cold, second persona 6–8 ms, 22.7–25.2 KB; explanations without a provider 5–10 ms for 4 cards; mock uncached 184–1,858 ms (trigger-position regeneration), reused at the next position with no new call; positions 40–159 of IPL 1473458: 25 distinct visible card sets, 33 mock calls, 61 cache hits; summaries catch-up 16–17 ms (3.4–8.3 KB), match so far 14 ms, post-match 65 ms (7.4 KB); Python traced memory 22 MB. Tokens: only mock counters (genuine usage not measured).
- **Browser** (headless Chrome via DevTools protocol; `next start` on 3011, uvicorn on 8000 with `CORS_ORIGINS=http://localhost:3011`): AI status shows "not configured, verified facts only"; cards show the fallback badge with the reason; 8 notification items with expandable titles; natural-language interpret returns the no-provider message; the watchlist lists 12 revealed match players; step away 4 overs then come back shows "While you were away" with interval figures (18/5 in 24 balls) separate from totals and the narration fallback; no console errors. One wording defect (participation) fixed and rebuilt. A stale `next start` on 3011 from this session was stopped; port 3000 (PID 21376) was not touched; all servers started for validation were stopped.
- **Not run:** genuine provider calls (no key), real token/latency measurement, manual exploratory testing, other browsers, data rebuild, full consistency check (no SQL or convention change).

## 2026-12-04 — M6-V validation

- **Configuration:** `backend/.env` present and git-ignored; `AIConfig.from_env()` reports enabled, provider gemini, model `gemini-3.5-flash-lite`, configured (key presence checked as a boolean only). Key value scan over 690 files (scratch logs, frontend `.next` and `src`, docs, `.claude`, backend excluding `.env` and `.venv`): 0 hits.
- **Genuine provider:** probe call accepted (header `x-goog-api-key`, structured JSON, 1.4 s) and repeated as `ai_cached`. Scripted application-level checks through the APIs (scratchpad `m6v/genuine.py`, runs 1–6, 30 provider calls): F5 Kohli–Bumrah matchup (evidence 95 balls, 140 runs, 5 dismissals, SR 147.37, 16 matches, IPL-only and combined identical), Padikkal–Bumrah (limited, cautioned), chase at 400 (anchored to 373), Simple and Advanced depths, F6 catch-up 100→136 (Aarav and an MI/batting persona), post-match at 511, natural-language preferences. Before fixes: 2 post-match fallbacks (event ids cited; length). After fixes (runs 5–6): all accepted, `ai` and `ai_cached` labels. Totals: 19 accepted outputs, 9 rejected drafts (length 5, event ids 2, candidate ids 1, 1 whose reason was not yet recorded), 1 HTTP 5xx retried successfully, 0 wording-rule false rejections. Model latency 1.1–7.2 s (median about 2.3 s); input 220–4,943 tokens, output 124–651 tokens per call; thinking tokens not reported by the API.
- **Tests:** `python -m pytest -q` 85 passed (28 in `test_ai.py`, mocked transport); `python -m ruff check .` clean.
- **Frontend:** `npx tsc --noEmit`, `npm run lint`, `npm run build` pass.
- **Request efficiency** (mocked, scratchpad `m6v/segment.py`, IPL 1473458): M6 policy (all visible cards) positions 40–159 / 300–419: Aarav 33 / 34 calls, Neha 43 / 51. Related-at-trigger fix alone: 31 / 32, 39 / 48. M6-V policy (primary automatic, anchored): Aarav 11 / 11, Neha 11 / 20. Chase revisions #6–#17 map to 7 anchors.
- **Cold preparation** (mock, after a seek): 267–545 ms total, of which candidate regeneration at the anchor position 257–530 ms, anchor 6–22 ms, packaging and validation under 3 ms.
- **Notification volume** (scratchpad `m6/notify_volume.py`, 4 full matches): Aarav Balanced 35→24, 23→19, 32→23, 23→22 items; Detailed unchanged (51, 39, 42, 34); Minimal unchanged; Neha 12→5, 25→21, 11→4, 22→21; Neutral 12→5, 5→2, 11→4, 3→2. Situation lifecycle test (KI-037) passes unchanged.
- **Performance** (scratchpad `m6/perf.py`): feed first request 773–1,124 ms, second persona 7–8 ms, 22.7–25.1 KB; explanations without a provider 5–6 ms; summaries 10–55 ms.
- **Browser** (scratchpad `m6v/cdp7.mjs`, headless Chrome, `next start` on 3011, uvicorn on 8000 with the real provider and `CORS_ORIGINS=http://localhost:3011`; three passes, last one cold: 21 calls, 6 cache hits, 2 regenerations, 0 failures): featured replay IPL 1473458 started; genuine AI text on the primary card; "Explain with AI" on supporting cards; `AI generated (cached)` after switching persona and back; two-persona compare (Aarav Detailed 6 notifications, Neha Balanced none at 8 overs); step away / come back with genuine catch-up narration and interval figures (20/1 in 18 balls, RR 6.67); natural-language proposal confirmed (Follow Mumbai Indians, alerts minimal, existing follows kept); post-match report after the result with genuine narration; deterministic fallback badge on a factual card; no console errors. Earlier passes showed 4 provider failures in 38 calls whose kinds were not yet recorded; counters were added and the cold pass had none. Defects found and fixed: unrounded interval run rate and raw figure keys in the summary card. All servers started for validation were stopped (a leftover own `next start` on 3011 stopped by PID); port 3000 (PID 21376) not touched.
- **Not run:** a full match through the real provider (not required), other browsers, manual exploratory testing, data rebuild or consistency check (no SQL or convention change).

## 2026-12-04 — M7–M8 validation

- **Backend:** `python -m pytest -q` 87 passed (85 before; 2 new grounding tests); `python -m ruff check .` clean.
- **Frontend:** `npx tsc --noEmit`, `npx eslint .` and `npx next build` pass (routes `/`, `/start`, `/experience`, all static).
- **Servers used:** `next start -p 3011` (production build; a second dev server for this project could not start beside an existing one) and uvicorn on 8000 with `CORS_ORIGINS=http://localhost:3011`; `AI_ENABLED=false` except during the bounded genuine checks.
- **Browser (headless Chrome over CDP, scratch scripts, not committed):** guide steps 1–8 render with the right persona, position and view (including the absence step: 33 legal balls, 84/3 → 159/4 catch-up); onboarding presets, custom steps, recommendations and opening a replay; tabs For You, Matches, Watchlist, Profile; bell shows 1 unread, opening marks it read, centre lists modes and a consolidated item "4/1 (0.2 ov) to 94/1 (8.4 ov)"; Evidence → Full record → Show source matches → page 2 of 21 (164 matches); back one over 107 → 100; jump to over 16 shows Kohli's wicket, jump back to over 5 removes it and shows him batting (no spoilers); Two fans: Aarav's primary is Kohli batting, Rajesh's the innings checkpoint, from independent histories; vs Scorecard shows CRR, partnership, last-ball line; player sheet (JJ Bumrah) with live figures; Behind on mobile. No horizontal overflow at 1440, 1280, 820 and 390 px; no console errors or exceptions in any run.
- **Hidden views:** before the Sheet fix, a closed match picker requested `/api/matches` and four featured details and the closed mobile drawer doubled `/api/ai/status`; after it, first load of `/experience` makes 7 requests (status, replay meta, state, presets, feed, state, explanations).
- **Genuine AI (bounded, scratchpad `m7/genuine.py`, `m7/aib.mjs`):** T20I 1512772 at 300 chase card: `ai`, 11.4 s, f5.explain.3, scope "T20I, matches completed before 2026-03-05", limitations kept, anchored at position 275 (label "As at"); repeat `ai_cached` 2.1 s. ODI 1466426 at 283 checkpoint: two HTTP 503 from the provider, labelled fallback with reason, no automatic retry. ODI Smith v Jadeja matchup (stronger, 188 balls, 12 matches): `ai`, 13.4 s, one regeneration after validation, figures and attribution correct. NL preferences ("I support Chennai … Jadeja … big moments only … simple"): `ai`, 4.4 s, proposal CSK, RA Jadeja, bowling, simple, minimal. Browser reload of the T20I moment reused the cached explanation (cache hits +1, calls unchanged). Totals: 11 provider attempts, 19,408 input and 2,620 output tokens, 2 failures (server_error), 3 regenerations. Key presence checked only through `/api/ai/status`; no key in logs or the client bundle (grep).
- **Performance (local, AI disabled):** `/experience` to primary card about 0.3 s; feed 21–26 KB in 0.2–1.3 s (first request for a match is slowest); replay state 13.6 KB, 0.2 s; Behind intelligence 62 KB, 0.2 s; HTML 10–24 KB per route; largest JS chunks 72, 48 and 39 KB gzipped (824 KB of chunks uncompressed).
- **Not run:** Playwright (M9), other browsers, screen readers, a full match through the real provider, data rebuild (no SQL change).

## 2026-12-04 — M7–M8-R

- `.venv/Scripts/python -m pytest` (backend, PYTHONPATH=.): 87 passed. `ruff check`: clean.
- Frontend: `npx tsc --noEmit` clean; `npx eslint` clean; `npx next build` succeeded. `/experience` returns 307 to `/#simulation`. No `AIza` string in `.next/static`.
- Browser (headless Chrome over CDP, scratch scripts, AI enabled on the user's API): banners at real events (Kohli arrival at 2, wicket at 5, 45 at 103, 50 at 107); top insight stable over 8 balls with a "New insight" offer; detail snapshot frozen with a "moved on" notice; Two fans: Aarav alerted, Rajesh (Minimal) not; Silent: no banners and the centre explains why; rewind to over 5 removes the fifty from tray and screen; catch-up concise with the biggest moment (a wicket); custom fan opens a recommended CSK replay; score app view and Behind render. No horizontal overflow at 1440, 1280, 1024, 820, 390 px; no console errors.
- Screenshots and recording: `review/m7-m8-r/` (git-ignored).
- **Not run:** Playwright (M9), other browsers, screen readers; genuine AI output under the new prompt versions (the running API predates them and needs a restart).

## 2026-12-04 — M7–M8-R2

- Contrast computed (WCAG formula): muted text 7.08:1, accent text 5.92:1, primary button text 4.64–5.07:1, live badge 4.70:1.
- `npx tsc --noEmit` clean; `npx eslint src` clean; `next build` succeeded.
- Headless Chrome (CDP) screenshots at 1440 and 390 px: landing, fan rail, simulation, banner during guide step 1, Two fans at Kohli's fifty (Aarav alerted, Rajesh not), catch-up, score app view, Behind. No console errors; no horizontal overflow at 1440, 1024, 820 and 390 px. Fan rail initial scroll offset bug (snap re-snapping to 296 px) found and fixed by removing desktop snapping.
- **Not run:** backend tests (no backend change), other browsers, screen readers.
- **Follow-up:** `tsc`, ESLint and `next build` clean. Headless Chrome at 1280×800, 1536×864, 1920×1080, 1366×1024, 820×1180, 1180×820, 393×852, 430×932 and 360×780: no horizontal overflow, phone fully within the viewport height on every framed size (for example 340×704 at 1280×800, 440×925 at 1920×1080), no console errors. Two fans checked at 1280×800, 820×1180 and 393×852. Screenshots in `review/m7-m8-r2/` (v-*, v2-*).
- **Second follow-up:** `tsc`, ESLint and `next build` clean. Fit check with the section scrolled to the top: phone bottom 886 of 911 (1920×911), 832 of 857 (1512×857), 764 of 789 (1440×789); two phones 888 of 911. At 1366×657 and 1280×720 the 560 px minimum leaves the phone bottom at 747 (scrolls slightly, by design). Walkthrough stops 1–3, 6–8 and 12 run: auto-play to the end position with banners from real events, spotlight on score, bell, insight, Following tab; tab switching works. Stacking order on 393×852, 360×780 and 820×1180: fan, remote, phone, walkthrough. No horizontal overflow, no console errors. Screenshots `review/m7-m8-r2/w-*`, `x-*`.
- **Third follow-up:** `tsc`, ESLint and `next build` clean. Headless Chrome fit check: the demo section spans from the nav (64 px) to the viewport bottom at 1920×911, 1440×789, 1180×820, 1024×1366, 820×1180 and 1366×1024; no horizontal overflow; no console errors. Starting the walkthrough during free play leaves the replay paused at stop 1; pressing Play during a non-playback stop leaves the walkthrough. Screenshots: `review/m7-m8-r2/y-*.png`. Not run: backend tests (no backend change), other browsers.
- **Fourth follow-up:** `tsc`, ESLint and `next build` clean. Headless Chrome at 1920×911: with Rajesh selected, starting the walkthrough switches to Aarav and leaving returns Rajesh; the alert stop rings the bell, then the banner; switching the app to Matches during the insight stop removes the ring; the step-away stop leaves at 379, plays to 453, comes back and rings the catch-up; the result stop shows both fans' reports; stream view renders live overlays. No console errors. Screenshots `review/m7-m8-r2/z-*.png`.
- **Fifth follow-up:** `tsc`, ESLint and `next build` clean. Headless Chrome 1920×911 and 390×844: stream view at RCB 94-1 (8.4) and MI 123-4 (13.2, to win 99 off 40) shows correct score bar values against the phone; tour step 9 shows the header chip and the step's fan and view line. No console errors. Screenshots `review/m7-m8-r2/t-*.png`.
- **Sixth follow-up:** `tsc`, ESLint and `next build` clean. Headless Chrome 1440×789, fresh session: default view On the stream; starting the tour opens stop 1 in the stream view with RCB v MI and the toss on the score bar. No console errors. Screenshots `review/m7-m8-r2/s-*.png`.

## 2026-12-04 — Final product polish before M9 (D-054)

- `npx tsc --noEmit` clean; `npx eslint src --quiet` clean; `npx next build` succeeded.
- Headless Chrome (CDP), 1440×789: Quick highlights ran all six steps (tour quick, steps 0–5; positions 0, 0→6, 40, 100→108 compare, 379→453 absence with automatic return, 511 Behind) in 56 s including scripted waits; spotlight present on steps 1, 2, 3 (matchup row `row-matchup`) and 5 (catch-up). Two-phone view shows compact scores; Aarav alerted at Kohli's fifty, Rajesh not. Catch-up reads "You missed 5.3 overs (33 balls)", 84/3 (10.1 ov) → 159/4 (15.4 ov). Create your own button visible beside Pick a fan. Stream view at 8.3 overs shows the checkpoint insight with a non-repeated figure and its sample line.
- Fit check: section spans 64 px to the viewport bottom at 1920×911, 1440×789, 1180×820, 1366×1024 (stream, One fan, Two fans); portrait tablets and phones stack and scroll; no horizontal overflow at any size; no console errors.
- Not run: backend tests (no backend change), other browsers, screen readers. Screenshots: `review/m7-m8-r2/p-*.png`.
- Follow-up: the Simulated stream view shows the fan card with the fan picker above the remote (`showcase/simulation.tsx`); switching to Rajesh updates the title and the overlay ("Insight for Rajesh"). `tsc`, ESLint and `next build` clean.
- Follow-up (2026-12-05): the About this demo strip and "what is real" section were checked in headless Chrome at 1440×900 and 390×844. Live figures are 7,530 matches, 2.5 million balls, 5,699 players, and Gemini as the AI model. There is no horizontal overflow and no console errors. `tsc`, ESLint and `next build` are clean. Screenshots: `review/m7-m8-r2/q-*.png`.
- Follow-up (2026-12-05), redesign of About and Behind:
  - Headless Chrome at 1440×900 and 390×844 covered all six steps.
  - Switching the fan to Rajesh changes the step-5 title to "Ranked for Rajesh".
  - The next-ball button moves the cursor.
  - The AI step shows the cached Gemini explanation for Aarav's top card at 8.3 overs.
  - No horizontal overflow and no console errors.
  - `tsc`, ESLint and `next build` are clean.
  - Screenshots: `review/m7-m8-r2/q2-*.png`.
- Follow-up (2026-12-05):
  - Clicking "Watch the match replay" leaves `guide` null and sets `mode` to stream.
  - After the click, the simulation section sits at the top of the viewport (64 px, under the navigation bar).
  - `tsc`, ESLint and `next build` are clean.
  - Screenshots: `review/m7-m8-r2/q3-*.png`.

## 2026-12-05 — Final guided-experience corrections (D-055)

- `npx tsc --noEmit` clean; `npx eslint src --quiet` clean; `npx next build` succeeded. Backend not changed; backend tests not run.
- Production build (`next start`), headless Chrome at 1440×900:
  - No development indicator (`nextjs-portal` absent; present under `next dev`).
  - Quick highlights, step 2: ring on `banner#n:i1-b1-stage:batter_arrival:ba607b88` (Kohli's arrival), still held 7 s later.
  - Step 3: ring on the Kohli v Bumrah matchup row (`inn1:matchup:ba607b88:462411b3`).
  - Step 4 at 108: both phones show 94/1 (8.4 ov). Aarav's top insight is `inn1:bat:ba607b88:current` (V Kohli 51 off 29) and Rajesh's is `inn1:checkpoint` (After 8 overs: 85/1); both are ringed.
  - Step 5: catch-up reads 33 balls (5.3 overs), 84/3 (10.1 ov) to 159/4 (15.4 ov), 75 runs scored and 1 wicket lost, You missed Wicket: SA Yadav 28 (26), now need 63 from 26 balls, required rate up from 14.03 to 14.54, What matters now (AI, cached).
  - Step 6 at 40: History lists 16 answers, top card Bumrah's phase record (348 balls, 41 matches), Kohli v Bumrah direct matchup (95 balls, 16 matches) and qualifications.
- Full walkthrough: all 15 stops ring their intended targets. The Result stop at 511 rings the report on Aarav's phone; on Rajesh's phone it can sit under a banner, as before. Rewinding from 511 to 40 shows no result or report.
- Two phones, viewport after browser chrome: 1920×951, 1440×789 and 1366×657 fit; at 1280×609 the bezel extends 19 px below the fold and the tab bar stays visible. No horizontal overflow; 390×844 and 820×1180 have no overflow.
- AI: only cached explanations and narration were used (sources showed "reused"). Screenshots: `review/final-pre-m9/1–6`.

## M9.1 consolidated validation (2026-12-05)

- **Backend:**
  - `PYTHONPATH=. .venv/Scripts/python -m pytest -q`: 102 passed, 1 warning.
  - `python -m ruff check .`: all checks passed.
- **Frontend:**
  - `npx tsc --noEmit`: clean.
  - `npm run lint`: clean. The first run reported 194 errors from the generated `.next-e2e/` build. ESLint now ignores `.next-e2e`, `playwright-report` and `test-results`. One unused constant left from the removed insight fallback was deleted.
  - `npx next build`: success; 4 static routes.
  - Next rewrote `tsconfig.json` to include `.next-e2e` types when building with `NEXT_DIST_DIR`.
- **Playwright:**
  - `npx playwright test`: 19/19, passed twice consecutively after the last functional change. One earlier run had a flake (KI-052).
  - Not rerun after the dead-constant deletion and the lint-ignore change. Neither affects runtime behaviour.
- **Genuine AI (isolated backend 8001, scratch state):**
  - 20 provider attempts and 78,283 tokens; the ledger equals the reported usage.
  - The ledger and stored summaries survived a restart.
  - With AI disabled, the prepared artifact served the tour narration with 0 attempts.
  - The browser quick tour with AI off made 9 cache hits and 0 provider calls.
  - A different model's records were not reused.
- **Docker (512 MB, 1 CPU):**
  - Memory: 64 MiB at start, 320 MiB peak.
  - Load: 2,922 requests with 0 errors and no OOM.
  - Latency: p50 112 ms, p95 1.6 s, max 3.6 s.
- **Dataset:**
  - `tools.package_dataset verify --db`: size, sha256 and build_info match.
  - Raw archive checksums match `dataset.lock.json`.
- **Hygiene:**
  - `git check-ignore -v` confirms these are ignored: the recording (`/docs/*.mp4`), `backend/.env`, `backend/var/`, `data/`, `dist/`, `.next-e2e/` and `test-results/`.
  - A key-pattern scan of the working-tree changes, untracked files and full git history found no match.
- **Not run:** `shared.cricket.consistency`. No replay or engine code changed in M9.1.

## M9.2 stage 1 validation (2026-12-05)

- **Dataset artifact:** `sha256sum dist/cricsheet-2026-12-03.s3.zip` gives `d290381a…28814`, matching the manifest. The `cricket.duckdb` inside the zip hashes to `aaf1dc69…2f4d`, matching `dataset.artifact.json`. Contents are `cricket.duckdb`, `build_info.json` and `NOTICE.txt`.
- **`tools.package_dataset install` (file:// URL to the real archive):** dataset verified. A truncated archive was rejected ("archive SHA-256 does not match"). An http:// URL was rejected.
- **Production image:** `docker build -t creaseiq-api:m9.2 backend`, run with `--cpus=0.1 --memory=512m`, `PORT=10000`, the render.yaml environment, no key and data mounted read-only.
  - Ready about 17 s after `docker restart`; dataset verification alone took 5.7 s.
  - Memory: 67 MiB idle, 125 MiB after the tour requests.
  - First feeds after the cold start: 1.1 / 6.4 / 5.4 s. Warm feed median 305 ms.
  - Worst `/api/ready` latency during heavy requests: 0.19 s.
  - Prepared hits: explanations at 40 (2 cards), catch-up rajesh 379→453, post-match aarav and rajesh. The other cards and match 1512772 got the deterministic fallback.
  - Interpret returned unavailable with the manual-settings reason.
  - `/api/ai/status`: `generation: disabled`, `calls: 0`, `attempts_used: 0`, prepared 12.
  - Security headers were present; CORS allowed only the configured origin.
  - The container runs as uid 10001; `/data` is read-only; no `GEMINI_API_KEY` in the environment; no key pattern under `/app`.
- **Dependency audit:** `npm audit` (all dependencies and `--omit=dev`): 0 vulnerabilities. `pip-audit -r` on the exported runtime requirements (run in a `python:3.14-slim` container because Windows Application Control blocked the uvx executable): no known vulnerabilities.
- **Backend:** `pytest -q`: 103 passed. `ruff check .`: clean.
- **Frontend:** `tsc --noEmit`: clean. ESLint: clean. `next build`: success.
- **Playwright:**
  - Full run before the test updates: 18 passed, 1 failed. The failure was the expected break: the mocked-AI statement test, because the button is now disabled when public AI is off.
  - After the update, landing + availability: 8/8.
  - Full rerun: 20/20 passed (1.7 min).
- **No Gemini calls were made in M9.2.**
- **Not done:** any deployed check (no URLs exist yet); a real Render cold start; proxy observation.

## 2026-12-05 — M9.2 deployed playback corrections (D-060)

- Production probes (Playwright, Chrome, against the deployed site; read-only use): speeds 0.40/0.75/1.30/2.10 events/s; two-phone stop and absence stop timings; no non-200 responses. Python probe: uncached first feed on Render about 19 s, steps 0.4–0.8 s meanwhile.
- Docker `--cpus=0.1 --memory=512m`, cold two-phone stop 100→108: first feeds 11.7 s before, 6.5 s with single-flight and `DUCKDB_THREADS=1`; with `WARM_REPLAY` the warm-up took 52.1 s in the background (ready after 15 s) and the stop's feeds then answered at once; memory 143–151 MiB.
- `pytest`: 105 passed. `ruff check .`: clean. `tsc --noEmit`, ESLint: clean.
- Playwright: 22/22 passed (two new tests: pace over a 400 ms link with a speed change while playing; stop readiness with delayed feeds, absence at 5× with 250 ms feeds, speed kept). Both new tests failed on the previous code (8 events vs at least 14; "Done" shown while feeds loaded; catch-up never arriving when the old return handling was forced).
- Local measurement with 250 ms added to every API call: 0.50/1.00/2.00/5.00 events/s; absence stop including catch-up 16.5 s; visitor speed kept at 1×.
- Not run: deployed verification of the corrections (not deployed).

## 2026-12-05 — M9.2 deployed verification of the playback corrections (commit 596254e)

Production (Render Free + Vercel Hobby), Playwright in Chrome and direct API calls:
- Deployed code: `/step?count=5` from 100 answers 105, `count=13` answers 422; `render.yaml` in 596254e sets `DUCKDB_THREADS=1` and the intended `WARM_REPLAY`. CORS: allowed origin echoed; unrelated origin gets none; POST preflight 200 (GET, POST; Content-Type). AI status: `generation: disabled`, `configured: false` (no key), `calls: 0`, 12 prepared records.
- Warm-up evidence: intelligence at every `WARM_REPLAY` position answered `cached: true` (original generation 0.2–10.5 s each, e.g. 379 at 10.5 s, 400–453 at 6.1–7.8 s); position 250 (not warmed) answered `cached: false` after 7.3 s.
- Playback (compare mode, speed switched while playing, 20 s each): 0.50 / 1.00 / 2.00 / 4.90 events/s at 0.5× / 1× / 2× / 5×; at 5×, 66 step requests of which 28 batched. Score on both phones equals `/state` at the paused position; alerts delivered during batched playback: none missing against a server feed for the whole interval, none beyond the cursor. Seek (innings 2, over 5) equals the server seek position (306); restart returns to 0. Pause: the step already in flight still lands (cursor moves 1–2 events after the click, then holds) — KI-056.
- Two-phone stop (quick tour stop 4): "Loading both fans' insights" shown, then Done at 9.8 s at position 108; no skeletons; both phones 94/1 (8.4 ov); Aarav's top insight Kohli 51 off 29, Rajesh's "After 8 overs: 85/1"; Aarav alerts approaching_milestone:50 and batting_milestone:50, Rajesh none; screens 287×622 px, insight heading 14 px.
- Absence stop (quick tour stop 5): 379 → 453 in 17.4 s including the catch-up (progress 379, 388, 405, 421, 435, 452 at 1–16 s); catch-up 379→453, 33 legal balls, 84/3 (10.1 ov) → 159/4 (15.4 ov), 75 runs, 1 wicket, missed wicket SA Yadav 28 (26) at 99/4, required rate 14.03 → 14.54, "AI explanation (reused)"; speed kept at 1×; AI calls 0, cache hits 7.
- No non-2xx responses and no console errors in any run.
- Not run: cold start after idle spin-down (warm-up duration and its effect on concurrent requests on Render), skipped at the owner's request; Render logs and metrics not read (no dashboard access).

## 2026-12-05 — M9.2 closure checks (D-061)

- Deployed API before the closure change: `GET /` 404, `HEAD /` 404, `HEAD /api/health` 405, `HEAD /api/ready` 405; `/docs`, `/redoc`, `/openapi.json` 200; `/api/health` headers include nosniff, `X-Frame-Options: DENY`, `Referrer-Policy: no-referrer`, `Server: cloudflare`, `x-render-origin-server: uvicorn`; error bodies are short (`match not found`, Pydantic validation detail), no stack traces.
- Local: `pytest` 106 passed; `ruff check .` clean. No frontend change.
- Browser suite against the deployed site (temporary config, no local servers): 16/20 passed as written, including the full 15-stop walkthrough, landing, recommendations, report and rewind, Behind the intelligence, availability states, four viewports, accessibility. 4 differ by design: AI-off label expected where production serves prepared AI ("AI explanation (reused)"); fast clicks collapse over the round trip (KI-057) and a pause lands the in-flight step (KI-056). The three click-based tests passed with clicks 0.9 s apart (pause holds after the in-flight step; Kohli's fifty alerts Aarav, not Rajesh; Silent mode; quick highlights ring targets and leaving restores the visitor's alerts).
- Production flow script: custom fan by manual player and team search stored with its follows; IPL 1473489@322 (Neha, Jadeja entry), T20I 1512772@300 (chase), ODI 1466426@283 (checkpoint) load (first visit 11–14 s, then 0.8 s); ODI evidence opens "Full record and source matches", source matches listed, latest 2025-03-02 before the replay match (2025-03-04); mobile 390×844 at position 108: no horizontal overflow, tour starts. No non-2xx responses, no console errors.
- Not run: idle cold start (stopped at the owner's request); Render metrics and logs (no access); root redirect and HEAD health on the deployed API (not deployed yet).

## 2026-12-05 — M9.2 final deployed checks (commit `68f89b2`)

- `curl` against https://creaseiq-api.onrender.com: GET `/` 307, redirect https://creaseiq-live.vercel.app/; HEAD `/` 307, same `location`; GET `/api/health` 200 `{"status":"ok"}`; HEAD `/api/health` 200; `/api/ready` 200 `{"ready":true,"build_version":"cricsheet-2026-12-03.s3"}`; `/api/nope` 404; POST `/api/health` 405.
- CORS: Origin https://creaseiq-live.vercel.app gets `access-control-allow-origin` for it; Origin https://evil.example gets none; preflight 200.
- Headers: nosniff, `X-Frame-Options: DENY`, `Referrer-Policy: no-referrer`.
- `/api/ai/status`: enabled false, configured false, generation disabled, prepared 12, calls 0, attempts_used 0, failures 0.
- Protection: `/step?count=999` 422 (limit 12). Rate limiting enabled per `render.yaml` (`RATE_LIMIT_ENABLED=true`); not load-tested by design.
- Frontend https://creaseiq-live.vercel.app 200, title "CreaseIQ: Your match, understood."; `/experience` 307 to `/#simulation`.
- UptimeRobot: created by the owner; not independently checked. Not run (by instruction): idle cold start, browser suite, playback measurements.
- Git: working tree clean, `main` level with `origin/main` at `68f89b2`.

## 2026-12-05 — M9.3 focused validation (branding and metadata)

- `npx tsc --noEmit`: clean. `npx eslint src/app src/shared`: clean. `npm run lint`: clean. `npx next build`: success; routes `/`, `/_not-found`, `/apple-icon.png`, `/experience`, `/icon.svg`, `/start`, all static.
- `next start -p 3300` (temporary, stopped afterwards): `/` HTML has title "CreaseIQ — Your match, understood.", description, application-name, canonical https://creaseiq-live.vercel.app, og:title/description/url/site_name/type, og:image https://creaseiq-live.vercel.app/og.png with width 1200, height 630 and alt, twitter:card summary_large_image with title, description, image, alt and size; icon links favicon.ico (48x48, image/x-icon), icon.svg (image/svg+xml), apple-touch-icon (180x180). No localhost URL. `/start` has no canonical.
- Assets: `/favicon.ico` 200 image/x-icon 3,370 B; `/icon.svg` 200 image/svg+xml 531 B; `/apple-icon.png` 200 image/png 6,190 B; `/og.png` 200 image/png about 150 KB, header 1200x630. All served by the frontend alone, no API request.
- Screenshots (`review/m9-3/`): landing 1440x900 and 390x844 (no horizontal overflow on either; navigation shows the new symbol), favicon tab mock, icon concepts, og preview.
- Dataset counts from `cricket.duckdb` (build `cricsheet-2026-12-03.s3`): 7,530 matches (IPL 1,243, T20I 3,660, ODI 2,627), replay-eligible 6,529 (1,177 / 3,253 / 2,099), 2,512,539 deliveries, 5,699 players. `backend/ai_prepared.json`: 12 records. `npx playwright test --list`: 22 tests in 5 files.
- Not run (backend unchanged; no interaction changed): pytest (last 106 passed at M9.2 closure), Playwright suite, Gemini calls (none made).
- Hygiene: `backend/.env`, `data/`, `review/`, `*.sqlite3`, `/docs/*.mp4` ignored; no `.env`, `.duckdb`, `.sqlite3`, `.mp4` or `.parquet` tracked; `backend/ai_prepared.json` tracked by design. Repository https://github.com/gh0gale/Dream11 answers 404 without authentication (private).

## 2026-12-05 — M9.3 deployed verification (commit `9bb7b7c`)

- `curl` https://creaseiq-live.vercel.app: `/` 200; `/favicon.ico` 200 `image/vnd.microsoft.icon` 3,370 B, byte-identical to `frontend/src/app/favicon.ico` (the default is gone); `/icon.svg` 200 `image/svg+xml` 531 B; `/apple-icon.png` 200 `image/png` 6,190 B; `/og.png` 200 `image/png` 150,386 B, header 1200x630.
- HTML: title "CreaseIQ — Your match, understood."; canonical https://creaseiq-live.vercel.app; og:title, description, url, site_name, type website, image https://creaseiq-live.vercel.app/og.png with 1200x630 and alt; twitter:card summary_large_image with title, description, image, alt and size; icon, svg icon and apple-touch-icon links; 0 occurrences of `localhost`. Assets and metadata come from Vercel's static output, independent of the Render API.
- Browser (Chrome, 1440x900): navigation symbol visible (new drawing, ball dot present); Quick highlights opens stop 1/6 (Aarav); 0 console errors, 0 non-2xx responses. Screenshots `review/m9-3/prod-landing.png`, `review/m9-3/prod-tour.png`.
- API: `/api/ready` ready, `cricsheet-2026-12-03.s3`; `/api/ai/status` enabled false, configured false, generation disabled, prepared 12, calls 0, attempts_used 0. Hosting unchanged (`render.yaml` plan free; no backend change since `68f89b2`).
- Not checked: third-party preview caches (WhatsApp, LinkedIn, X). Not run: full QA, pytest, Playwright suite (no functional change).

## 2026-12-06 — M9.4 mobile experience and attention-aware delivery (D-066)

Environment: local production build (`next build` with `NEXT_PUBLIC_API_URL=http://localhost:8100`, served on 3300) against a review backend on 8100 with `AI_ENABLED=false` (prepared records only). Owner's dev servers on 3000 and 8000 left running and untouched.

- `npx tsc --noEmit`, `npx eslint src e2e --quiet`: clean after each correction cycle. `next build`: pass.
- Playwright suite (`E2E_API_PORT=8200 npx playwright test`, its own backend with AI off and production build, 1440x900 Chrome): first run 22 passed, 2 failed (the card's source wording changed by design; the landing test picked the hidden phone fan list). After cycle 2: landing and replay specs 9/9 and 10/10, then replay, tour and glance specs 11/11, including the full 15-stop walkthrough and Quick highlights. The other specs (availability, responsive) passed in the first run and are unaffected by the cycle-2 change.
- Viewport sweep (scripted, Simulated stream, One fan, Two fans and Score app views, after two Next ball steps) in Chrome and in Playwright WebKit at 320x568, 360x740, 375x667, 390x844, 393x852, 430x932, 768x1024, 820x1180, 1024x768, 1366x768, 1440x900 and 1920x1080: horizontal overflow 0 and page errors 0 in all 96 runs. Below 640 px: no inner app scroller (the page scrolls), 0 visible phone frames in stream and comparison views. Stream overlays cover 5–10% of the field on phones (recording baseline: about 86%). Two fans: both columns start above the fold from 360 px; at 320 px they stack. Tablet and desktop keep the framed phones (inner scroll by design).
- Tap targets on phones after cycle 1: Chrome 1–2 visible controls under 32 px per view (the How it works link at 31 px, the alert strip, the New insight pill), down from 17–21. Remaining 10 px labels recorded in KI-060.
- Screenshots in git-ignored `review/m9-4/`: `before-*` from https://creaseiq-live.vercel.app at 390x844 (landing, fan selection, stream, one fan, compact insight, two fans, score app, guided tour, catch-up); `after-*` from the local production build at 390x844 (the same states plus Why it matters, Full analysis and Behind the Intelligence; desktop stream, one fan, two fans at 1440x900); `after-webkit-320-*` and `after-webkit-390-*`; `after-mobile-recording.webm` (about 25 s, Chrome mobile emulation).
- AI: review backend `/api/ai/status` calls 0, attempts 0 at the end. Owner's local backend on 8000 (AI enabled) read calls 213 before the cache-only setup and 213 at the end. Screenshots taken earlier in the session against the 3000/8000 dev stack may have contributed to that cumulative counter; this cannot be attributed. The prepared AI cache file was not regenerated or modified.
- Not run: backend pytest and ruff (no backend change). Not verified: a physical iPhone or Android phone (KI-058).

## 2026-12-06 — M9.4 owner-review correction cycle (D-067)

Environment: local production build (`NEXT_PUBLIC_API_URL=http://localhost:8100`, served on 3300) against an isolated review backend on 8100 with `AI_ENABLED=false`, non-persistent AI state in a temporary path (prepared records only). The owner's dev server (3000) and AI-enabled backend (8000) were not used and were left running. All browser results are **emulated** (Chrome mobile emulation and Playwright WebKit); no physical device.

- `npx tsc --noEmit`, `npx eslint src e2e --quiet`: clean. `next build`: pass.
- Backend: `pytest -q` 106 passed (full suite, after the `_card` change). Afterwards a comment in `test_personalisation.py` was moved to satisfy ruff E501, and `pytest tests/test_personalisation.py` gave 11 passed. `ruff check .`: all checks passed.
- Glance unit tests (`e2e/glance.spec.ts`, pure): first 7 passed; one new spell test failed on "1 runs" (a regex in `glance.ts` held a literal backspace instead of `\b`; fixed, along with an older backspace in the entry-verb regex). Final: 9 passed.
- Playwright suite, one run after the final code changes (`E2E_API_PORT=8200 npx playwright test`): 30 passed, 1 failed (`replay.spec.ts` "pinned insight…": the new assertion `/in the IPL/` was case-sensitive and the takeaway starts "In the IPL"; test fixed to `/in the IPL/i`). Rerun of `replay.spec.ts` only: 6 passed. The other 25 tests were not rerun.
- Viewport sweep (Simulated stream, One fan, Two fans, Score app; 12 sizes from 320x568 to 1920x1080) in Chrome and WebKit:
  - 96 views; 0 horizontal overflow; 0 page errors; stream overlay cover at most 21% of the field.
  - Phones: one control under 32 px (the New insight pill), since enlarged to 40 px; the final sweep was not repeated after that change.
  - At 320 px the two comparison columns stack (the pair line summarises them).
  - Tablet and desktop small-control counts are unchanged (desktop speed buttons and tour list, by design).
- Attention audit (scratchpad script replicating the client's notification dedupe, banner rule and insight memory; feed and events requests to 8100; match 1473458). Segments, playback speeds and counts:

  | Segment | Positions | Speed | Updates | Events (important + critical) | Aarav banners | Aarav new primary / pinned changes / New-insight shows | Rajesh banners | Rajesh new primary / pinned changes |
  |---|---|---|---|---|---|---|---|---|
  | Start, Kohli arrives | 0–12 | 1× | 13 | 6 (1) | 3 | 0 / 1 / 0 | 0 | 1 / 2 |
  | Quiet early overs | 20–45 | 1× | 26 | 1 (0) | 1 | 4 / 2 / 1 | 0 | 1 / 1 |
  | Kohli fifty | 98–112 | 1× | 15 | 7 (2) | 3 | 4 / 1 / 3 | 0 | 0 / 0 |
  | Middle overs | 112–200 | 5× | 19 | 14 (3) | 4 | 5 / 5 / 0 | 0 | 0 / 0 |
  | Innings break, chase start | 245–275 | 1× | 31 | 11 (1) | 3 | 2 / 2 / 0 | 0 | 2 / 2 |
  | Chase middle | 300–420 | 5× | 25 | 28 (5) | 7 | 0 / 0 / 0 | 0 | 0 / 0 |
  | Final overs | 480–511 | 1× | 32 | 27 (13) | 10 | 6 / 5 / 1 | 5 | 6 / 5 |

  Eligible notifications equalled banners, except for Aarav in the middle overs: 5 eligible notifications produced 4 banners, because one update grouped two. The pinned insight changed only when its context left the feed. No ranking or policy change was made (KI-061).
- AI: review backend `/api/ai/status` reported calls 0 and attempts 0 at the end. The owner's backend on 8000 reported calls 213, unchanged from before this cycle (read-only GET). Usage during the earlier M9.4 screenshots remains unattributable, as reported before.
- Screenshots and an emulated recording are in git-ignored `review/m9-4/owner-refinement/`, with a before and after index and iPhone LAN review steps.
- Cleanup: review servers on 3300 and 8100 stopped; `.next-review` and `test-results` deleted; `frontend/tsconfig.json` build include lines reverted.
- Not verified: a physical iPhone or Android phone (KI-058).

## 2026-12-06 — M9.4 physical-device review environment and D-067 deployment compatibility (no implementation)

- Review environment for the owner's iPhone:
  - PC private Wi-Fi IPv4 (address not recorded; profile Public, unchanged).
  - Backend on 0.0.0.0:8100: `AI_ENABLED=false`, generation "disabled", calls 0, attempts 0, prepared 12, non-persistent temporary state, `CORS_ORIGINS` set to the single LAN review origin on port 3300. That origin is echoed; an unrelated origin gets no CORS header.
  - Frontend `next start -H 0.0.0.0 -p 3300` from a build with `NEXT_PUBLIC_API_URL` set to the LAN backend on port 8100, which is baked into the client chunk.
  - Port 8000 is still bound to 127.0.0.1 and was not used.
  - The temporary firewall rule is left for the owner to run as Administrator.
- Compatibility checks, against the 8100 backend and the code:
  - **Prepared AI and cache keys.** AI packages are built from the intelligence candidates (`f5_feed/explanation.package`), not from the feed card (`_card`). Cache keys are task, prompt version, provider, model, dataset and package. The D-067 change therefore cannot alter keys or prepared records.
  - **Payload size.** Simple and Balanced feeds grow by 0.8–1.4 KB raw, 0.18–0.30 KB gzip (about 3–7%) at positions 40, 108, 260 and 500. Advanced feeds are unchanged.
  - **Latency.** The values were already computed. Warm feeds took 2–4 ms; cold first requests took 0.5–1.1 s, from intelligence generation, which the change does not affect.
  - **Withheld values and cutoff.** 852 evidence references across 4 presets and 32 positions at Simple depth: 3 insufficient, none with values; every scope carries the "matches completed before 2025-04-07" cutoff.
  - **Deployed frontend (HEAD = origin/main) on the new backend.** It reads `values` only in the Evidence panel and the evidence explorer, so those panels now show values at every depth. No breakage.
  - **New frontend on the old backend.** Values are missing below Advanced, so the glance builders return null and fall back to the cleaned first headline sentence, with no "Past record" source line. This is safe but weaker, so deploy the backend first.
- Git exclusions confirmed with `git check-ignore`: `review/`, `/docs/*.mp4`, `.env`, `/data/`, `backend/var/`. No recordings, envs or databases are tracked. Temporary `frontend/.next-phone/` is not ignored, so it must not be staged; the cleanup deletes it.
- Unchanged test reporting: the full browser suite ran once with 30 passed and 1 failed (an assertion); after the fix only `replay.spec.ts` was rerun (6 passed). There is no fresh 31/31 run. The layout sweep predates the final New insight pill change.

## 2026-12-06 — M9.4 production release verification (commit `53e9d83`, D-069)

- Before the push, production showed AI disabled, prepared 12, calls 0, attempts 0, and `RATE_LIMIT_ENABLED=true` in `render.yaml`.
- After the push:
  - The Vercel JavaScript contains the new strings.
  - The Render feed at Simple and Balanced depth (Aarav, position 40) carries values on 8 of 8 evidence references, with uncertainty null. This is the new payload; Claude did not trigger the Render deploy.
- Production smoke, headless Chrome (`review/m9-4/production/`):
  - Phone at 390 px:
    - one fan: header present, glance with its source line, overflow 0;
    - the alert banner does not overlap the score;
    - stadium view: overflow 0;
    - guided stop 10/15: Aarav "Kohli: 51 off 29", Rajesh "After 8 overs: 85/1", score 94/1;
    - the next stop shows the catch-up;
    - Highlights runs 1/6 to 6/6.
  - Desktop at 1440 px: one and two phones, overflow 0.
  - No failed responses and no page errors in any view.
- API: `/api/health` 200; `/api/ready` ready; root 307 to the app; CORS only for the Vercel origin; nosniff, DENY and no-referrer headers present.
- AI: `/api/ai/status` reports enabled false, configured false, generation disabled, prepared 12, calls 0, attempts 0, failures 0.
- Branding: favicon, icon, touch icon and og image are byte-identical to the repository; title, canonical link and og:image are unchanged.
- Not run: an exhaustive matrix (by instruction) and a live rate-limit test (configuration unchanged).
- Earlier test results stand as reported:
  - 106 backend tests passed; 9 glance tests passed after the correction.
  - Full browser suite: 30 passed, 1 failed (assertion); after the fix, the targeted replay suite gave 6 passed. This is not a fresh 31/31 run.
  - 96 emulated views showed 0 overflow and 0 page errors; that sweep ran before the final New insight size change.
  - The physical iPhone result is owner-reported.
