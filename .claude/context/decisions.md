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
| D-009 | 2026-12-03 | P1 approved: functional modules F1 Tracking and Preferences, F2 Event Intelligence, F3 Match Intelligence, F4 Situational Player Intelligence, F5 Personalised Intelligence Feed, F6 Catch-up and Summaries, as defined in `docs/functional_requirements.md` | ChatGPT/user planning | All features |
| D-010 | 2026-12-03 | Deliverable is a deployed interactive product showcase (evaluator-facing website + fan-facing companion), not a production app. Principle: **simulate the match, not the intelligence.** Defined in `docs/showcase_requirements.md` | Assignment fit; avoids live-data and production infrastructure dependency | All |
| D-011 | 2026-12-03 | Historical IPL match replay (standard uninterrupted matches initially) is the primary demonstration mechanism, with play/pause, speed, step/seek, significant-moment navigation and restart | Real data without live API | F1–F6, showcase |
| D-012 | 2026-12-03 | Analytics, contextual intelligence, historical evidence, personalisation and grounded AI explanations must genuinely function. Personas (Aarav, Rajesh, Neha, Custom) are preference inputs, not scripted outputs; custom personas use the same engine. Guided sequence may use cached genuine outputs, transparently labelled | Credibility of showcase | F1, F5, showcase |
| D-013 | 2026-12-03 | Signature demos: Traditional vs intelligent experience; Same Match, Different Fans; simulated absence + catch-up | Communicate core value | Showcase |
| D-014 | 2026-12-03 | Showcase exclusions: production auth/registration/password recovery, persistent production accounts, production push, live cricket API integration, video streaming, full fantasy integration, multi-sport, production-scale infrastructure. Temporary persona/session state suffices; in-app notifications required | Deliverable scope | All |
| D-015 | 2026-12-03 | Standard T20 analytical phases: overs 1–6 powerplay, 7–15 middle, 16–20 death; over 20 = final over | Resolves KI-004 | F2–F4 |
| D-016 | 2026-12-03 | Independent per-persona state, including per-persona, per-match last-seen cursor; no production authentication | Resolves KI-005 product side | F1, F6 |
| D-017 | 2026-12-03 | In-app simulated notifications and replay-cursor spoiler protection; production push and broadcast-delay sync excluded | Resolves KI-006 product side | F2, F6 |
| D-018 | 2026-12-03 | Document precedence: for deliverable scope, `showcase_requirements.md` overrides production infrastructure implied in older docs; product vision unchanged | Avoid conflicting scope | All |
| D-019 | 2026-12-03 | Secondary features stay in the product vision; prioritisation deferred to P6 milestone planning. Basic final result is core | No unilateral removal/promotion | Planning |

## Pending (not approved — do not assume)

Planning stages per `docs/functional_requirements.md`: P2 data feasibility, P3 analytical methodology, P4 UX, P5 stack and architecture, P6 milestones.

| ID | Decision needed | Stage |
|---|---|---|
| P-003 | Historical cricket data provider(s); any optional live provider (not required for submission) | P2 |
| P-004 | Historical dataset coverage, quality, licensing and attribution | P2 |
| P-014 | Replay match selection (catalogue) | P2 |
| P-015 | Player attribute data (role, handedness, bowling style) availability and rights | P2 |
| P-008 | Metric definitions, denominators, extras handling, minimum sample sizes, broadening order | P3 |
| P-016 | Historical context matching methodology | P3 |
| P-017 | Statistical confidence/uncertainty methods | P3 |
| P-018 | Significance, pressure, summary-trigger thresholds and insight ranking | P3 |
| P-006 | AI provider and integration/grounding strategy | P3/P5 |
| P-019 | Final UI/UX design | P4 |
| P-001 | Technology stack | P5 |
| P-002 | System architecture | P5 |
| P-005 | Database and storage design; persistence and replay branch/reset behaviour | P5 |
| P-012 | Implementation milestones, priorities, acceptance tests | P6 |
| P-013 | Deployment infrastructure | P5/P6 |
| P-020 | Submission deadline | User |

Closed: P-007 (demo mode, D-011), P-009 (phases, D-015), P-010 (notification channel, D-017), P-011 (identity model, D-016; technical persistence moved to P-005).

## Log

| Date | Entry |
|---|---|
| 2026-12-03 | Project initialised. D-001 to D-007 recorded from approved docs and initialisation prompt. P-001 to P-013 opened. |
| 2026-12-03 | M0 approved (D-008). Global-config precedence clarified in `CLAUDE.md` and `testing-and-qa.md`; limitation recorded in KI-009. Initial local commit made. |
| 2026-12-03 | P1 approved (D-009 to D-019). Added `functional_requirements.md`, `showcase_requirements.md`, `data_requirements.md`. P-007, P-009, P-010, P-011 closed; P-014 to P-020 opened. |
