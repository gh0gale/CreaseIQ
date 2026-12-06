# CLAUDE.md

Project guidance for Claude Code. Keep this file short; detail lives in `.claude/context/` and `.claude/logs/`.

## Project

**Personalised AI Cricket Companion** — Dream11 internship assignment: one AI-powered artifact that solves a real problem fans face while following a live match.

It combines **user context + live match context + historical cricket context** to proactively deliver personalised, contextual and statistically reliable insights. Three pillars: **Track** (never miss what matters), **Understand** (what the situation means), **Analyse** (how players perform in comparable situations).

Scope: limited-overs cricket (D-020): IPL and men's T20I with full F1–F6, men's ODI included with depth set at P6; no Test cricket. Supersedes the "T20/IPL" scope in the older docs. Proactive, not chatbot-first. Historical data: Cricsheet (D-021).

**Deliverable:** a deployed interactive product showcase, not a production app. **Simulate the match, not the intelligence:** historical IPL matches are replayed; analytics, evidence, personalisation and grounded AI must genuinely work. Personas are preference inputs, never scripted outputs. Summary: [.claude/context/project-context.md](.claude/context/project-context.md).

## Source of truth

Approved product requirements (do not rewrite, simplify or expand without explicit approval):

- [docs/problem_statement.md](docs/problem_statement.md)
- [docs/proposed_solution.md](docs/proposed_solution.md)
- [docs/user_example.md](docs/user_example.md) — personas and numbers there are **illustrative, not real data**
- [docs/functional_requirements.md](docs/functional_requirements.md) — approved modules F1–F6 (P1)
- [docs/showcase_requirements.md](docs/showcase_requirements.md) — approved deliverable; overrides older docs on deliverable scope
- [docs/data_requirements.md](docs/data_requirements.md) — logical data needs
- [docs/data_feasibility_report.md](docs/data_feasibility_report.md) — P2 data audit (approved)
- [docs/intelligence_system_design.md](docs/intelligence_system_design.md), [docs/metric_catalogue.md](docs/metric_catalogue.md), [docs/intelligence_policies.md](docs/intelligence_policies.md) — P3 I1–I8 (approved; numeric values provisional)
- [docs/ui_ux_design.md](docs/ui_ux_design.md) — P4 direction; [docs/system_architecture.md](docs/system_architecture.md) — P5 stack and architecture; [docs/implementation_roadmap.md](docs/implementation_roadmap.md) — P6 milestones M0–M9

## Collaboration model

- **ChatGPT** — product and technical planning partner (in a separate conversation Claude cannot see).
- **Claude** — implementation partner.
- **User** — product owner, final decision-maker, relays prompts and reports between the two.

Claude may raise concerns and suggest alternatives, but does not change approved requirements, pick the stack, or make major architecture decisions without approval. Details: [.claude/rules/collaboration.md](.claude/rules/collaboration.md).

## Current state

