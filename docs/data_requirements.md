# Data Requirements — P1

Status: approved logical requirements, 3 December 2026. No provider, database or schema selected. P2 must verify availability, coverage, licensing, cost and feasibility. Essential means needed for core demo capability; conditional means use when supported or degrade transparently. Derived fields are calculations, not additional provider requirements.

## 1. Match and replay inputs

| Data | Priority | Consumers / notes |
|---|---|---|
| Stable match ID, date, format, competition, season | Essential | Replay catalogue, time cutoff, F1–F6 |
| Stable team IDs/names and player IDs/names/aliases | Essential | F1–F6, identity resolution; avoid same-name collisions |
| Venue ID/name | Essential for venue comparisons | F3/F4; fallback competition comparison if absent |
| Teams, lineup/participants | Essential for recommendations and resources | F1/F2/F3; distinguish official XI from inferred participants |
| Toss and decision, announced XI timing | Conditional | F2; untimed metadata is not a timestamped announcement |
| Innings, batting/bowling teams, ordered deliveries | Essential | Replay and historical analytics |
| Delivery identity/order, over, legal-delivery eligibility | Essential | State, dedup, replay; extras may not advance legal ball count |
| Batter, non-striker, bowler per delivery | Essential | F2/F4 matchups and involvement; no look-ahead |
| Runs off bat, total runs, extras and type | Essential | Correct score and player metrics |
| Wicket type, dismissed player, credited bowler and fielders where recorded | Essential for wickets; conditional fielding detail | F2/F4; run-outs not credited to bowler |
| Target, innings length, result and status | Essential | F3/F6; reveal outcome only at appropriate cursor |
| Revised target, interruptions, substitutions and special innings | Conditional | Graceful unsupported handling; initial replay standard uninterrupted IPL |
| Verified pitch/weather, delivery type, shot/tracking data | Optional | No claim without supporting data |

## 2. Historical reference corpus

Use ordered historical ball-by-ball matches with the same core fields, sufficient earlier seasons, normalized identifiers and dates. Reference matches must finish before replay match begins (or use conservative date cutoff when precise times unavailable); exclude replay match entirely from reference benchmarks. Current match observations can be used only through cursor. Record dataset version, coverage, provenance, licensing/attribution and known missing fields. Historical result may be used as an outcome label for completed reference matches, never as current replay input before result.

| Historical requirement | Enables |
|---|---|
| Innings totals, score states before/after deliveries, legal-ball counts | F3 phase and resource-adjusted benchmarks |
| Targets, wickets remaining, outcomes | F3 comparable chases/defences, F4 pressure intelligence |
| Batter entry position, entry over/score/wickets/target | F4 entry-specific comparisons |
| Player deliveries by phase, role, opposition, venue and period | F4 batting/bowling statistics |
| Batter-bowler pair deliveries and dismissal types | F4 matchup metrics |
| Completed over/spell/innings and match outcomes | F4 opening/final-over and team outcome frequencies |
| Player role, handedness, bowling style | Conditional enrichment; infer typical phase/role only from prior data with clear definition; style/hand require verified source |
| Recent historical form | Derived from prior matches; window pending P3 |

## 3. Derived state and analytical information

Match state: score, legal balls, wickets, innings, phase (1–6/7–15/16–20 for standard T20), current/required run rate, target remainder, balls/wickets remaining, active batters/bowler, dismissed players, bowling quotas, partnerships and progression. Handle zero denominators and terminal states explicitly.

Player state: batting runs/balls, boundaries, dismissals, entry situation, strike rate; bowling legal balls, credited wickets, runs conceded, economy, dots/boundaries, spell/phase and quota. Cricket-specific denominator and extras definitions pending P3; batting balls faced and bowling legal balls must not be assumed identical. Fielding recorded events only.

Historical aggregates: competition/venue/team/opposition/phase/resource benchmarks; comparable score ranges, chase/defence outcomes; opening-over wicket frequency, bowling phase statistics, batting entry/phase/chase statistics, matchups, current-vs-history and benchmark-relative impact (secondary). Each metric needs a defined unit, denominator, filters, sample size, reference period, evidence IDs and limitations. Comparable outcome frequency is not a calibrated win probability. Avoid multiple snapshots of the same match inflating independent outcome samples; exact sampling/uncertainty rules pending P3.

Event records: stable event ID, match/innings/cursor, event type, involved entities, factual payload, significance, related events, detected context and evidence availability. Derived pressure/progression signals must be explainable; thresholds pending P3.

## 4. Persona and session information

| Field | Purpose |
|---|---|
| Session/persona ID, optional display name | Isolation and evaluator presentation |
| Followed player/team IDs | Direct and indirect relevance |
| Temporary match watchlist | Match-specific relevance and expiry |
| Interest categories | Analytical preference weighting |
| Depth and notification mode/categories | Presentation and interruptions |
| Active match, replay cursor, playback state | Shared demo match context |
| Per-persona per-match last actively viewed/acknowledged cursor | Catch-up interval |
| Notification delivery/dedup history | Avoid duplicate alerts |
| Insight history and validity | Ranking, novelty, refresh and rewind |
| Summary acknowledgement | Avoid repeated catch-up |
| Optional explicit feedback | Secondary session refinement |

No production identity or personal contact details needed. Persona age/occupation are narrative metadata only. Persistence mechanism and replay branch/reset behaviour pending P5.

## 5. Evidence and AI contract requirements

Each candidate insight must carry stable identity, category, subject, match/cursor scope, verified factual inputs, metric definitions, historical filters/sample/unit/source record IDs, uncertainty/limitations, relevance reason and validity. AI inputs contain only eligible facts and relevant preferences; no future events or unrestricted source-of-truth substitution. AI may select among supported candidates and explain them; numerical values remain authoritative from analytics. Output must retain evidence links and limitations, identify cached/generated/fallback status when relevant. Detailed contract and safeguards pending P3/P5.

## 6. Feature coverage matrix

| Module | Primary dependencies | Fallback |
|---|---|---|
| F1 | IDs, roster/participants, replay catalogue, preferences | Neutral experience; disclose unmatched players |
| F2 | Ordered deliveries, event/state transitions, preferences | Fact-only alerts; omit unsupported event types |
| F3 | State, targets, venue/competition and prior innings | Current factual score/resource context; broader benchmarks |
| F4 | Prior player deliveries, matchups, entry/pressure states | Broader player/role/competition scope explicitly labelled; facts only |
| F5 | Candidate evidence, preferences, history, AI | Verified templates/factual feed |
| F6 | Viewed cursor, event sequence, interval state/player data | Structured factual summary |
| Showcase | Real replay catalogue, evidence and independent session state | Curated supported matches; honest unavailable feature labels |

## 7. P2 feasibility checklist (not yet verified)

Investigate historical providers (including Cricsheet as candidate), formats and downloadable samples; check licensing and redistribution/attribution terms; measure season/match/player/venue coverage, fields, identifiers, data quality and historical depth before chosen demo dates. Identify candidate replay matches with contrasting personas, bowling/batting/matchup/pressure moments and sufficient earlier evidence. Verify optional role/style metadata and source rights. Decide whether any live provider adds necessary value (not required for submission). Record missing fields, supported/unsupported feature matrix, fallback and cost/deployment constraints. Do not claim availability until verified. P3 will set statistical definitions and thresholds based on observed distributions rather than invented sample counts.
