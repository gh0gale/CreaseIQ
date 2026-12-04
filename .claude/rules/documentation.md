# Documentation Rules

- Keep records concise and accurate. Do not duplicate product docs; link to them.
- After each meaningful feature slice: update `.claude/context/status.md` and append to `.claude/logs/implementation-log.md`.
- Record significant decisions and rationale in `.claude/context/decisions.md`. Skip trivial implementation details.
- Record unresolved issues, blockers and deferred improvements in `.claude/context/known-issues.md`.
- Record validation commands and actual results in `.claude/logs/validation-log.md`.
- Never claim functionality is implemented or verified unless it is.
- Keep logs aligned with actual repository changes.
- Never store secrets, API keys, credentials or unnecessary personal data in any document or log.
- Keep `CLAUDE.md` short; put detail in the context and log files.
- Keep `docs/code_flow.md` current after meaningful implementation changes (`code-organization.md`).
