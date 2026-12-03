# Development Rules

## Priorities (in order)

1. Functional completeness of the approved milestone.
2. Alignment with the product documents in `docs/`.
3. Correctness and data integrity.
4. Meaningful user experience.
5. Maintainability and appropriate security.
6. Proportionate validation.

## Practice

- Implement complete, coherent feature slices, not isolated micro-tasks.
- Prefer the simplest design that works. No premature optimisation, speculative abstraction or unnecessary dependencies.
- Reuse existing code before writing new code.
- Handle meaningful edge cases while implementing (missing data, empty states, sparse history, API failure).
- Do not refactor working code without a concrete reason.
- Preserve existing functionality and user changes.
- Stay inside the approved milestone. Note out-of-scope ideas in `known-issues.md` or the report instead of building them.

## Always fix immediately

Critical security issues, data integrity failures, incorrect statistical calculations, destructive operations and blocking defects.

## May defer to milestone validation

Minor improvements, speculative edge cases, low-impact optimisations and non-blocking debt. Record them in `.claude/context/known-issues.md`.

## Not allowed without approval

Choosing or changing the technology stack, architecture, data provider, database design or AI provider.
