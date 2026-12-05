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
| M9 | Final validation and deployment: M9.1 production readiness (approved, D-058), M9.2 completely free deployment (deployed and closed, D-059 to D-063), M9.3 branding, social metadata, submission documentation and proposed future architecture (implemented, pending owner review and deploy, D-064) | Consolidated QA, Playwright flows, deployment, documentation |

**ODI depth (P-023).** ODI gets the shared engine (M2) and separate benchmarks (M3–M4). ODI-specific intelligence follows after IPL and T20I reach parity, as time allows.

## Future product roadmap (proposed, not scheduled)

Proposed only: no dates, budgets or scale targets are implied. Each phase depends on the ones before it. The architecture is in [system_architecture.md](system_architecture.md#proposed-future-production-architecture--not-implemented-in-the-current-prototype).

| Phase | Scope | Depends on | Reuses from the prototype |
|---|---|---|---|
| 1. Live-data foundation | Licensed live data, provider adapter, identity resolution, ordered idempotent event log, real-time match state, corrections and recovery | A data licence | Normalisation, conventions, reducer, triggers, history, F3/F4 |
| 2. Standalone product | Accounts, persistent preferences and follows, real-time web app (SSE), React Native app, cross-device state | Phase 1 for live matches; replays can ship earlier | F1, F5, the fan app in `frontend/src/features` |
| 3. Notifications and attention | Push (FCM, APNs, Web Push), delivery policy, background and foreground state, persistent catch-up anchors, feedback and snooze (deferred today, KI-036) | Phase 2 accounts | F2 policy, F6 catch-up |
| 4. Dynamic grounded AI | Production generation with a shared explanation cache, per-user and global budgets, quality monitoring, depth personalisation | Phase 2 (identity for budgets) | `shared/ai` provider, grounding, cache, budget, fallback |
| 5. Streaming-platform integration | Embeddable companion, overlays synchronised to the partner's match clock, partner API or SDK | A partner agreement and rights; phases 1 to 4 | The intelligence API, simulated overlay concept |
| 6. Scale and improvement | Many concurrent matches, a broker if needed, Redis, a columnar analytical store, reliability engineering, ranking refinement from feedback | Real traffic evidence | Policies and evidence contracts |

### Proposed evaluation metrics (none measured yet)

- **Notification relevance:** the share of alerts rated useful.
- **Coverage:** whether important moments for followed players were surfaced.
- **Fatigue:** dismissals, Silent mode adoption, alerts per fan per match.
- **Insight usefulness:** explicit feedback on insights.
- **Catch-up:** comprehension after a catch-up (short checks) and time to understand a situation.
- **Correctness:** historical evidence correctness (automated recomputation) and AI grounding pass rate and fallback rate.
- **Freshness and latency:** insight freshness, and end-to-end latency from provider event to delivery.
- **Cost:** AI cost per useful explanation.

No user study, engagement or commercial result exists for the prototype.