P1–P6 and M1–M6 (including M6-V) approved (D-009 to D-051). Combined M7–M8 cycle implemented (D-051); M7–M8-R and R2 redesigns done and direction approved (D-052 to D-054); final product polish accepted (D-054); final guided-experience corrections approved and product frozen (D-056); M9.1 production readiness approved (D-058; D-057: AI budget and persistent cache in `shared/ai/store.py`, API protection in `app/protection.py`, Playwright suite in `frontend/e2e/`, Docker and `render.yaml`, [docs/deployment_runbook.md](docs/deployment_runbook.md)); P-013 decided: completely free hosting, public AI cache-only (D-058); **M9.2 deployed** (Vercel Hobby https://creaseiq-live.vercel.app, Render Free https://creaseiq-api.onrender.com; D-059 to D-061; closure verified at commit `68f89b2`; UptimeRobot monitor created by the owner; **M9.2 complete**, D-062); owner approvals and accepted limitations recorded (D-063); **M9.3** brand symbol, icons, social preview, metadata, submission README and proposed future architecture deployed at commit `9bb7b7c` and verified; **M9.3 technically complete** (D-064, D-065). **M9.4** mobile experience and attention-aware delivery implemented and validated locally (D-066), plus an owner-review correction cycle (D-067: type-aware glance wording in `features/f5_feed/glance.ts`, evidence values at every depth); approved by the owner after physical iPhone testing (D-068); deployed at commit `53e9d83` and verified; **M9.4 complete and closed** (D-069). Assignment not submitted (only the owner confirms submission). Provisional product name CreaseIQ (P-028). AI uses Gemini (`gemini-3.5-flash-lite`) with `GEMINI_API_KEY` in the git-ignored `backend/.env`; without it every AI path uses labelled deterministic fallbacks. Code: `backend/` (`app/` thin routes, `f0_data/` data build, `shared/` cricket rules, replay, history and db, `shared/ai/` provider, grounding and budget/cache store, `tools/` dataset and prepared-AI CLIs, `features/` F1 tracking, F2 events, F3 match and F4 player intelligence, F5 feed and explanations, F6 summaries), `frontend/` (Next.js; `app/` routes `/`, `/start`, `/experience`; `features/` F1–F6 fan companion; `showcase/` evaluator layer; `shared/`; `lib/`). Code map and flows: [docs/code_flow.md](docs/code_flow.md). Data in git-ignored `data/`; pinned sources in `backend/dataset.lock.json`. Setup and commands: [README.md](README.md). Run Python tools as `python -m ...` (KI-020). Check [.claude/context/status.md](.claude/context/status.md) before any work.

## How we work

**Discuss → Decide → Plan → Implement → Complete Milestone → Validate → Review → Proceed.**

- Implementation-first: build complete feature slices, light checks while building, consolidated validation at milestone end. No per-edit full test runs or repeated review loops.
- Statistical integrity is non-negotiable: never fabricate stats; disclose sample sizes; suppress unreliable insights.
- After every task or milestone, produce the report in the format defined by the `project-handoff` skill.
- Do not start the next milestone without explicit instruction.

Rules (auto-loaded from `.claude/rules/`): collaboration, development, code-organization, testing-and-qa, product-scope, data-integrity, documentation. Code layout and file-boundary conventions: [.claude/rules/code-organization.md](.claude/rules/code-organization.md).

### Precedence over global user config

This machine's global `~/.claude` config (ECC rules: mandatory TDD-first, 80% coverage gates, auto-invoking planner/reviewer agents after every change) is generic. **For this project, the rules in `.claude/rules/` take precedence** where they conflict — in particular the milestone-based testing cadence, no per-task coverage targets, and "invoke agents only when they add value". Do not modify the global config.

Claude Code loads both global and project instructions with no guaranteed override order, so this precedence cannot be strictly verified. When in doubt, follow the approved workflow in `.claude/rules/testing-and-qa.md` and the current implementation prompt.

## Skills and agents

| Name | Type | Use when |
|---|---|---|
| `feature-implementation` | skill | Implementing an approved feature slice or milestone |
| `milestone-validation` | skill | A whole feature/milestone is done — not after each edit |
| `project-handoff` | skill | End of a task/milestone: update records, produce report for ChatGPT |
| `data-intelligence` | agent | Cricket data, historical stats, reliability, leakage checks |
| `frontend-ux` | agent | Implementing approved UI flows |
| `qa-review` | agent | Milestone-boundary review only |

## Context recovery (new session)

1. Read this file.
2. Read [.claude/context/status.md](.claude/context/status.md) (state + handoff).
3. Consult [.claude/context/decisions.md](.claude/context/decisions.md) and, once they exist, the implementation plan and architecture docs.
4. Read only the product docs and code relevant to the task.
5. If the repo disagrees with the docs, report the inconsistency before proceeding.

Do not read every historical log by default.

## Project records

| File | Purpose |
|---|---|
| `.claude/context/project-context.md` | Condensed product context, features, boundaries |
| `.claude/context/decisions.md` | Approved, pending and rejected decisions with rationale |
| `.claude/context/status.md` | Milestone status + current handoff |
| `.claude/context/known-issues.md` | Open issues, ambiguities, tech debt |
| `.claude/logs/implementation-log.md` | Per-task implementation record |
| `.claude/logs/validation-log.md` | Commands run and actual results |

`implementation-plan.md` and `architecture.md` are created in `.claude/context/` once ChatGPT and the user approve them.

Never store secrets, API keys or personal user data in any of these files.
