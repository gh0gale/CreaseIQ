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
