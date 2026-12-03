# Proposed Solution

## 1. Product Overview

**Personalised AI Cricket Companion**

An AI-powered companion that combines user preferences, live cricket match context and historical player performance to automatically deliver relevant updates, contextual explanations and situational insights at the moments they matter most.

The product addresses a single connected problem: fans miss personally meaningful information and struggle to understand its significance without continuously monitoring matches or manually researching statistics.

The initial focus is cricket, particularly T20/IPL. Other sports are a future opportunity, not a requirement of the initial artifact.

## 2. Three Product Pillars

| Pillar | Objective | User outcome |
|---|---|---|
| Track | Follow favourite players, teams and important events | Never miss what matters |
| Understand | Explain the current match situation and its significance | Know what is happening and why it matters |
| Analyse | Surface historical performance in comparable situations | Understand how players perform in the present context |

The distinguishing experience is the intersection of **user context + live match context + historical cricket context**. The platform proactively delivers relevant insights instead of requiring the user to search for them.

## 3. Approved Feature Scope

The following scope consolidates the core and secondary features selected in the product discussion. Secondary features are part of the proposed product but may follow the core experience if assignment scope needs to be constrained.

### 3.1 Player and Team Watchlist — Core

**Objective:** Enable fans to follow specific players and teams independently of individual matches.

**Capabilities:** Follow/unfollow players and teams; view upcoming matches and confirmed playing XIs; see live participation and current batting or bowling status; view recent contributions.

**User benefit:** Eliminates repeated manual checks across matches and scorecards.

**When used:** Before, during and after matches.

### 3.2 Temporary Fantasy Player Tracking — Core

**Objective:** Allow users to monitor a match-specific group of players without permanently changing their favourites.

**Capabilities:** Create a temporary watchlist, manually select fantasy-lineup players, monitor their involvement and actual match contributions, remove or expire the list after the match.

**User benefit:** Consolidates player monitoring without requiring fantasy platform integration.

**When used:** Before and during a match.

**Boundary:** Fantasy points and leaderboards are not part of the approved scope; the feature tracks actual cricket performance.

### 3.3 Personalised Smart Notifications — Core

**Objective:** Inform fans about important events relevant to their interests without requiring continuous attention.

**Triggers:** Confirmed playing XI, batting arrival, bowling spell beginning, wickets, significant performances, approaching milestones, critical situations, player participation completion and match results.

**Controls:** Critical-only or more detailed notifications; event preferences; quiet periods; optional spoiler-aware delivery for fans watching delayed streams.

**User benefit:** Fans can continue working, studying or travelling while remaining informed.

**When used:** Especially when the user is away from the match.

Notifications should be selective, deduplicated and clearly distinguish confirmed events from estimates. Detailed statistics can remain in the feed rather than generating a push notification every time.

### 3.4 Live Match State and Score — Core

**Objective:** Provide a reliable foundation for understanding the ongoing match.

**Capabilities:** Current score, wickets, overs, innings, target, runs and balls remaining, current batter and bowler, match phase and match status.

**User benefit:** Users can quickly establish what is happening before reading contextual insights.

**When used:** Throughout the match.

### 3.5 Contextual Match Intelligence — Core

**Objective:** Explain the significance of the current match state rather than simply displaying numbers.

**Capabilities:** Compare scores with historical venue and competition benchmarks; assess recent scoring and wicket changes; explain remaining batting and bowling resources; contextualise chase requirements and comparable historical outcomes.

**Example:** India is 120/4 after 15 overs. If a suitable historical benchmark is 132 at the same stage, explain that India is 12 runs behind that benchmark, while accounting for wickets remaining and available batting resources.

**User benefit:** Helps both casual and knowledgeable fans understand the match quickly.

**When used:** On opening a match, at phase changes and after significant events.

Venue averages do not establish the condition of today's pitch. Any pitch assessment requires separate reliable evidence or must be labelled as an inference.

### 3.6 Situational Batting Intelligence — Core

**Objective:** Automatically reveal how a batter has historically performed in situations similar to the current one.

**Relevant contexts:** Opening, batting position, entry over, powerplay/middle/death overs, target, required run rate, wickets and balls remaining, opponent, venue, bowling type and current matchup.

**Potential insights:** Strike rate, runs per innings, boundary frequency, dismissal frequency, acceleration after entry, chase outcomes and performance relative to comparable benchmarks.

**Examples:** Kohli's performance in difficult chases; Pollard's acceleration when entering during the middle overs of historical IPL matches.

**User benefit:** Explains a tracked batter's strengths, weaknesses and potential relevance to the current situation.

**When used:** When a batter arrives, changes phase, faces a new matchup or encounters a meaningful pressure situation.

### 3.7 Situational Bowling Intelligence — Core

**Objective:** Reveal how a bowler has performed under circumstances comparable to the current match state.

