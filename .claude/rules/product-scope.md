# Product Scope Rules

- The product is a personalised AI limited-overs cricket companion (D-020): IPL and men's T20I with full F1–F6; men's ODI included with depth set at P6; Test and other franchise leagues excluded initially. One shared format-aware system, not separate apps.
- The deliverable is a replay-based interactive product showcase (`docs/showcase_requirements.md`). Simulate the match, not the intelligence: analytics, personalisation and grounded AI must genuinely work. Personas are preference inputs, never hardcoded outputs.
- Also excluded for the deliverable: production auth/accounts/password recovery, real push notifications, live cricket API integration, video streaming, full fantasy integration, production-scale infrastructure. Session state and in-app notifications suffice.
- User value beats technical sophistication.
- The primary experience is proactive, contextual intelligence delivered at the point of relevance — not a chatbot.
- Every feature must trace to `docs/proposed_solution.md` and `docs/functional_requirements.md`. Personalisation must reflect both the user's interests and the current match context.
- Functional scope is F1–F6 in `docs/functional_requirements.md`. Secondary items stay in scope; their priority is set at P6. Do not remove or promote them unilaterally.
- Out of scope (per proposed_solution §8): audio summaries, generic conversational cricket assistant, fantasy points calculation, fantasy leaderboard integration, multi-sport, social features, live streaming, betting recommendations, news portal, unvalidated exact predictions, dedicated advanced fielding analytics.
- Temporary fantasy tracking tracks actual cricket performance only — no fantasy points.
- Do not collect age, income, occupation or precise location; they are not needed for personalisation.
- Do not add unrelated functionality. Propose scope changes; do not implement them.
