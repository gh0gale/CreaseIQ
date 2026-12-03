# Known Issues, Ambiguities and Technical Debt

Severity: High / Medium / Low. Blocking = blocks the next planning or implementation step.

| ID | Issue | Severity | Affects | Blocking | Suggested resolution | Status |
|---|---|---|---|---|---|---|
| KI-001 | No live data source chosen. Live delivery-level data (batter, bowler, non-striker, extras, playing XI, schedules) may be costly, licensed or rate-limited. | High | 3.1–3.5, 3.9, 3.11 | Yes (for live features) | Feasibility study of providers before stack/architecture; consider replay as fallback | Open |
| KI-002 | Docs mention a "historical IPL replay" (Pollard example, data-leakage rule) but no replay/simulation mode is listed as a feature in `proposed_solution.md` §3. | Medium | Demo strategy, 3.4–3.11 | Yes (for planning) | Decide whether a replay of historical matches is the demo vehicle (P-007) and record it as approved scope | Open |
| KI-003 | No minimum sample-size threshold or broadening hierarchy defined. | High | 3.6–3.8, 3.12, 3.13 | Yes (before stats work) | Approve thresholds per insight type (P-008) | Open |
| KI-004 | Match phase boundaries not defined in docs. | Low | 3.5–3.7 | No | Confirm standard T20 phases (P-009) | Open |
| KI-005 | Catch-up needs "last-seen match state" per user, implying user persistence; identity model undefined. | Medium | 3.10, 3.11, 3.2 | No (until those features) | Decide P-011 | Open |
| KI-006 | Notification channel undefined ("push" in a mobile-first product vs a web artifact). Spoiler-aware delivery mentioned only once. | Medium | 3.3 | No | Decide P-010; confirm whether spoiler-aware mode is in initial scope | Open |
| KI-007 | Player attributes (handedness, bowling style, role) and supplementary context (pitch, weather) need a source. | Low | 3.6–3.8 | No | Address with P-004 | Open |
| KI-008 | Secondary features (3.13–3.15) "may follow" core — no rule for when to cut them. | Low | Planning | No | Set priority in milestone plan (P-012) | Open |
| KI-009 | Global `~/.claude` config on this machine is for a different project (ECC plugin) and mandates TDD-first, 80% coverage and auto-invoked agents; it conflicts with this project's milestone-based testing. | Medium | Workflow | No | Project `CLAUDE.md` and `.claude/rules/testing-and-qa.md` state precedence. No per-task coverage targets. Global config is not modified. Claude Code has no guaranteed override order between global and project instructions, so precedence cannot be strictly verified; follow the approved workflow and implementation prompts. | Mitigated (limitation accepted) |
| KI-010 | Assignment deadline and expected deliverable form (hosted URL, video, repo) not recorded. | Medium | Planning | No | User to supply | Open |
