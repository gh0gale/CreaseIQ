# Data and Statistical Integrity Rules

Non-negotiable. A suppressed insight is better than a misleading one.

## Never

- Fabricate cricket statistics, or present fictional, illustrative or mock data as verified historical evidence. The numbers in `docs/user_example.md` are illustrative and must never be used as real data or seed "facts".
- Let an LLM generate, round, adjust or "improve" a calculated number. AI only selects and explains values produced by deterministic computation over real data.
- Present a historical rate as a current win probability or prediction.
- Pool IPL and T20I indiscriminately, or mix ODI with T20 performance statistics (D-022). Disclose any combined-competition scope.
- Infer pitch conditions from venue averages or weather.
- Leak future information in replay: current-match facts only up to the replay cursor; historical reference matches must finish before the replay match begins, and the replay match itself is excluded from benchmarks. Never infer future lineups, bowling changes or outcomes from later deliveries.

## Always

- Label each value as **live** (current replay match state), **historical**, **derived** or **prediction/estimate**.
- Show sample size, time period, competition, filters, benchmark definition and source wherever historical statistics appear (detail may be on demand).
- Qualify small samples explicitly; suppress claims whose sample falls below the approved minimum (threshold pending approval — see `decisions.md`).
- Adaptive comparison is the normal path (D-026): when exact filters are sparse, broaden transparently (e.g. specific opponent/venue → comparable target band → general phase record) and disclose the broadened scope.
- Treat venue averages as venue history, not as today's pitch condition. Pitch assessments need separate evidence or must be labelled inference.
- Keep confirmed events distinct from estimates in notifications and the feed.
- Label cached AI output and factual fallbacks; cached text must match its inputs and never show stale facts as current.
- Label archive-derived totals as "in available ball-by-ball data", not official career figures.
- Keep statistical computations reproducible and covered by targeted tests.
