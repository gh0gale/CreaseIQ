# Testing and QA Rules

These rules override any global "TDD for everything / full suite after every change / auto-invoke reviewers / fixed coverage percentage per task" defaults for this project. No arbitrary coverage target applies to individual implementation tasks; coverage is judged by risk at milestone validation.

## While implementing (per step)

Lightweight only: syntax/type/compile checks, focused smoke tests, small targeted tests for high-risk logic (statistics, filters, event detection, leakage boundaries), verification of critical assumptions.

Write tests alongside code where they add value. Do not run the full regression suite or invoke QA/security agents after minor changes.

## At feature or milestone completion

One consolidated pass (use the `milestone-validation` skill): functional correctness, integration, relevant automated tests, regression, data integrity and statistical accuracy, security and privacy, error handling, significant edge cases, acceptance criteria.

## Loop limits

- Do not rerun unchanged test suites without a reason.
- Do not revalidate verified functionality unless later changes affect it.
- Do not apply speculative improvements just because a reviewer suggested them.
- Classify findings: **blocking**, **significant**, **optional**. Fix blocking and significant; record optional in `known-issues.md`.
- Run focused regression checks after fixes.
- If two meaningful correction cycles still reveal substantial new problems, stop and report. Never mark an incomplete or unsafe milestone as complete.

## Honesty

Report only commands actually run and results actually observed. State which tests were not run and why.
