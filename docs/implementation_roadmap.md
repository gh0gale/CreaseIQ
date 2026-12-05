# Implementation Roadmap — P6

Status: approved on 3 December 2026 (D-040); M7 and M8 combined into one cycle after M6 (D-049, 4 December 2026). Each milestone ends with one consolidated validation and a handoff report. The next milestone starts only on explicit instruction.

Frontend integration may run alongside the backend milestones. Full IPL and T20I functionality is preserved, and ODI receives meaningful functionality through its own format-specific intelligence. Secondary features come after essential working functionality.

| Milestone | Scope | Key outputs |
|---|---|---|
| M0 | Repository initialisation | Done |
| M1 | Application and data foundation | Monorepo with FastAPI and Next.js; reproducible acquisition; normalised schema; versioned DuckDB/Parquet build; catalogue APIs without outcomes; development UI |
| M2 | Match state, metrics and replay engine (I1, I2) | Before- and after-event state; replacement staging; replay cursor API; metric catalogue functions with targeted tests; convention verification |
| M3 | Historical matching and statistical reliability (I3, I4) | Candidate populations from narrow to broad; cutoff enforcement; evidence tiers; Wilson intervals; scope disclosure |
| M4 | Contextual match and player intelligence (I5, I6) | Checkpoint benchmarks, chase difficulty, progression changes; roles, phase, matchup, entry and pressure insights |
| M5 | Preferences, personalisation and notifications (I7) | Persona state; ranking score S; grouping and deduplication; notification modes; catch-up model |
| M6 | Grounded AI, personalised feed and summaries (I8) | Evidence packages; provider adapter; validation; caching; fallback; catch-up and summaries |
| M7–M8 | Fan-facing interface and evaluator showcase (one combined cycle, D-049; implemented, awaiting review, D-051) | For You, Matches, Watchlist, Profile; evidence drill-down; design direction from ui_ux_design.md; guided demo, the three signature demonstrations, Behind the Intelligence panel, replay checkpoints (P-024) |
| M9 | Final validation and deployment, split into M9.1 production readiness (approved, D-058), M9.2 completely free deployment (configuration implemented, D-059; deployment awaits owner account actions) and M9.3 final review (on instruction only) | Consolidated QA, Playwright flows, deployment, documentation |

**ODI depth (P-023).** ODI gets the shared engine (M2) and separate benchmarks (M3–M4). ODI-specific intelligence follows after IPL and T20I reach parity, as time allows.
