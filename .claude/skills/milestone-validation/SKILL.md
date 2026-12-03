---
name: milestone-validation
description: Consolidated validation pass for a completed feature or milestone - acceptance criteria, integration and regression tests, data integrity, security, defect classification, bounded fixes. Use only at feature/milestone completion, never after individual edits.
---

# Milestone Validation

## When to use

A complete feature or milestone is implemented and the user asks for validation, or the milestone prompt requires it. Never after a single edit.

## Steps

1. **Criteria.** List the milestone's acceptance criteria from the approved prompt and `docs/`.
2. **Run checks.** Build/compile, relevant automated tests, integration across the affected components, focused regression on previously verified features the milestone touched. Record every command and its actual output summary.
3. **Data integrity.** For each user-facing statistic: computed from real data, correct filters, sample size shown, small samples qualified or suppressed, broadening disclosed, no leakage past the replay point, no LLM-altered numbers, historical vs prediction labelled.
4. **Security and privacy.** Secrets not in code or logs, input validated at boundaries, no unnecessary personal data stored.
5. **UX.** Loading, empty and error states; acceptance flows for the relevant personas.
6. **Optional review.** Invoke the `qa-review` agent once for an independent pass if the milestone is large or high-risk.
7. **Classify findings:** blocking / significant / optional. Fix blocking and significant within approved scope; rerun only affected checks. Record optional items in `known-issues.md`.
8. **Bound the loop.** After two meaningful correction cycles with substantial new problems, stop and report.
9. **Record.** Append to `.claude/logs/validation-log.md`, update `status.md`, then produce the report via `project-handoff`.

## Output

Validation summary: criteria met / partial / unmet, commands and actual results, defects by class with resolution, remaining limitations, manual validation steps for the user.
