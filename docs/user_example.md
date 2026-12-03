# User Examples and Experience

## 1. Purpose

This document illustrates how the Personalised AI Cricket Companion serves two fans with different interests, attention levels and preferred information depth. Both follow the same cricket match, but the platform selects and presents information differently for each.

The personas, match scenario and numerical statistics are fictional examples for product design. They are not verified player records or findings from user interviews. Age is illustrative; the experience is determined by preferences and behaviour, not age.

## 2. Persona A — Aarav, 22

**Profile:** College student, analytical IPL fan and fantasy cricket enthusiast.

**Interests:** Jasprit Bumrah, Virat Kohli, Hardik Pandya, player matchups, pressure situations and historical performance.

**Current behaviour:** Watches matches when possible, checks live scores between commitments, monitors selected fantasy players and manually searches for relevant historical statistics.

**Pain points:** Misses player involvement during lectures or assignments; switches between applications; spends time researching statistics; wants more detail than generic commentary offers.

**Preferred experience:** Advanced insights, relevant player notifications and detailed historical evidence on demand.

## 3. Persona B — Rajesh, 56

**Profile:** Working professional and long-time Mumbai Indians and India supporter.

**Interests:** Team performance, major wickets, decisive moments and match results.

**Current behaviour:** Watches cricket when free, occasionally checks scores at work and prefers concise explanations over detailed statistical dashboards. Does not use fantasy cricket.

**Pain points:** Cannot watch every match, misses important developments, sometimes finds it difficult to judge whether a score is competitive, and dislikes frequent notifications.

**Preferred experience:** Simple explanations and critical-moment notifications only.

## 4. Shared Match Scenario

A hypothetical T20 match between Mumbai Indians (MI) and Chennai Super Kings (CSK).

- MI finishes its innings at 185/6.
- CSK reaches 171/5 after 19 overs.
- CSK needs 15 runs from six balls to win.
- Jasprit Bumrah is confirmed as the final-over bowler.
- Ravindra Jadeja is the current batter.

All historical values used below are illustrative. In the actual product, they would be calculated from verified historical data with appropriate filters and sample sizes.

## 5. End-to-End User Journeys

| Match stage | Aarav — analytical/player-focused | Rajesh — simple/team-focused |
|---|---|---|
| Onboarding | Follows Bumrah, Kohli and Hardik; selects bowling, matchups and pressure situations; chooses advanced detail. | Follows MI; chooses simple explanations and critical-only alerts. |
| Before match | Checks confirmed playing XI and temporarily adds fantasy-selected players. | Sees the upcoming MI match; no unnecessary lineup alert unless enabled. |
| First innings | Receives relevant tracked-player batting updates and contextual batting insights. | Checks the score occasionally and sees a brief explanation of MI's position. |
| Innings break | Reviews whether 185/6 is competitive, with historical venue benchmarks. | Sees a short explanation of how competitive MI's total appears. |
| Early chase | Receives a notification when Bumrah starts bowling and sees opening-over historical insights. | Continues working; receives no routine bowling alert under critical-only settings. |
| Away from match | Returns after an assignment and sees missed moments involving his tracked players. | Returns after work and sees the important team-level developments and current chase requirement. |
| Final over | Receives detailed Bumrah statistics, comparable defence outcomes and relevant matchup information. | Receives a concise critical-moment alert explaining what MI needs to defend. |
| After match | Explores followed-player performances and context-adjusted benchmarks. | Reads the result and a brief summary of the key moments. |

## 6. Same Moment, Different Experiences

### Aarav's personalised feed — Advanced

**LIVE — MI vs CSK | 20th over**

CSK needs **15 runs from six balls** with five wickets remaining.

**Tracked player: Jasprit Bumrah — currently bowling**

| Historical insight | Illustrative value |
|---|---:|
| Successful defences of comparable final-over targets | 8 of 10 (80%) |
| Average runs conceded in those comparable overs | 8.4 |
| General death-over economy | 7.80 |
| General death-over dot-ball rate | 36% |
| General death-over boundary rate | 14% |

**Contextual explanation:** Bumrah has successfully defended comparable final-over targets in eight of ten historical instances. Boundary prevention is particularly relevant in this situation. The comparable sample is small and the historical rate is not a prediction of today's result.

**Additional information available on demand:** Current batter-bowler matchup, historical comparison filters, time period, underlying matches, and competition-level benchmark.

**Why this appears:** Aarav follows Bumrah and has selected advanced bowling and pressure-situation insights.

