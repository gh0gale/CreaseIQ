# Decisions

Approved decisions, pending decisions and the decision log in one place. Only the user approves decisions; Claude records them. Do not treat a pending item as approved.

## Approved

| ID | Date | Decision | Rationale | Affected |
|---|---|---|---|---|
| D-001 | 2026-12-03 (recorded) | Product: Personalised AI Cricket Companion; problem, audience, personas and feature scope as defined in `docs/` | Approved through ChatGPT brainstorming; supplied by user | All |
| D-002 | 2026-12-03 (recorded) | Sport: cricket only, initial focus T20/IPL | Focused setting; multi-sport is future only | All |
| D-003 | 2026-12-03 (recorded) | Features 3.1–3.12 are core; 3.13–3.15 secondary | Per `docs/proposed_solution.md` §3 | Planning |
| D-004 | 2026-12-03 (recorded) | Exclusions per `docs/proposed_solution.md` §8 | Keep artifact focused | All |
| D-005 | 2026-12-03 | Collaboration model: ChatGPT plans, Claude implements, user decides | Initialisation prompt | Workflow |
| D-006 | 2026-12-03 | Implementation-first workflow with milestone-level validation; project rules override global TDD/auto-review defaults | Avoid endless validation loops | Workflow |
| D-007 | 2026-12-03 | Statistical integrity rules (no fabrication, sample disclosure, transparent broadening, no leakage, no LLM-altered numbers) | Non-negotiable product requirement | Data, AI, UI |
| D-008 | 2026-12-03 | M0 initialisation approved as delivered: manual `/init` equivalent, consolidated context/decision docs, 3 skills, 3 agents, deferred plan/architecture docs, no hooks. Do not recreate the originally proposed structure. | ChatGPT review, user approval | Workflow, repo structure |

## Pending (not approved — do not assume)

| ID | Decision needed | Notes |
|---|---|---|
| P-001 | Technology stack (frontend, backend, language) | Mobile-first experience; artifact form (web app vs native vs PWA) undecided |
| P-002 | System architecture | — |
| P-003 | Live data source / provider | Feasibility and cost unknown; see KI-001 |
| P-004 | Historical ball-by-ball data source | Must cover deliveries, players, venues, results; licence must permit use |
| P-005 | Database design and storage | — |
| P-006 | AI/LLM provider and its exact responsibilities | Must not produce numbers; only selection and explanation |
| P-007 | Demo mode: live matches vs historical match replay vs both | Docs mention "historical IPL replay"; see KI-002 |
| P-008 | Minimum sample-size thresholds and broadening hierarchy | Needed for 3.6–3.8, 3.12 |
| P-009 | Match phase definitions (e.g. powerplay 1–6, middle 7–15, death 16–20) | Standard convention, still needs confirmation |
| P-010 | Notification delivery channel (web push, in-app only, other) | Depends on P-001 |
| P-011 | User identity and persistence (accounts vs local profile) for preferences, watchlists and last-seen state | Required for catch-up (3.11) |
| P-012 | Implementation milestones and priority order | To be provided via ChatGPT |
| P-013 | Deployment strategy | — |

## Log

| Date | Entry |
|---|---|
| 2026-12-03 | Project initialised. D-001 to D-007 recorded from approved docs and initialisation prompt. P-001 to P-013 opened. |
| 2026-12-03 | M0 approved (D-008). Global-config precedence clarified in `CLAUDE.md` and `testing-and-qa.md`; limitation recorded in KI-009. Initial local commit made. |
