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

### M5 concrete values (provisional, `FEED_POLICY_VERSION` m5.1)

Code: `backend/features/f5_feed/feed.py` (ranking, layout, catch-up) and `backend/features/f2_events/events.py` (events, alerts). All values are uncalibrated engineering defaults.

**Ranking dimensions:**
- **U (user relevance)** = 0.7 × involvement + 0.3 × interest. Involvement: direct 1, indirect 0.5, general 0.2. Interest: 1 if the candidate category matches a selected interest, 0 otherwise, 0.5 when no interests are selected.
- **M (significance)** = the M4 candidate significance level: high 1, medium 0.6, low 0.3.
- **C (freshness)** = 1 / (1 + age / 12), with age in replay positions since the trigger.
- **E (evidence)**: stronger 1, standard 0.8, limited 0.5, factual 0.5, insufficient 0.2.
- **N (novelty)**: 1 if triggered after the persona's last viewed position, otherwise 0.3.

**Levels and layout:** critical = high significance and (direct involvement or a match-level candidate); highly relevant S ≥ 0.6; supporting S ≥ 0.4; otherwise background. Critical items lead, then S. One primary card, up to 3 supporting cards, up to 8 background items. Candidates with insufficient evidence take a prominent slot only when their significance is high. Grouping: one situation group per innings (checkpoint, outlook, phase, resources, chase, final over), one group per player (non-matchup), matchups by lifecycle group.

**Depth:** facts, limitations and evidence references are identical at every depth. Simple shows a one-sentence takeaway; Balanced adds the explanation; Advanced adds values and uncertainty to the evidence references.

**Match significance (F2, same for every persona):** routine, notable, important, critical. Examples: wicket important; batting 50 important, 100/150/200 critical; bowling 3–4 wickets important, 5+ critical; final over and result critical; big over (T20 ≥ 18 runs, ODI ≥ 15) notable, huge over (T20 ≥ 24, ODI ≥ 20) important; approaching milestone within 5 runs.

**User relevance (F1):** direct (tracked player, or followed team for team-level events), indirect (followed team for player-level events, or the team of a tracked player), general (any important or critical event, match start, innings start), low.

**Alert modes:**

| Mode | Notifies |
|---|---|
| Minimal | The result; critical events of indirect or direct relevance; important or critical milestones of tracked subjects |
| Balanced | Minimal, plus every critical event and every direct event except quota completion |
| Detailed | Balanced, plus every indirect or direct event, every important event, and phase changes and situations of general relevance |
| Silent | Nothing; the feed still updates |

An explicit per-event alert overrides the mode, except in Silent.

**Delivery:** notifications cover events revealed in (since, position]. Events at one delivery form one notification. More than 3 notifications in one interval (fast playback, seek forward) become one consolidated notification listing every important or critical item (up to 12) and at most 5 items in total otherwise, with a count of the rest. A first request, or a seek backwards, sends no backlog.

**Catch-up:** offered when at least 24 positions were missed since the last viewed position; lists up to 12 events by innings, score changes, and the interval figures of tracked players next to their totals.

### M6 changes (provisional, `FEED_POLICY_VERSION` m6.1; approved direction D-049)

**Ranking C (contextual applicability).** C = 0.7 × applicability + 0.3 × freshness, where freshness is the M5 value 1 / (1 + age / 12). Applicability: match-level candidates 1 in the current innings, otherwise 0.4; matchups 1 when both players are active now, 0.6 when one is, otherwise 0.3; player candidates 1 when the player is involved now, 0.5 in the same innings, otherwise 0.3. N stays a separate novelty term. The evidence gate (insufficient evidence kept out of prominent slots unless significance is high) still runs before ranking.

**Situations (KI-037).** Detected in the F2 event pass for chase pressure, wicket clusters, rapid scoring, scoring restriction and bowling pressure. Each has a stable id (`situation_id`) and a lifecycle:
- **new:** first time it holds in a reportable form (a chase becomes reportable only once the required rate is demanding: T20 ≥ 9.0, ODI ≥ 7.0 runs per over);
- **changed:** its material band changes (required-rate bands of 2.0 runs per over in T20 and 1.0 in ODI) after a cooldown of 12 legal balls (T20) or 30 (ODI), or at once when its significance escalates (T20 ≥ 12.0, ODI ≥ 8.5 is important);
- **ended:** recorded for catch-up, never notified; bowling pressure pauses between overs and has no end record;
- a situation that ended can start a new episode only after the cooldown.
An unchanged situation produces nothing. Detection is prefix-deterministic, so situations inside a skipped interval are kept and appear in the catch-up.

**Alert modes (M6 rules, replacing the M5 table).** `sig` is significance (routine 0 to critical 3); `rel` is relevance (general 1, indirect 2, direct 3).

| Mode | Notifies |
|---|---|
| Minimal | The result; critical events of indirect or direct relevance; important or critical milestones and wickets of tracked players |
| Balanced | Minimal, plus every critical event, important events of indirect or direct relevance, important situations, and tracked players' events except quota completion and approaching milestones |
| Detailed | Balanced, plus every important event, notable events of indirect or direct relevance, and every tracked player's event |
| Silent | Nothing; the feed still updates |

