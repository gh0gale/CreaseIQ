---
name: feature-implementation
description: Implement an approved feature slice or milestone for the cricket companion, implementation-first, with proportionate checks and record updates. Use when the user hands over an approved implementation prompt or milestone.
---

# Feature Implementation

## When to use

The user provides an approved milestone or feature prompt. Not for brainstorming, planning unapproved work, or validation of a finished milestone (use `milestone-validation`).

## Steps

1. **Confirm scope.** Read the prompt, `.claude/context/status.md`, relevant entries in `decisions.md`, and only the product doc sections the feature traces to. List the acceptance criteria. If the prompt conflicts with approved docs or decisions, stop and ask.
2. **Inspect.** Read the code the slice touches. Identify reusable pieces and dependencies. Do not add dependencies or abstractions that the slice does not need.
3. **Implement the whole slice.** Build it end to end. Handle meaningful edge cases as you go (missing/late data, sparse history, empty states, API errors). Follow `.claude/rules/data-integrity.md` for every number shown to users.
4. **Light checks only.** Syntax/type/compile, a focused smoke run, and small targeted tests for high-risk logic (statistics, filters, broadening, event detection, leakage). No full-suite runs or reviewer agents per edit.
5. **Delegate sparingly.** Use the `data-intelligence` or `frontend-ux` agent only for an independent, clearly bounded sub-task.
6. **Finish the milestone** before consolidated validation. Record deferred non-blocking items in `known-issues.md`.
7. **Update records and report** using the `project-handoff` skill. Status is "Implemented, pending milestone-level validation" unless validation has actually run.

## Do not

- Expand scope, pick the stack, or change architecture without approval.
- Refactor working code without a concrete reason.
- Claim tests passed that were not run.
