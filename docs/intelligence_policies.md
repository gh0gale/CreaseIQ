# Intelligence Policies and Provisional Configuration — P3

Status: approved, 3 December 2026 (D-032 to D-037). Every numeric value in this document is a **provisional, configurable engineering default**. None has been validated empirically. In code, these values belong in a single versioned configuration module (M3–M5), and the configuration version is part of each cache identity (I8).

## Leakage and eligibility

| Boundary | Rule |
|---|---|
| Historical cutoff | A reference match qualifies only if it was played on a date strictly before the replay match's start date. The replay match itself is always excluded. |
| Replay cursor | Current-match facts are limited to deliveries up to and including the cursor. Before-event state is used for pre-delivery analysis. |
| Replacements | A replacement becomes visible only at the delivery where it is recorded. |
| Match outcome | Never exposed before the cursor reaches the end of the match. Hidden from the public catalogue (M1). |
| Replay eligibility | Decided per match, using the standard filter in feasibility report §3.3. It is stored separately from historical metric eligibility. |
| Historical eligibility | Decided per metric. For example, over-level metrics exclude miscounted-over matches, and outcome metrics exclude DLS and no-result matches. |

## Matching (I3)

**Hard constraints:** cutoff, format, identity (both identities for a matchup), metric validity, and data quality.

**Flexible dimensions, broadened in roughly this order:** venue, then opposition, then exact situation band, then competition (IPL + T20I only, for individual and matchup metrics), then era and period.

**Initial matching bands:**

| Situation | Band |
|---|---|
| Final-over runs required | ±3 runs |
| Final-over balls remaining | Exact |
| Wickets remaining | ±1 |
| Checkpoint comparisons | Same recorded over index; competition and era specific |

**Eras and pooling:**
- **IPL** is split into pre-2023 and 2023+ (D-027). The scoring difference is not attributed solely to the Impact Player rule.
- **T20I opposition context:** the initial proxy is Full Member versus Full Member, against all others.
- **Pooled scopes** are disclosed together with the contribution from each competition.

## Reliability thresholds (I4)

| Evidence type | Descriptive | Standard | Stronger | Unit |
|---|---:|---:|---:|---|
| Matchups | 12 | 48 | 120 | balls |
| Phase batting | 30 | 120 | 300 | balls faced |
| Phase bowling | 36 | 120 | 300 | legal balls |
| Over-level observations | 5 | 20 | 40 | overs |
| Batting-entry observations | 5 | 20 | 50 | innings |
| Match outcome observations | 10 | 30 | 100 | matches |
| General scoring benchmarks | 10 | 30 | 100 | innings |

- **Below the descriptive tier, the insight is suppressed.** The system broadens the comparison (I3) or shows nothing.
- **A descriptive-tier insight is worded as descriptive only.** It states the sample and makes no comparative claim.
- **Further checks:**
  - distinct matches (delivery samples concentrated in very few matches are downgraded);
  - context similarity;
  - recency;
  - data completeness;
  - whether the competitions are compatible.
- **Intervals:** Wilson 95% intervals for binary outcomes observed at match or innings level. Delivery-level rates are never treated as independent Bernoulli trials across matches.

## Ranking (I7)

`S = 0.35U + 0.25M + 0.20C + 0.15E + 0.05N`, where every dimension is normalised to the range 0–1. The weights are configurable.

**Feed layout:**
- a current match overview;
- one primary insight;
- up to three supporting insights;
- a catch-up when relevant.

**Notification modes:**

| Mode | Intent |
|---|---|
| Minimal | Critical events about followed subjects only |
| Balanced | Critical events plus high-relevance insights |
| Detailed | All eligible relevant insights, subject to deduplication |
| Silent | No notifications; the feed still updates |

The exact thresholds for each mode are set in M5.

## Grounded AI (I8)

- **Generation is triggered by a material change:** a wicket, a phase change, the end of an over with a significant state change, the arrival of a new insight in the primary slot, or a catch-up request.
- **Retries:** one bounded retry, then a deterministic factual fallback.
- **Cache identity:** `{dataset_version, metric_version, context_version, cutoff, evidence_hash, preference_version, prompt_version}`.
- **Stale responses are discarded.** A response that comes back after the replay cursor or the persona has changed is thrown away.

## M3 implementation (concrete, provisional)

The values below are implemented in `backend/history/policy.py` (`POLICY_VERSION = "m3.1"`). They are engineering defaults, not validated statistical guarantees. The policy version is part of every evidence id and cache key.

### Historical cutoff and eligibility