**Relevant contexts:** Opening spell, match phase, current batter, target to defend, balls and wickets remaining, venue, opponent and innings.

**Potential insights:** Wicket frequency, average runs conceded, economy, dot-ball rate, boundary rate, dismissal frequency and historical target-defending success.

**Example:** When Bumrah bowls the final over with 15 required, show his record defending comparable final-over targets. If the exact sample is insufficient, broaden the target band or use his general death-over record.

**User benefit:** Makes bowling involvement more meaningful without manual statistical research.

**When used:** When a bowler begins a spell, changes phase or faces a critical match situation.

### 3.8 Player Matchup Intelligence — Core

**Objective:** Highlight relevant historical batter-bowler encounters when those players face each other.

**Capabilities:** Runs, balls faced, dismissals, strike rate and boundary/dot-ball frequency; phase-specific comparisons when evidence is sufficient.

**User benefit:** Adds context and excitement to individual battles.

**When used:** When a batter arrives or a new bowler begins a spell.

This is a specialised form of situational player intelligence, not necessarily a separate application screen.

### 3.9 Personalised AI Insight Feed — Core

**Objective:** Present a single, prioritised stream of information that matters to each fan.

**Capabilities:** Combine player updates, match context, situational statistics, matchups and significant events. Select and explain insights according to user preferences, current circumstances, event importance, evidence strength and novelty.

**User benefit:** Avoids searching, filtering and interpreting unnecessary information.

**When used:** Throughout the match; this is the primary application interface.

The same match can produce different feeds for a bowling-focused fan, a batting-focused fan and a team-focused fan.

### 3.10 User Interests and Insight Depth — Core

**Objective:** Adapt the experience to different levels of knowledge and attention.

**Capabilities:** Favourite players and teams; interests such as batting, bowling, matchups, pressure situations, historical records and team performance; notification frequency; simple, balanced or advanced explanations.

**User benefit:** Users receive the information they want in a format they can easily understand.

**When used:** During onboarding and whenever preferences change.

Onboarding should be lightweight: selecting one player or team is sufficient to begin. More detailed preferences are optional.

### 3.11 Personalised Catch-Up — Core

**Objective:** Help returning fans understand what they missed in seconds.

**Capabilities:** Summarise important events since the last visit, prioritise followed players and teams, explain the current match position and highlight upcoming significant situations when supported by the data.

**User benefit:** Removes the need to read lengthy ball-by-ball commentary.

**When used:** After a period away from the match.

### 3.12 Historical Evidence and Transparency — Core

**Objective:** Ensure insights are trustworthy and understandable.

**Capabilities:** Show sample size, time period, competition, filters, benchmark definition and source; allow expansion to view underlying evidence; qualify small samples and distinguish historical outcomes from predictions.

**User benefit:** Fans can understand why an insight is credible and what its limitations are.

**When used:** Wherever historical statistics are presented; detailed evidence is available on demand.

### 3.13 Context-Adjusted Player Impact — Secondary

**Objective:** Assess performance relative to the difficulty of a match situation rather than raw statistics alone.

**Example:** A bowler conceding eight runs in a death over with a comparable benchmark of twelve performed better against that benchmark than a bowler conceding six in a middle over with a benchmark of five.

**User benefit:** Provides more meaningful player assessment.

**When used:** After a spell, innings, decisive contribution or completed match.

A contextual benchmark is not proof of an individual's causal impact on the match outcome.

### 3.14 Personalised Post-Match Reports — Secondary

**Objective:** Summarise the match from the individual fan's perspective.

**Capabilities:** Result, significant moments, followed-player performances, contextual comparisons and relevant contributions.

**User benefit:** Provides a concise understanding of the match even when the fan missed most of it.

**When used:** Once after the match or on the next visit.

### 3.15 Natural Language Preference Setup — Secondary

**Objective:** Let users describe the experience they want without configuring many individual settings.

**Example:** “I follow Mumbai Indians and Bumrah. Tell me when he starts bowling, but only show detailed statistics during important moments.”

**User benefit:** Reduces onboarding effort and makes personalisation more accessible.

**When used:** During onboarding or when adjusting preferences. Users should be able to review and correct the interpreted preferences.

## 4. User Journey and Feature Usage

| Stage | Product behaviour | Main features |
|---|---|---|
| Onboarding | Fan chooses players, teams and optional preferences | Watchlist, insight depth |
| Before match | Shows upcoming participation and confirmed lineups | Tracking, temporary lists, notifications |
| Match begins | Establishes live state and relevant opening context | Live score, match intelligence |
| Tracked player becomes involved | Delivers relevant historical performance and matchups | Batting/bowling intelligence |
| Match situation changes | Refreshes context and prioritises meaningful new insights | AI feed, contextual analysis |
| Fan is occupied | Delivers selected important alerts | Smart notifications |
| Fan returns | Summarises missed events and current position | Catch-up, personalised feed |
| Match ends | Explains results and followed-player contributions | Impact analysis, post-match report |

