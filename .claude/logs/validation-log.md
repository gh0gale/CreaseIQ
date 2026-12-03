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
