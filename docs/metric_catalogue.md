# Metric Catalogue — P3 (I2)

Status: approved design, 3 December 2026 (D-031). Conventions verified in M2.1 (D-042) against the MCC Laws and the ICC playing conditions; see [Verified conventions and sources](#verified-conventions-and-sources-m21). Each status says whether a rule is a **Law**, a **playing condition**, a **statistical convention** (not stated by the Laws) or a **source-data** fact.

Implementation: `backend/shared/cricket/conventions.py` (replay engine) and `backend/f0_data/derive.sql` (bulk derived tables). `python -m shared.cricket.consistency` checks that both agree on every match.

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

| Concept | Definition | Status and source |
|---|---|---|
| Legal delivery | No `wides` and no `noballs`. Counts toward the over, the innings ball count and the bowler's legal balls | Law 17.3.2, 21.16, 22.8 |
| Ball faced (batter) | Every delivery except a wide; a no-ball counts as faced | Statistical convention. The Laws do not define "balls faced". Basis: off a no-ball the striker can score runs credited to them (Law 21.15); all runs from a wide are wides (Law 22.7) |
| Runs off the bat | `runs.batter`, including runs off a no-ball struck by the bat | Law 18.10.1, 21.15 |
| Runs conceded (bowler) | `runs.batter` + `wides` + `noballs` | Law 18.10.3 ("all runs scored by the striker / as No ball extras / as Wides"); Law 22.7 |
| Not charged to the bowler | `byes`, `legbyes` and `penalty`, including byes and leg byes taken off a no-ball | Law 18.10.2, 23.1, 23.2.3 (only the one-run no-ball penalty is a no-ball extra) |
| Wide runs | The Cricsheet `wides` value holds the whole wide total, including runs run and boundary allowances | Law 22.7; source data |
| Historical no-ball totals | Some older matches record `noballs` > 1 (e.g. 5). The source classification is followed: all `noballs` runs are debited to the bowler | Source data (80+8+1+42 deliveries); not re-classified |
| Boundary four or six | `runs.batter` ∈ {4, 6} **and** no `runs.non_boundary` flag | Law 19.7; Cricsheet `non_boundary` marks all-run and overthrow 4s/6s |
| Boundary conceded (bowler) | A boundary four or six off the bat. Wide and bye boundaries are not counted | Statistical convention |
| Dot ball (batter) | A ball faced with `runs.batter` = 0 | Statistical convention |
| Dot ball (bowler) | A legal delivery with **no runs debited to the bowler** (byes and leg byes do not spoil it) | Statistical convention derived from Law 18.10.3. **Changed from P2**, which used `runs.total` = 0 |
| Dot ball (team) | A legal delivery from which the batting side scored **no runs of any kind** (`runs.total` = 0) | Statistical convention (M3). Distinct from the batter and bowler dots: a leg bye is a bowler dot but not a team dot; a no-ball is never a team or bowler dot. Column `delivery_context.team_dot` |
| Penalty runs on a delivery | Counted in the team total as penalty extras; never charged to the bowler or batter | Law 41.17.3; Cricsheet `extras.penalty` |
| Penalty runs before/after an innings | Cricsheet `penalty_runs.pre` is added at the innings start, `post` at the innings end | Law 41.17.4; Cricsheet `penalty_runs` |

## Dismissals

| Concept | Definition | Status and source |
|---|---|---|
| Bowler-credited wicket | bowled, caught, caught and bowled, lbw, stumped, hit wicket | Laws 32, 33, 35, 36, 39 (statistical crediting convention; the Laws state only the exclusions) |
| Not credited to the bowler | run out, obstructing the field (includes the former "handled the ball"), hit the ball twice, timed out, retired out | Laws 34, 37, 38, 40: "The bowler does not get credit for the wicket." Retired out: Law 25.4.3 |
| Batter dismissal (averages, falls of wicket) | Every kind except `retired hurt` and `retired not out` | Law 25.4.2 (retired for illness, injury or other unavoidable cause = "Retired – not out"); Law 25.4.3 ("Retired – out") |
| Retired hurt | Batter leaves the crease, is not out, and may resume later (state `retired_not_out`; resumes at a later recorded delivery) | Law 25.4.2, 25.4.4 |
| Run-out of the non-striker | Charged to `player_out`, who may be the non-striker | Source data |
| Timed out | Batter dismissed without appearing on a delivery; added to the card at that delivery | Law 40; 1 case in the data |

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

## Match-state conventions (I1)

| Concept | Rule | Source |
|---|---|---|
| Over boundary | The recorded over (`over_index`) is authoritative. An over can contain more or fewer than 6 legal balls when the umpire miscounted it ("the over as counted by the umpire shall stand") | Law 17.5.1; Cricsheet `miscounted_overs` |
| Ball counters | Over index, recorded delivery sequence and cumulative legal balls are kept separately. Decimal overs (e.g. 35.1) are converted to balls with integer arithmetic and used only for display otherwise | Design D-031 |
| Partial overs and innings termination | An innings ends at its last recorded delivery. The reason is derived: target reached, all out (10 batter dismissals, or fewer when absent-hurt or unresumed retired batters leave no partner), overs complete (legal balls = allotted balls), otherwise "closed, reason not recorded" | Law 16.6; source data |
| Remaining deliveries | Allotted legal balls − legal balls bowled. Allotted = scheduled overs × balls per over; for the chase, the recorded target overs when present | Cricsheet `target.overs` |
| Wickets in hand | 10 − batter dismissals | Statistical convention |
| Target | The recorded target when present (it carries any recorded revision), otherwise first-innings total + 1. Revealed only at the start of the chase | Law 16.2; Cricsheet `target` |
| Required run rate | 6 × runs required ÷ balls remaining; undefined when no balls remain | Statistical convention |
| Bowler quota | T20: 4 overs (24 legal balls); ODI: 10 overs (60). Reduced matches use one-fifth of the overs, rounded up; only standard matches are replayed, so the standard quota applies | ICC Men's T20I playing conditions 13.9.1–13.9.3; ICC Men's ODI playing conditions 13.9.1 |
| Quota usage | Reported as legal balls bowled and remaining against the standard quota, plus the number of recorded overs the bowler was involved in. In miscounted-over matches legal balls and overs can disagree; the engine flags the match | Law 17.5 |
| Strike transition | Never inferred from runs or over ends. The next delivery's recorded `batter` and `non_striker` confirm the striker at the stage event; between deliveries only "at the crease" is known | Design (no inference from later deliveries) |
| Spell start | A bowler's over that does not follow their own over two overs earlier. Mid-over bowler changes are reported separately | Derived convention |
| Partnership | Team runs (including extras) and legal balls while the same pair is at the crease. Each batter's contribution counts only runs off the bat | Statistical convention |
| Phase | T20 overs 1–6, 7–15, 16–20; ODI 1–10, 11–40, 41–50 (analytical, not fielding restrictions) | D-015, D-031 |
| Recorded replacements | Applied at the delivery where Cricsheet records them (IPL Impact Player `impact_player`, `concussion_substitute`, ODI/T20I `supersub`; role replacements for injured or suspended bowlers) | Cricsheet `replacements`; ICC playing conditions 1.2.7 (concussion replacements) |

## Restricted or ambiguous cases

- **Source inconsistencies.** Three T20Is (1457218, 1491604, 1495657) have a recorded target or margin that disagrees with their own deliveries. They are excluded from replay (`source_inconsistency`). Their delivery-level facts remain usable for historical metrics.
- **IPL playing conditions.** The official IPL playing-condition documents were not retrievable as text in M2 (only a web page link was found). The Impact Player rule is modelled only through the recorded replacements, never through announced substitute lists, which Cricsheet does not hold (KI-013).
- **Wide with runs off the bat.** One delivery records `runs.batter` > 0 on a wide. The source is followed (runs credited to the batter; not a ball faced).
- **Super overs** are excluded from all regulation metrics and from replay.

## Verified conventions and sources (M2.1)

- MCC, *The Laws of Cricket*, 2017 Code 4th edition (2026), PDF from https://www.lords.org/mcc/the-laws-of-cricket. Laws used: 16.6, 17.3, 17.5, 18.10, 19.7, 21.14–21.16, 22.6–22.8, 23.1–23.2, 25.4, 34, 37, 38, 40, 41.17.
- ICC Men's T20I Playing Conditions and ICC Men's ODI Playing Conditions, October 2026, from https://www.icc-cricket.com/about/cricket/rules-and-regulations/playing-conditions. Clauses used: 1.2.7 (concussion replacement), 13.9 (overs per bowler), 17.5 (miscounting), 21.18 (free hit; no effect on scoring).
- Cricsheet JSON format, https://cricsheet.org/format/json/: `runs.non_boundary`, `extras`, `penalty_runs.pre/post`, `miscounted_overs`, `target`, `replacements` (match and role reasons), wicket kinds.
- Historical rule changes that matter here: byes off a no-ball were once scored as no-balls in some records (handled by following the source classification); the IPL Impact Player rule from 2023 (handled through recorded replacements). No other historical rule change alters these calculations.

## Dismissal allowlists (M3)

The classification is an explicit allowlist in `shared/cricket/conventions.py` (`classify_dismissal`), used by the build (`f0_data/normalise.py`) and the engine. A dismissal kind outside both lists fails the build instead of being guessed. Kinds present in the pinned snapshot: bowled, caught, caught and bowled, lbw, stumped, hit wicket, run out, obstructing the field, hit the ball twice, timed out, retired out, retired hurt, retired not out. `handled the ball` (pre-2017) is listed for older data.

| Kind | Batting dismissal | Bowler-credited wicket |
|---|---|---|
| bowled, caught, caught and bowled, lbw, stumped, hit wicket | yes | yes |
| run out, obstructing the field, handled the ball, hit the ball twice, timed out | yes | no |
| retired out | yes | no |
| retired hurt, retired not out | no | no |

Matchup dismissals count only bowler-credited dismissals on the deliveries of that batter facing that bowler. Every bowler-credited dismissal in the archive dismisses the striker, so it is attributed to the right batter. A run-out is never a matchup dismissal. Phase batting dismissals include run-outs suffered as the non-striker, attributed to the phase of that delivery.

## Historical metric registry (M3)

Implemented in `backend/shared/history/metrics.py`. Each metric is one observation query over the eligible historical matches, plus summed fields. Rates are always computed from summed numerators and denominators, never by averaging per-match rates. Undefined values (zero denominator) are returned as null.

| Metric id | Unit (reliability count) | Key values | Pooling |
|---|---|---|---|
| `matchup` | delivery (balls faced) | runs, balls, credited dismissals, SR, average, balls per dismissal, boundary %, dot % | IPL+T20I allowed |
| `batting.phase` | delivery (balls faced) | as above, for one batter in one phase or all phases | IPL+T20I allowed |
| `bowling.phase` | delivery (legal balls) | runs conceded, credited wickets, economy, average, SR, dot %, boundary % | IPL+T20I allowed |
| `bowling.over` | over (overs) | runs per over, share of overs with a credited wicket, economy; optional bowler, over number, phase, innings. Overs shared by two bowlers are excluded | IPL+T20I allowed |
| `final_over.defence` | match (matches) | defending side won / tied / lost from the first delivery of the final over with exactly N balls left and R±band required; optional bowler | never pooled |
| `chase.state` | match (matches) | chasing side won / tied / lost from the first delivery in the runs, balls and wickets bands | never pooled |
| `team.checkpoint` | innings | distribution of team score at the end of over k; share of innings at or below the current score | never pooled |
| `team.remaining_runs` | innings | distribution of first-innings runs added after over k, wickets ±band | never pooled |
| `team.innings_total` | innings | distribution of innings totals | never pooled |
| `batting.entry` | innings | runs, balls, dismissals, average, SR and run distribution by batting position (±band) or entry phase | IPL+T20I allowed |
| `player.batting_positions` | innings | batting-position histogram | IPL+T20I allowed |
| `player.bowling_phases` | delivery (legal balls) | share of legal balls by phase | IPL+T20I allowed |

Outcome metrics keep one observation per match: the earliest delivery (by delivery sequence) whose state is in the band. Ties are reported and excluded from the Wilson denominator. Distributions report percentiles p10, p25, p50, p75 and p90 (`quantile_disc`), which describe spread and are not confidence intervals.

## M4 metric changes (D-045, D-046)

Corrections to the M3 registry (the policy version is now `m4.1`, so every evidence id changed):

- **Distinct matches** for metrics counted in balls (or another counted field) include only matches with at least one counted observation. For `batting.phase`, a match where the player was only the non-striker in that phase no longer adds to the distinct-match count or the tier. Source-match pages follow the same rule.
- **`chase.state` v2:** optional `rate_band_pct` (historical required rate within ±X% of the current one) and `phase`. Outcome values: `successes`, `ties`, `failures`, `decisive_results`, `success_pct` (successes ÷ decisive results, the Wilson denominator) and `success_pct_of_all` (successes ÷ all eligible completed matches, ties included). No-result and DLS matches are excluded and counted per reason in `exclusions.excluded_by_reason`. The matched minimum and maximum of runs required, balls remaining and wickets in hand are returned as `matched_ranges`.
- **`final_over.defence` v2:** optional `bowler_role` with a player: `first_qualifying` (bowled the first delivery of the final over with this requirement), `started` (bowled the first recorded delivery of the over), `completed` (bowled the last recorded delivery; the over may end early when the target is reached) or `entire` (bowled every delivery). The value is always the defending team's outcome, never the bowler's personal success rate.
- **Wilson intervals** state `outcome` (for example "defending side won") and `denominator` (decisive results with counts; ties excluded).
- **`team.checkpoint` v2:** reports `innings_in_scope`, `reached_checkpoint`, `ended_before_checkpoint` and, with optional `wickets` ± `wickets_band`, `comparable_innings`. The distribution covers only innings that reached the over (survivorship disclosed).
- **`team.remaining_runs` v2** adds `all_out` (innings later bowled out, included). **`team.innings_total` v2** adds optional `score` and the share at or below it.
- **`batting.phase`** adds optional `innings` (2 = chasing). **`bowling.over`** adds bowler dot-ball % and boundaries per over.

New metrics:

| Metric id | Unit (reliability count) | Values | Pooling |
|---|---|---|---|
| `player.batting_usage` | innings (role_usage: 5 / 20 / 50) | share of innings opening (positions 1–2), top 3, 4–6, 7–11; entry phase shares | IPL+T20I allowed |
| `player.bowling_usage` | bowling innings (role_usage) | share bowling over 1; share using each phase; multi-phase share; overs per innings | IPL+T20I allowed |
| `batting.first_balls` | delivery (balls faced) | batting values over the first N balls faced of each innings; share of innings dismissed within them (dismissals on faced balls only) | IPL+T20I allowed |
| `phase.benchmark` | delivery (legal balls) | all batters' strike rate, all bowlers' economy and team run rate in a phase (optionally one innings) | never pooled |

**Benchmark-relative contribution (secondary, M4):** batting = runs − Σ(balls faced in phase × benchmark strike rate ÷ 100); bowling = Σ(legal balls in phase × benchmark economy ÷ 6) − runs conceded. The benchmark is `phase.benchmark` for the same competition, era or opposition class and innings; it is not an impact score and is never summed across formats.

## Implementation notes

- Each metric is implemented as a pure function (`shared/cricket/conventions.py`) with targeted tests (`tests/test_engine.py`), and in bulk SQL (`f0_data/derive.sql`). The consistency check found no disagreement across all 7,530 matches.
- The P2 exploratory definitions in `research/p2/scripts/common.py` match this catalogue except in two places:
  - P2 did not store `non_boundary`.
  - P2 counted `retired out` as a fall of wicket but not as a credited wicket. That treatment is consistent with this catalogue.
- M3 re-ran the dataset-wide consistency check after adding `team_dot` and the dismissal allowlists: 0 discrepancies among replay-eligible matches (schema version 3).
