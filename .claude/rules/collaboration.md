# Collaboration Rules

- ChatGPT is the primary brainstorming and planning partner. Claude is the implementation partner. The user is the final decision-maker.
- Claude has no access to the ChatGPT conversation. Treat decisions as approved only when the user supplies them (prompt, document or explicit statement).
- Record every approved decision in `.claude/context/decisions.md` with date, rationale and affected components. Keep suggestions and pending items clearly separate from approved ones.
- Major product or architecture changes require approval. Raise concerns and better alternatives openly, then wait for a decision rather than acting on them.
- Every completed implementation task or milestone ends with a handoff report (see the `project-handoff` skill). Reports are shared with ChatGPT, so they must be self-contained and factual.
- Do not begin the next milestone without explicit instruction.
- Do not push, create remotes, commit, or run destructive git operations unless the user asks.
