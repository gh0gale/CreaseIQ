# Intelligence System Design — P3 (I1–I8)

Status: **approved by ChatGPT and the user, 3 December 2026 (D-030 to D-037).** It is recorded here as approved. Implementation is phased by [implementation_roadmap.md](implementation_roadmap.md).

Companion documents:
- [metric_catalogue.md](metric_catalogue.md): metric formulas.
- [intelligence_policies.md](intelligence_policies.md): matching, reliability, ranking and AI policies, with the provisional configuration values.

It builds on these approved documents:
- [functional_requirements.md](functional_requirements.md) (F1–F6)
- [showcase_requirements.md](showcase_requirements.md)
- [data_requirements.md](data_requirements.md)
- [data_feasibility_report.md](data_feasibility_report.md)

## Principles

- **Deterministic facts, AI explanation.** Every number comes from deterministic computation over Cricsheet data. AI only selects and explains eligible evidence (I8).
- **Leakage boundaries are enforced in the backend.** Each piece of intelligence is bounded by two separate limits:
  - The **historical cutoff.** Reference matches must finish before the replay match begins, and the replay match itself is excluded.
  - The **replay cursor.** Current-match facts are only those up to the visible delivery.
- **Evidence eligibility precedes personalisation (I4 before I7).** Personalisation can choose among eligible insights. It can never make an ineligible insight eligible.
- **Adaptive comparison is the normal path (D-026).** When an exact comparison is too sparse, the system moves to a broader one and states the broader scope.
- **One shared, format-aware engine.** IPL, men's T20I and men's ODI share one engine. ODI and T20 performance statistics are never mixed (D-022).

## Logical components

These are logical components inside one modular monolith; see [system_architecture.md](system_architecture.md).

| Id | Component | Inputs | Outputs | Milestone |
|---|---|---|---|---|
| I1 | Match state and format intelligence | Normalised deliveries, format config, replay cursor | Before- and after-event state, involvement, resources | M2 |
| I2 | Metric catalogue | Eligible delivery and innings observations | Numerators, denominators, rates, undefined flags | M2 |
| I3 | Historical context matching | Current state, metric, cutoff | Candidate comparison populations with scope descriptors | M3 |
| I4 | Statistical reliability | Populations and metric values | Evidence tier, intervals, suppression decision | M3 |
| I5 | Contextual match intelligence | State plus I3/I4 | Checkpoint benchmarks, chase difficulty, progression changes | M4 |
| I6 | Situational player intelligence | State plus I3/I4 | Role, phase, matchup, entry and pressure insights | M4 |
| I7 | Personalisation and ranking | Eligible insights, persona preferences | Ranked feed, grouped insights, notification decisions | M5 |
| I8 | Grounded AI | Evidence packages | Validated structured explanations, or a factual fallback | M6 |

## I1 — Match state and format intelligence

- **One engine.** A single deterministic processing engine serves every format. Format, competition and playing conditions come from explicit configuration:
  - scheduled overs and balls per over;
  - analytical phases;
  - era (IPL pre-2023 and 2023+, D-027).
- **Analytical phases:**
  - T20: overs 1–6, 7–15 and 16–20.
  - ODI: overs 1–10, 11–40 and 41–50.
- **Analytical phases are not fielding restrictions.** The analytical phases are fixed definitions. The actual fielding restrictions recorded in Cricsheet `powerplays` are stored separately.
- **Three separate counters are kept per delivery:**
  - the recorded over boundary, i.e. the over index;
  - the legal-delivery count;
  - the recorded delivery sequence.

  Over position is never derived from a legal-ball count alone, because miscounted overs exist.
- **State is held twice for every delivery:** once *before* the event and once *after* it. Pre-delivery analysis uses only the before-event state.
- **Player state:**
  - **Involvement:** batters at the crease, the current bowler, and who has batted or bowled so far.
  - **Availability:** who is out, who is retired, and who is absent hurt.
  - **Resources:** wickets in hand, balls remaining, and overs used and remaining against each bowler's quota.
- **Replacements and involvement staging:**
  - A recorded replacement (impact player, concussion or supersub) takes effect only at the delivery on which Cricsheet records it. Future substitutions are never revealed early.
  - Confirmed player involvement, such as a new batter or bowler, is staged before that delivery's outcome is released.
- **Eligibility:**
  - The historical cutoff and the replay-position boundary are enforced independently of each other.
  - Replay eligibility is a property of the match (the standard filter from the feasibility report §3.3). Historical eligibility is decided per metric (metric_catalogue).
- **Unsupported situations become explicit limitations, never invented state.** Examples are DLS-revised targets, super overs, miscounted overs, and missing deliveries.
- **No AI is involved in any factual state calculation.**

## I2 — Statistical metric definitions

- **Every metric is defined in [metric_catalogue.md](metric_catalogue.md).** Each definition gives:
  - the formula, numerator and denominator;
  - the observation unit;
  - the eligible records;
  - what happens when the value is undefined.
- **Rates are built from raw totals.** The system aggregates numerators and denominators. It never averages precomputed rates.
- **Observation units are kept separate:** deliveries, overs, innings and distinct matches.
- **Totals carry their scope.** Every total is labelled "in available ball-by-ball data". None is an official career total.
- **Ambiguous conventions are checked first.** Wides and no-balls, the different kinds of extras, credited wickets, run-outs, non-boundary fours and sixes, and retirements are verified against the MCC Laws and the ICC playing conditions before the final metric code is written in M2.

## I3 — Historical context matching

- **Matching is adaptive, rule-based and specific to each metric.**
- **Hard constraints, which are never relaxed:**
  - the historical cutoff;
  - the correct format;
  - the correct player identity for a player claim, and both identities for a matchup claim;
  - metric validity;
  - the applicable data-quality requirements.