**Cooldown.** Within one innings, a routine or notable alert that is not about a tracked player is held back when the persona received another routine or notable alert within the cooldown (12 legal balls T20, 30 ODI). Important and critical events are never held back. Held-back events stay in the feed and the catch-up. The decision is computed over the whole revealed event list, so every request gives the same answer.

**Notification wording.** Each event has a short title (at most 70 characters); the full text expands on demand.

**Measured volume (full sequential replay, notifications and items, before then after):**

| Persona | IPL 1473458 | IPL 1473489 | T20I 1512772 | ODI 1466426 |
|---|---|---|---|---|
| Aarav (Detailed) | 81/103 → 45/51 | 73/91 → 35/39 | 73/91 → 40/42 | 49/56 → 31/34 |
| Aarav (Balanced) | 20/23 → 33/35 | 12/13 → 22/23 | 14/18 → 31/32 | 9/9 → 22/23 |
| Aarav (Minimal) | 9/12 → 9/9 | 8/9 → 4/4 | 8/9 → 4/4 | 3/3 → 6/6 |
| Neha | 8/11 → 11/12 | 14/15 → 24/25 | 9/10 → 11/11 | 6/6 → 21/22 |
| Rajesh | 8/11 → 5/5 | 1/1 → 1/1 | 1/1 → 1/1 | 1/1 → 1/1 |
| Neutral | 8/11 → 11/12 | 7/8 → 5/5 | 9/10 → 11/11 | 2/2 → 3/3 |

Detailed fell by about half (approved, D-050). The Balanced rise was refined in M6-V (below).

**Catch-up (F6).** Sizes: `result` (the match completed during the absence), `expanded` (an innings changed), `contextual` (at least 12 legal balls in T20 or 30 in ODI), `short` (fewer balls but a significant event: important or critical, direct relevance, or a tracked player), otherwise no catch-up. Events kept: up to 5, 8, 12 or 12 by size. The first visit after the start gives a match-so-far overview; the post-match report is available only after the completion event. Interval figures are shown separately from match totals, and innings separately.

## Grounded AI (I8)

- **Generation is triggered by a material change:** a wicket, a phase change, the end of an over with a significant state change, the arrival of a new insight in the primary slot, or a catch-up request.
- **Retries:** one bounded retry, then a deterministic factual fallback.
- **Cache identity:** `{dataset_version, metric_version, context_version, cutoff, evidence_hash, preference_version, prompt_version}`.
- **Stale responses are discarded.** A response that comes back after the replay cursor or the persona has changed is thrown away.

### M6 implementation (provisional)

- **Provider:** Gemini `generateContent` with JSON-schema output, default model `gemini-3.5-flash-lite`, temperature 0.3, minimal thinking, 1,024 output tokens, 12 s timeout, 1 retry (maximum 2), 2 concurrent calls, 512 cached outputs. All values come from environment variables (`backend/.env.example`). The key stays on the backend.
- **Triggers:** an explanation is requested only for the cards the persona sees, and is keyed by the card revision (dedupe key), depth and preferences, not by the delivery; it is built from the candidate as at its revision trigger position, so it stays valid for the whole revision. Summaries are requested on return from an absence, on the first visit and after the result.
- **Eligibility:** cards without usable evidence (factual or insufficient) never reach the model.
- **Cache identity (AI cache, separate from analytics):** task, prompt version, provider, model, match, cutoff, dedupe key, policy version, evidence ids, tiers and values, complementary card ids, depth and fan focus.
- **Validation:** schema and lengths, evidence ids, numbers against the package (with rounding and percentage forms), names against all match players, no pitch, weather, prediction, probability or causal claims, no later outcomes before the result, cautious wording for limited evidence. One regeneration with the errors as feedback, then the deterministic fallback.
- **Sources shown:** `ai`, `ai_cached`, `fallback` (with a reason), `mock` and `mock_cached` (tests only, never shown as genuine).

### M6-V changes (provisional, approved direction D-050)

**Balanced alerts (KI-038).** Balanced now notifies: Minimal; every critical event; important events of indirect or direct relevance, except situations and multi-wicket overs, which need direct relevance (a followed team or a tracked player); and tracked players' events except quota completion, approaching milestones and a returning bowler's later spells. Minimal, Detailed and Silent are unchanged. No quotas; every event stays in the event log, feed and catch-up.

| Persona (items, M6 → M6-V) | IPL 1473458 | IPL 1473489 | T20I 1512772 | ODI 1466426 |
|---|---|---|---|---|
| Aarav (Balanced) | 35 → 24 | 23 → 19 | 32 → 23 | 23 → 22 |
| Aarav (Detailed, unchanged) | 51 | 39 | 42 | 34 |
| Neha (Balanced) | 12 → 5 | 25 → 21 | 11 → 4 | 22 → 21 |
| Neutral (Balanced) | 12 → 5 | 5 → 2 | 11 → 4 | 3 → 2 |

