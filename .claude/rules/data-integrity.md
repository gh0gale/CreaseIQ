# Data and Statistical Integrity Rules

Non-negotiable. A suppressed insight is better than a misleading one.

## Never

- Fabricate cricket statistics, or present fictional, illustrative or mock data as verified historical evidence. The numbers in `docs/user_example.md` are illustrative and must never be used as real data or seed "facts".
- Let an LLM generate, round, adjust or "improve" a calculated number. AI only selects and explains values produced by deterministic computation over real data.
- Present a historical rate as a current win probability or prediction.
- Use data from after the simulated moment when replaying or evaluating a historical match (no leakage: only deliveries and matches strictly before the replay point may feed comparisons).

## Always

- Label each value as **live**, **historical**, **derived** or **prediction/estimate**.
- Show sample size, time period, competition, filters, benchmark definition and source wherever historical statistics appear (detail may be on demand).
- Qualify small samples explicitly; suppress claims whose sample falls below the approved minimum (threshold pending approval — see `decisions.md`).
- When exact filters are sparse, broaden transparently (e.g. specific opponent/venue → comparable target band → general phase record) and disclose the broadened scope.
- Treat venue averages as venue history, not as today's pitch condition. Pitch assessments need separate evidence or must be labelled inference.
- Keep confirmed events distinct from estimates in notifications and the feed.
- Keep statistical computations reproducible and covered by targeted tests.