- **Flexible dimensions, which vary by metric:** competition, era, venue, opposition, historical period, comparable scoring requirement, and remaining resources.
- **Several candidate populations are generated, from narrow to broad.** The most relevant comparison with statistical support is chosen, not the most specific one.
- **A relaxed condition retires the claim that depended on it.** If the defining condition of a narrow claim is relaxed, that narrow claim is dropped. The text is never re-labelled to keep it alive.
- **Pooling across competitions (D-022, D-025, D-027):**
  - IPL and T20I individual statistics and matchups may be pooled selectively. The contribution of each competition is preserved, and the pooled scope is disclosed.
  - Team, venue, outcome and resource-sensitive benchmarks stay specific to one competition and era.
  - ODI and T20 are never mixed.
  - T20I comparisons account for opposition strength, using Full Member status as the initial proxy.
- **Initial matching bands** are listed in [intelligence_policies.md](intelligence_policies.md). They are configurable and have not been validated empirically.

## I4 — Statistical reliability

- **Evidence tiers.** Each insight is graded descriptive, standard or stronger, using the thresholds in [intelligence_policies.md](intelligence_policies.md). Anything below the descriptive tier is suppressed.
- **Sample size is not the only test.** The system also weighs:
  - the number of distinct matches;
  - how similar the historical context is;
  - how recent the data is;
  - data completeness;
  - whether the competitions are compatible;
  - the uncertainty specific to the metric.
- **Intervals.** Wilson intervals are used for binary outcomes that are sufficiently independent, at match or innings level. Correlated delivery observations are never treated as independent matches.
- **Outcome definitions.** Ties, regulation outcomes, super-over outcomes and no-results each have an explicit definition.
- **No win probabilities.** A historical frequency is never labelled as a calibrated win probability for the current match.

## I5 — Contextual match intelligence

- **Checkpoint comparisons:** score and wickets at a given over, compared with the medians and percentiles of eligible historical innings.
- **Scoring benchmarks** are specific to the competition, the era and the resources remaining. Venue comparisons are used only where the venue sample supports them.
- **First-innings projections:** the distribution of runs historically scored from a similar state. This is a distribution, not a point prediction.
- **Chase difficulty:** how often similar requirements were met historically, given the resources available.
- **Progression changes** are reported only when they are observable, for example run-rate shifts, wicket clusters, or a change in the required rate. There is no arbitrary momentum score.
- **Format-specific settings:** analytical windows and thresholds are set per format, and ODI has its own separate benchmarks.
- **No core win-probability model.**

## I6 — Situational player intelligence

- **Roles** are derived from each player's eligible historical participation, such as opener, middle order, finisher, powerplay bowler or death bowler.
- **Bowling contexts:** opening overs, the start of a spell, phase-specific bowling, and the final over.
- **Batting contexts:** entry point, opening, middle order, finishing, and chasing.
- **Matchups:** a direct batter-against-bowler matchup is reported only when both player identities are certain.
- **Venue and opposition comparisons** are made where the sample supports them.
- **Pressure situations** are compared adaptively, for example the runs required band combined with the balls remaining.
- **Player performance is kept separate from team outcomes.**
- **Contribution relative to context** is measured against equivalent exposure in comparable circumstances.
- **There is no universal player-impact score, and no player statistics or conditions are fabricated.**

## I7 — Personalisation and ranking

- **Eligibility comes first** (I4), then the ranking score `S = 0.35U + 0.25M + 0.20C + 0.15E + 0.05N`, where:
  - U is user relevance;
  - M is match significance;
  - C is contextual relevance;
  - E is evidence quality;
  - N is novelty.
- **Every dimension is normalised to the range 0–1.** The weights are configurable and have not been validated (see the policies document).
- **Feed hygiene:** related insights are grouped and duplicates suppressed, while significant match-wide context is kept.
- **Initial feed layout:**
  - an overview of the current match;
  - one primary insight;
  - up to three supporting insights;
  - a catch-up when relevant.
- **Notifications are separate from feed ranking.** The notification modes are Minimal, Balanced, Detailed and Silent.
- **Each persona is independent,** with its own preferences and its own viewed history and notification history.

## I8 — Grounded AI

- **Input.** The model receives structured evidence packages: eligible facts with IDs, scope, cutoff and the limitations that must be stated. It never receives raw, unrestricted match files.
- **Output.**
  - The model writes structured JSON whose claims reference evidence IDs. It may choose complementary supported observations within the package.
  - Every response is validated for schema, references, numerical consistency against the package, temporal scope, and the required limitations.
- **Numbers on screen.** Numerical tiles are rendered directly from the analytical outputs, never from AI text.
- **When generation happens.** It is triggered by a material change in the match, not by every delivery.
- **Caching.**
  - Analytical caches and AI caches are kept separate.
  - The cache key includes the versions of the dataset, metric, context, cutoff, evidence package, preferences and prompt.
  - A genuinely cached explanation is labelled as cached.
- **Failure handling.**
  - One bounded retry, then a deterministic factual fallback.
  - A stale response is rejected after the replay cursor or the persona changes.
- **Provider.** The provider sits behind its own adapter, so it can be swapped. There is no model training, no unnecessary vector database and no multi-agent orchestration.

**M6 implementation.** `backend/shared/ai/` holds the provider (`provider.py`) and the grounding checks (`grounding.py`). F5 explanations (`features/f5_feed/explanation.py`), F6 summaries (`features/f6_summaries/summaries.py`) and F1 natural-language preferences (`features/f1_tracking/tracking.py`) each build their own bounded package and validation and fall back to deterministic text. Validation is deterministic and conservative; it cannot prove that every sentence is semantically correct (see KI-041). Concrete values: `docs/intelligence_policies.md` (M6).
