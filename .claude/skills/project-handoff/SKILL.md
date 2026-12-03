---
name: project-handoff
description: Close out a task or milestone - update status, logs, decisions and known issues, then produce the structured 10-section report the user shares with ChatGPT. Use at the end of every implementation task or milestone.
---

# Project Handoff

## Steps

1. Collect facts: files created/modified (`git status`, `git diff --stat`), decisions made, checks actually run and their results, open issues.
2. Update records:
   - `.claude/context/status.md` — current state and handoff section.
   - `.claude/logs/implementation-log.md` — append an entry (date, milestone id, objective, implemented, files, decisions, validation, remaining issues, status).
   - `.claude/context/decisions.md` — only for significant decisions; mark approval state.
   - `.claude/context/known-issues.md` — new or resolved issues.
   - `.claude/logs/validation-log.md` — if validation ran.
3. Produce the report below. It must stand alone for a reader (ChatGPT) who cannot see the repo or this session.

## Report format

1. **Implementation Summary** — what was implemented and why.
2. **Files Created or Modified** — path + one-line change.
3. **Technical Decisions** — significant choices and any deviation from the approved plan.
4. **Testing and Validation** — commands actually run, actual results, tests not run and why. Never fabricate.
5. **Acceptance Criteria** — satisfied / partially satisfied / not satisfied.
6. **Known Issues and Limitations** — blocking, non-blocking, debt, assumptions, risks.
7. **Manual Validation Required** — precise steps with expected outcomes, or "None required".
8. **Documentation and Context Updates** — records updated.
9. **Overall Status** — one of: Complete / Implemented, pending milestone-level validation / Partially complete / Blocked.
10. **Next Step** — logical next step or decision required. Do not start it without instruction.