### Expected Usage and Value

| Feature group | Expected frequency | Primary value |
|---|---|---|
| Feed, tracking and notifications | Frequent across matches | Recurring convenience |
| Catch-up | Frequent for intermittent viewers | Saves attention and time |
| Match context | At score checks and important changes | Understanding |
| Situational intelligence and matchups | During relevant player involvement | Main differentiation |
| Evidence details | On demand | Trust and deeper research |
| Impact analysis and reports | At contribution or match completion | Reflection |
| Preference setup | Infrequent | Long-term personalisation |

These are hypotheses, not measured usage patterns. The most innovative feature need not be the most frequently used feature.

## 5. Application Experience

The proposed experience is mobile-first and primarily proactive rather than chatbot-driven.

| Section | Purpose |
|---|---|
| For You | Personalised feed, important events and catch-up |
| Matches | Ongoing/upcoming matches, scores and match context |
| Watchlist | Followed players, teams and temporary player lists |
| Profile | Interests, explanation depth and notification controls |

Three viewing modes are supported:

- **Watching live:** A second-screen companion providing relevant insights without interrupting the broadcast unnecessarily.
- **Checking occasionally:** A quick current-state explanation and personalised catch-up.
- **Unable to watch:** Selective notifications about personally important moments.

The product should minimise the attention required, not become another screen the fan must constantly monitor.

## 6. Information Required

This section specifies product data needs only, not the implementation or data-acquisition approach.

| Data category | Required information | Purpose |
|---|---|---|
| User preferences | Followed players/teams, temporary lists, interests, detail level, notification preferences, last-seen match state | Personalisation and catch-up |
| Live match metadata | Teams, competition, format, venue, toss, playing XI, status | Match and participation context |
| Live delivery data | Innings, over, delivery, batter, non-striker, bowler, runs, extras, wickets | Event detection and performance |
| Live match resources | Score, target, legal balls remaining, wickets, batting order where known, bowling overs used | Chase and match intelligence |
| Historical delivery data | Past matches with equivalent ball-by-ball details, dates, players and venues | Situational comparisons and matchups |
| Historical outcomes | Targets, innings progression, match results and player participation | Comparable situation outcomes |
| Player attributes | Stable identities, batting handedness, bowling style and roles | More relevant matchups and context |
| Supplementary context | Reliable pitch reports, weather, boundary dimensions and recent form | Optional refinements where available |

Derived information includes match phase, player role, pressure context, historical benchmarks, similarity groups, significant events, evidence strength and insight relevance.

Advanced delivery tracking, detailed fielding positions and proprietary fantasy leaderboards are not necessary for the core product. Age, income, occupation and precise location are not required for personalisation.

## 7. Insight Selection and AI Responsibilities

The product should consider five factors before showing an insight:

1. **User relevance:** Does it match the fan's interests?
2. **Situational relevance:** Does it relate to what is happening now?
3. **Event significance:** Is it meaningful enough to deserve attention?
4. **Statistical reliability:** Is there sufficient historical evidence?
5. **Novelty:** Has essentially the same information already been shown?

AI should contribute meaningfully by interpreting natural language preferences, selecting relevant insights and explaining verified statistical results at the user's preferred level of detail. Numerical claims must be grounded in actual data rather than invented by AI.

When exact historical comparisons are sparse, broaden the comparison transparently: for example, move from a specific opponent and venue to comparable final-over targets, then to the player's general death-over performance. If evidence remains insufficient, omit the claim or clearly communicate the limitation.

Historical success rates are not current win probabilities. For instance, the proportion of successful chases in which Kohli finished unbeaten does not establish the probability of winning while he is currently batting.

## 8. Product Boundaries

The approved scope excludes audio summaries, generic conversational cricket assistants, fantasy points calculation, fantasy leaderboard integration, multi-sport support, social networks, live streaming, betting recommendations, a news portal and unvalidated exact predictions. These may be considered separately in the future where appropriate.

Fielding contributions may be included when supported by reliable match data, but advanced fielding analytics are not a dedicated initial feature.

## 9. Assignment Alignment and Success Criteria

The solution addresses a real fan problem through a cohesive experience that combines tracking, understanding and analysis. Its proposed originality lies in automatically delivering personalised historical intelligence at the point of relevance, rather than claiming that individual statistics or alerts are novel.

The artifact should demonstrate that two fans following the same match receive different, useful and trustworthy experiences. It should reduce manual score checks and research, make match context easier to understand, and avoid excessive notifications.

Actual demand, feature usage, insight relevance and ease of use require fan validation. The product definition is approved in principle; implementation decisions, data-provider selection and technical architecture remain outside this document.