### Rajesh's personalised feed — Simple

**LIVE — MI vs CSK | Final over**

**Mumbai needs to defend 15 runs.**

Bumrah is bowling the final over. He has successfully defended similar targets in eight of ten comparable historical instances, although that is a small sample. Mumbai will need to restrict boundaries to protect its lead.

Rajesh can expand the insight for more detail but does not need to interpret multiple statistics to understand the situation.

**Why this appears:** Rajesh follows Mumbai Indians and prefers simple explanations about decisive match moments.

## 7. Situational Intelligence Across a Match

The platform changes its insights automatically as a tracked player's circumstances change.

| Player situation | Relevant insight type | Fan benefit |
|---|---|---|
| Bumrah opens the bowling | Opening-over wicket frequency, runs conceded, dot-ball rate | Understand his opening-spell strengths |
| Bumrah bowls in the middle overs | Phase economy and current batter matchup | Understand his role in restricting scoring or taking wickets |
| Bumrah bowls at the death | Boundary prevention and death-over performance | Understand his performance under late-innings pressure |
| Bumrah defends 15 in the final over | Record in comparable final-over targets | Put the decisive moment in historical context |
| Kohli enters a difficult chase in another match | Performance in similar chase and entry situations | Understand his historical chasing performance |
| Pollard enters around the 13th over in a historical IPL replay | Acceleration, scoring rate and comparable entry context | Understand how his finishing role historically affected innings progression |

Exact venue, opponent and matchup filters are used only when sufficiently supported by historical evidence. Otherwise the comparison is broadened and its scope disclosed.

## 8. Personalised Catch-Up Example

Assume Aarav and Rajesh both return after missing several overs of the chase.

### Aarav receives a player-focused summary

> During your absence, Bumrah completed another over, Hardik contributed to the bowling effort, and the opposition accelerated. Open your watchlist to see the tracked players' contributions and how their performances compare with relevant historical benchmarks.

### Rajesh receives a team-focused summary

> Chennai accelerated during the last few overs, bringing the chase within reach. Mumbai now needs to defend 15 runs in the final over, with Bumrah bowling.

The catch-up covers the same missed period but prioritises different information. A real summary would use the exact events and state changes from that period.

## 9. Feature Usage Comparison

| Feature | Aarav | Rajesh |
|---|---|---|
| Player and team watchlist | Multiple players | Primarily favourite team |
| Temporary fantasy tracking | Frequently before matches | Not used |
| Smart notifications | Player involvement and important events | Critical moments only |
| Live match score | Frequent checks | Occasional checks |
| Contextual match intelligence | Detailed benchmarks | Simple interpretation |
| Situational batting/bowling intelligence | High interest | Brief takeaways when relevant |
| Player matchups | High interest | Occasional interest |
| AI insight feed | Detailed, player-focused | Concise, team-focused |
| Interests and insight depth | Advanced configuration | Simple defaults |
| Catch-up | Player-focused | Team-focused |
| Historical evidence | Frequently expands details | Available when desired |
| Context-adjusted impact | Detailed performance comparisons | Key contributions |
| Post-match report | Player-wise analysis | Short result summary |
| Natural language preferences | Useful for specifying analytical interests | Useful for simple setup |

## 10. How the Product Makes Following Cricket Easier

| Existing friction | Improved experience |
|---|---|
| Watching an entire match to follow one player | Targeted player-involvement notifications |
| Constantly checking multiple scores | Personalised watchlist and event feed |
| Missing important events while occupied | Selective alerts and catch-up summaries |
| Searching historical statistics manually | Automatically surfaced situational intelligence |
| Interpreting scores without context | Clear match-state explanations |
| Receiving excessive or complicated information | User-controlled depth and notification frequency |

For Aarav, the product reduces research and monitoring effort while preserving analytical depth. For Rajesh, it reduces attention demands and makes the match understandable at a glance. Both can still choose to watch the broadcast whenever they wish.

## 11. Key Product Takeaway

**Same match. Same underlying data. Different fan experiences.**

The product should not require fans to use every feature or continuously monitor another screen. Tracking and notifications provide recurring convenience; contextual and situational intelligence provide deeper understanding at the right moment; catch-up and reports help fans recover missed information.

These examples demonstrate the intended user experience, not validated outcomes. Actual fan interviews and prototype testing should establish whether the proposed features reduce effort, improve understanding and encourage repeat use across matches.
