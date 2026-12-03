# Known Issues, Ambiguities and Technical Debt

Severity: High / Medium / Low. Blocking = blocks the next planning or implementation step.

| ID | Issue | Severity | Affects | Blocking | Suggested resolution | Status |
|---|---|---|---|---|---|---|
| KI-001 | Data source feasibility. A production live provider is no longer required (D-010, D-014). Historical ball-by-ball data availability, coverage, quality and licensing are unverified. | High | F1–F6, showcase | Yes (for implementation) | P2 feasibility study (P-003, P-004) | Partially resolved |
| KI-002 | Replay mode was implied but not specified. | — | Demo strategy | — | Historical match replay approved as primary demo mechanism (D-011). Replay catalogue still pending (P-014). | Resolved |
| KI-003 | No metric definitions, minimum sample sizes, matching or broadening methodology. | High | F3, F4, F5 | Yes (before analytics work) | P3 (P-008, P-016, P-017) | Open |
| KI-004 | Match phase boundaries not defined. | — | F2–F4 | — | Approved: 1–6 powerplay, 7–15 middle, 16–20 death, 20 final (D-015) | Resolved |
| KI-005 | User identity and last-seen persistence undefined. | Medium | F1, F6 | No | Product side approved: no production auth; independent persona/session state with per-persona, per-match last-seen (D-016). Technical persistence pending P5 (P-005). | Partially resolved |
| KI-006 | Notification channel and spoiler handling undefined. | Low | F2, F6 | No | Approved: in-app simulated notifications and replay-cursor spoiler protection; production push and broadcast-delay sync excluded (D-017). Delivery UI detail pending P4. | Partially resolved |
| KI-007 | Player attribute (role, handedness, bowling style) and supplementary context sources unknown. | Low | F4 | No | P2 (P-015); conditional enrichment only | Open |
| KI-008 | Secondary feature prioritisation undefined. | Low | Planning | No | P6 milestone planning (D-019, P-012) | Open |
| KI-009 | Global `~/.claude` config on this machine is for a different project (ECC plugin) and mandates TDD-first, 80% coverage and auto-invoked agents; it conflicts with this project's milestone-based testing. | Medium | Workflow | No | Project `CLAUDE.md` and `.claude/rules/testing-and-qa.md` state precedence. No per-task coverage targets. Global config is not modified. Claude Code has no guaranteed override order between global and project instructions, so precedence cannot be strictly verified; follow the approved workflow and implementation prompts. | Mitigated (limitation accepted) |
| KI-010 | Deliverable form and deadline not recorded. | Medium | Planning | No | Deliverable format approved (D-010). Submission deadline unconfirmed (P-020). | Partially resolved |
| KI-011 | Illustrative scenarios (MI vs CSK, Bumrah defending 15 in final over) and persona follows in older docs may not exist in real replay data. Showcase personas differ slightly from `user_example.md` (Aarav: Bumrah, Kohli vs also Hardik; Rajesh: MI vs MI and India; Neha is new). | Low | Persona presets, replay selection | No | Treat `showcase_requirements.md` as authoritative for presets. Select replay matches from real data in P2; never recreate illustrative numbers. | Open |