- A historical match qualifies only if its **end date is strictly before the replay match's start date**. Matches on the same day are excluded, whatever their order. Match ids are never used for ordering. The replay match is always excluded. The cutoff is taken from the backend replay match and cannot be supplied by the browser.
- Data-quality restrictions are set per metric family, using the stored replay-ineligibility reasons:

| Family | Excluded matches |
|---|---|
| Player delivery metrics (matchup, phase batting and bowling, entry, participation) | none: player deliveries stay valid in shortened, DLS and no-result matches |
| Over-level metrics | miscounted-over matches |
| Scoring benchmarks (checkpoints, totals, remaining runs) | scheduled-overs, innings-count, DLS / method, no-result, multi-day, revised-target, first-innings-short and miscounted-over matches |
| Match outcomes | all of the above plus `source_inconsistency` |

### Reliability

- Tier names: **Stronger**, **Standard**, **Limited** (the "descriptive" tier), **Insufficient**, and **Invalid**. Invalid is assigned only for a forbidden scope, such as pooling a team or outcome metric across competitions. Invalid can never become eligible.
- Additional default: delivery- and over-level samples are capped by distinct matches: Limited needs at least 2 matches, Standard 5, and Stronger 10.
- When a sample is Insufficient, its values are withheld. Counts, scope and limitations are still returned.
- **Uncertainty:**
  - Binary match outcomes get a Wilson 95% interval, with ties excluded from the denominator and reported separately.
  - Distributions get percentiles, which are not intervals.
  - Delivery rates get no interval, because the observations are clustered within matches.

### Matching bands

| Situation | T20 | ODI |
|---|---|---|
| Final over: runs required | ±3 | ±3 |
| Final over: balls remaining | exact | exact |
| Chase: runs required | ±5 | ±10 |
| Chase: balls remaining | ±6 | ±12 |
| Wickets in hand | ±1 | ±1 |
| Checkpoint wickets (remaining runs) | ±1 | ±1 |
| Batting position (entry) | exact, then ±1 | exact, then ±1 |

### Candidate hierarchies (most specific first)

Each analysis has its own ordered list. There is no universal fallback.

| Analysis | Metric | Candidates |
|---|---|---|
| Striker v current bowler | `matchup` | era (IPL) or opposition class (T20I) → competition → IPL + T20I combined (ODI: era/opposition not applicable → ODI only) |
| Striker in this phase | `batting.phase` | competition at this venue → era / opposition class → competition → IPL + T20I combined |
| Striker at this batting position | `batting.entry` | for each scope (era / opposition class → competition → combined): exact position, then ±1 |
| Bowler in this phase | `bowling.phase` | venue → era / opposition class → competition → combined |
| Bowler in this over number | `bowling.over` | era / opposition class → competition → combined |
| All bowlers in this over number (benchmark) | `bowling.over` | venue → era / opposition class → competition → combined |
| Team score at the last completed over | `team.checkpoint` | venue → era / opposition class → competition |
| Runs added after the last completed over | `team.remaining_runs` | venue → era / opposition class → competition |
| Comparable chase states | `chase.state` | venue → era / opposition class → competition |
| Final over: defending side | `final_over.defence` | venue → era / opposition class → competition |
| Final over: this bowler defending | `final_over.defence` (bowler) | era / opposition class → competition |

- Changes in meaning are separate analyses, never fallbacks. Examples:
  - "this bowler" versus "all bowlers";
  - "this over number" versus "this phase".
- Hard constraints are never relaxed:
  - the cutoff;
  - the format;
  - metric eligibility;
  - player identity, including both players in a matchup;
  - data validity.
- Team, venue, outcome and scoring metrics are never pooled across competitions.
- **Selection:** take the first candidate at Standard or Stronger. Failing that, take the first Limited candidate. Failing that, select nothing, and the analysis is reported as insufficient. Selection uses tiers only, never values. Every candidate is returned for inspection.

### T20I opposition strength

The proxy is two Full Members versus all other matches. Membership is taken **at the match date**:

| Members | Full Member status from |
|---|---|
| Australia, England, India, New Zealand, Pakistan, South Africa, Sri Lanka, West Indies | before the archive begins |
| Zimbabwe | 6 July 1992 |
| Bangladesh | 26 June 2000 |
| Ireland, Afghanistan | 22 June 2017 |

**Limitations:**
- The source is secondary: the Wikipedia list of ICC members.
- Suspensions are not treated as a loss of status.
- Afghanistan has no team of that name in this snapshot.

The era filter applies only to IPL rows, and the opposition class only to T20I rows.
