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
