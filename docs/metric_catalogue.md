# Metric Catalogue — P3 (I2)

Status: approved design, 3 December 2026 (D-031). The definitions below are the specification for M2. Conventions marked **verify** are checked against the MCC Laws of Cricket and the ICC playing conditions before the final metric code is written. Any change is recorded here.

## General rules

- **Totals are labelled "in available ball-by-ball data".** They are never presented as official career figures (KI-016).
- **Rates are built from summed numerators and denominators.** They are never averages of rates computed separately for each match or competition.
- **A zero denominator gives an undefined value (`null`)**, never 0 or infinity. An undefined value is shown as "—" together with the reason.
- **Super-over deliveries are excluded** from every metric unless a metric explicitly concerns super overs.
- **Each observation unit is aggregated separately:** delivery, over (a recorded over index within an innings), innings (one batting innings of a team or a player), and match (a distinct match ID).
- **Eligible records** are delivery records within the historical cutoff that have the correct format and satisfy the metric's data-quality requirements. See [intelligence_policies.md](intelligence_policies.md).
- **Phases are fixed analytical definitions, not fielding restrictions:**
  - T20: overs 1–6, 7–15 and 16–20.
  - ODI: overs 1–10, 11–40 and 41–50.
  - The over index used internally starts at 0.

## Delivery classification (source: Cricsheet `runs` and `extras`)

| Concept | Definition | Status |
|---|---|---|
| Legal delivery | No `wides` and no `noballs`. Counts toward the over and toward the bowler's legal balls | Agreed |
| Ball faced (batter) | Every delivery except a wide; a no-ball counts as faced | verify |
| Runs off the bat | `runs.batter`, which includes runs scored off a no-ball | Agreed |
| Runs conceded (bowler) | `runs.batter` + `wides` + `noballs` | verify |
| Not charged to the bowler | `byes`, `legbyes` and `penalty` runs, including byes and leg-byes taken off a no-ball | verify |
| Wide runs | The Cricsheet `wides` value holds the whole wide total, including any runs run and wide boundaries | verify |
| Boundary four or six | `runs.batter` ∈ {4, 6} **and** no `runs.non_boundary` flag | Agreed (needs `non_boundary`, which M1 stores) |
| Dot ball (batter) | A ball faced with `runs.batter` = 0 | Agreed |
| Dot ball (bowler) | A legal delivery with `runs.total` = 0 | Agreed (P2 exploratory) |

## Dismissals

| Concept | Definition | Status |
|---|---|---|
| Bowler-credited wicket | bowled, caught, caught and bowled, lbw, stumped, hit wicket | verify |
| Not credited to the bowler | run out, obstructing the field, handled the ball, hit the ball twice, timed out, retired out | verify |
| Batter dismissal (for averages) | Every kind of wicket except `retired hurt` and `retired not out` | verify |
| Fall of wicket (team resources) | The same set as a batter dismissal | Agreed |
| Run-out of the non-striker | Charged to the `player_out`, who may not be the striker | Agreed |

## Batting metrics

| Metric | Numerator | Denominator | Unit | When undefined |
|---|---|---|---|---|
| Runs | Σ runs off the bat | — | delivery | — |
| Balls faced | Σ balls faced | — | delivery | — |
| Strike rate | 100 × runs | balls faced | delivery | balls = 0 |
| Batting average | runs | batter dismissals | innings | dismissals = 0, shown as "not dismissed" |
| Dismissal frequency (balls per dismissal) | balls faced | batter dismissals | delivery | dismissals = 0 |
| Boundary % | boundary 4s and 6s | balls faced | delivery | balls = 0 |
| Dot % | batter dot balls | balls faced | delivery | balls = 0 |
| First-N-ball performance | runs and dismissals within a batter's first N balls faced in an innings | innings that reached the start of the window | innings | no innings |

## Bowling metrics

| Metric | Numerator | Denominator | Unit | When undefined |
|---|---|---|---|---|
| Legal balls | Σ legal deliveries | — | delivery | — |
| Runs conceded | Σ runs conceded | — | delivery | — |
| Economy | 6 × runs conceded | legal balls | delivery | legal balls = 0 |
| Credited wickets | Σ bowler-credited wickets | — | delivery | — |
| Bowling average | runs conceded | credited wickets | delivery | wickets = 0 |
| Bowling strike rate | legal balls | credited wickets | delivery | wickets = 0 |
| Dot % and boundary % | bowler dots, or boundaries conceded | legal balls | delivery | legal balls = 0 |
| Over-level performance | runs conceded and wickets in one recorded over | overs that meet the filter | over | no overs |

An over can contain more or fewer than 6 legal balls when the umpires miscounted it. Over-level metrics therefore use the over as it was **recorded**, and they exclude matches flagged `miscounted_overs` unless a metric explicitly allows them.

## Match and team metrics

| Metric | Definition | Unit |
|---|---|---|
| Checkpoint score | Team runs and wickets after recorded over k of an innings | innings |
| Innings total | Runs at the end of the innings, from completed regulation innings only | innings |
| Chase success frequency | Chases that won ÷ eligible chases with a comparable requirement. A tie counts as neither a success nor a failure; a no-result is excluded | match |
| Defence success frequency | The complement, measured from the defending side | match |
| Remaining runs | Final total − checkpoint score, in eligible first innings | innings |

**Outcome definitions:**
- A **regulation win** is decided in the scheduled innings.
- A **tie** is a tie in regulation play, whether or not a super over followed. A super-over outcome is recorded separately.
- A **no-result** or **abandoned** match is excluded from outcome frequencies.
- A **DLS-decided** match is excluded from standard outcome populations unless the population is about DLS.

## Benchmark-relative contribution

- **Contribution** = the player's observed value − the benchmark value for **equivalent exposure** in comparable circumstances. One example is runs over the balls actually faced, compared against the benchmark strike rate for the same phase, competition and era.
- **Context.** The benchmark population is chosen by I3 and graded by I4, and its scope is disclosed.
- **Limits.** There is no universal impact score, and contributions are never summed across formats.

## Implementation notes

- Each metric is implemented once, as a pure function over eligible observations, with a small targeted test (M2).
- The P2 exploratory definitions in `research/p2/scripts/common.py` match this catalogue except in two places:
  - P2 did not store `non_boundary`.
  - P2 counted `retired out` as a fall of wicket but not as a credited wicket. That treatment is consistent with this catalogue.