Removed from Balanced on IPL 1473458 for Aarav: 7 indirect situations, 2 multi-wicket-over follow-ups (each wicket still notifies), 2 Bumrah spell returns. Kept: 14 wickets, the 50, the partnership, both innings ends, the final overs, the result and the tracked players' arrivals.

**AI generation.** Only the primary card is explained automatically; supporting cards on request. Routine per-over revisions of the chase, checkpoint, first-innings outlook, progression and current-batting cards reuse an explanation anchored at an earlier revision until a wicket, a phase change, an innings change or 12 (T20) / 30 (ODI) legal balls; the text is labelled with the score it explains. Complementary cards come from the same anchor position. Overlong text is cut to whole sentences before validation. F6 narration may cite the supplied event and candidate ids. Prompts f5.explain.2 and f6.summary.4.

## M3 implementation (concrete, provisional)

The values below are implemented in `backend/shared/history/policy.py` (`POLICY_VERSION = "m3.1"`). They are engineering defaults, not validated statistical guarantees. The policy version is part of every evidence id and cache key.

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

## M4 implementation (concrete, provisional)

Values live in `backend/shared/history/policy.py` (POLICY_VERSION `m4.1`) and `backend/features/policy.py` (INTEL_POLICY_VERSION `m4.1`). None is statistically calibrated (D-046, KI-031).

### Chase matching (replaces the M3 chase ladder)

| Order | Candidate | T20 | ODI |
|---|---|---|---|
| 1–2 | Exact balls remaining; era or opposition class, then whole competition | runs ±3, wickets ±1 | runs ±6, wickets ±1 |
| 3–4 | Broadened band; same scopes | runs ±5, balls ±6, required rate within ±15%, same phase | runs ±10, balls ±12, required rate within ±15%, same phase |

There is no venue level for chases. The rate band means that 40 from 24 balls is not matched with 50 from 12. The selected evidence discloses its matched ranges.

### Triggers and lifecycle

- Groups (one per stable identity, for example `inn2:matchup:<batter>:<bowler>` or `inn1:checkpoint`) are detected from the revealed state after every event. A historical comparison is computed only when a group appears or its context key changes; routine deliveries update live facts only.
- Context keys: checkpoint and outlook — last completed over; chase — (completed over, wickets); final over — legal balls; matchup and phase candidates — phase; resources — (wickets, bowlers at quota); batter current performance — balls-faced step and 50 / 100 milestones.
- Status: **active** (first revision), **updated** (later revision), **superseded** (earlier revisions), **historical** (condition ended), **completed** (its innings or the match closed).
- Matchups need a confirmed staged encounter in the innings, and stay active while the batter is at the crease and the bowler is bowling.

### Windows and thresholds (per format)

| Setting | T20 | ODI |
|---|---|---|
| Progression window | 3 overs | 5 overs |
| Rapid scoring / restriction | window rate ±3.0 per over vs the preceding overs | ±2.0 |
| Wicket cluster | 3 wickets in the window | 3 |
| Partnership milestones | 50, then every 25 | 50, then every 50 |
| Required-rate change | ±1.5 per over across the window | ±1.0 |
| Entry intelligence active | until 6 balls faced | until 10 |
| Current-performance comparison | from 10 balls faced, refreshed every 10 | from 20, every 20 |
| First-N-ball windows | 10, 20 | 20, 40 |
| Chase pressure (bowler) | ≤24 balls left or required rate ≥10 | ≤60 balls or ≥7.5 |

### Chase classification

Shown only when the selected comparable-chase evidence is Standard or Stronger and its Wilson interval is at most 30 points wide; otherwise "uncertain". Bands on the share of decisive results: ≥75% relatively comfortable, ≥50% competitive, ≥25% demanding, below that extremely demanding. These describe past frequencies and are not win probabilities.

### Roles

Derived from `player.batting_usage` / `player.bowling_usage` (ladder: era or opposition class → competition → IPL+T20I for T20), requiring at least Limited evidence. Several roles may apply; none is forced.

| Role | Rule |
|---|---|
| Opener / top order / middle order / lower order | ≥50% of innings at positions 1–2 / 1–3 / 4–6 / 7–11 |
| Frequent death-overs entry | ≥30% of innings entered in the death phase |
| New-ball | bowled in over 1 in ≥30% of bowling innings |
| Early / middle / death bowler | bowled in that phase in ≥50% of bowling innings |
| Multi-phase | bowled in two or more phases in ≥50% of bowling innings |

### Other definitions

- **Spell:** consecutive overs by one bowler with one over between them (o, o+2, …); any longer gap starts a new spell. Derived from recorded overs; it says nothing about the captain's intentions.
- **Pressure bowling:** a bowler's own evidence (over-level in this phase in second innings, then all-innings phase record) is kept separate from the team outcome for comparable final overs, which is labelled as a team result.
- **Reliability gates:** Stronger and Standard support ordinary comparisons; Limited text carries "Limited sample: descriptive only"; Insufficient evidence contributes counts only; Invalid evidence is never selected.
