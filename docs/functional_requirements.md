# Functional Requirements — P1

Status: approved product behaviour, 3 December 2026. Companion to problem_statement.md, proposed_solution.md and user_example.md. This document defines behaviour, not architecture or implementation status. Core requirements are intended for the showcase; secondary features may be deferred explicitly at milestone planning. Examples in prior discussions are fictional, not data fixtures or verified statistics.

## Shared product contract

The product is a proactive, personalised T20 cricket companion: track what matters, understand the game, and recover missed context. Initial demonstration uses standard uninterrupted IPL matches replayed from historical deliveries. The match is simulated; analytical calculations, personalisation and grounded AI must function. No production authentication, push infrastructure or live API dependency. See showcase_requirements.md and data_requirements.md.

All modules share stable player/match identities, a chronological match state and independent persona preferences. Match facts are identical across personas; subject, emphasis, ranking and explanation depth may differ. Only information available at the replay cursor may influence current outputs; historical reference matches must predate the replay match. Do not infer future lineups, bowlers, outcomes or tactical intentions from replay data. Missing inputs produce honest fallbacks, not invented claims. Exact thresholds and technical contracts are deferred to P3/P5.

## F1 — Tracking and preferences (core unless marked)

| ID | Requirement | Behaviour |
|---|---|---|
| F1.1 | Player tracking | Search, follow/unfollow multiple players independently of teams; show available fixtures/replays, participation and current involvement. Distinguish confirmed XI, not playing, yet to bat, batting, on strike, bowling, dismissed, quota completed and completed match where known. |
| F1.2 | Team tracking | Follow multiple teams; surface team performance, significant player contributions, phase transitions and results. Following a team does not automatically follow every player. |
| F1.3 | Temporary watchlist | Match-specific player group, including fantasy-selected players; expires after match completion while session summary remains accessible. No contest integration or fantasy scoring. Deduplicate permanent and temporary follows. |
| F1.4 | Interests | Multi-select batting, bowling, matchups, pressure situations, team performance, historical records and player performance. Preferences weight relevance, not hard exclusion of critical context. |
| F1.5 | Depth | Simple: concise explanation; Balanced: key figures plus explanation; Advanced: richer comparisons and evidence. All can expand evidence; facts and limitations unchanged. |
| F1.6 | Alerts | Minimal, Balanced, Detailed, Silent plus explicit event preferences. Silent suppresses all interruptions, not feed/catch-up. |
| F1.7 | Natural language setup (secondary) | Parse stated preferences into supported fields; user reviews/ confirms before applying; ambiguous or unstated preferences retain defaults or prompt clarification. |

Onboarding: choose teams (or neutral), players, interests, depth and alerts; all steps skippable, no account. Defaults: no follows, general intelligence, Balanced depth, important alerts, empty temporary watchlist. Edit at any point; re-rank current intelligence and apply future alerts without replaying old notifications. Recommend replay matches using actual participants; explain unmatched preferences. Persona switching isolates preferences, notification history and last-seen state. Demographics are narrative only, not ranking inputs. No automatic behavioural profiling.

Acceptance: multiple follows/unfollows; temporary group expiration and deduplication; independent preset/custom personas; editable preferences mid-replay; neutral fallback; relevant match recommendations; all depth/alert modes work; no account required.

## F2 — Event intelligence

| ID | Requirement | Behaviour |
|---|---|---|
| F2.1 | Lifecycle | Detect XI/toss where available, start, phase transitions, innings changes, result, interruptions and revisions when supported. Standard analytical phases: overs 1–6 powerplay, 7–15 middle, 16–20 death, 20 final. |
| F2.2 | Involvement | Detect batter arrival/first faced delivery, dismissal/not out, bowler introduction/return, opening/final over, quota completion; recorded catches, stumpings and run-outs. Do not assume a future bowling change. |
| F2.3 | Significant performance | Wickets, milestones (50/100 runs, 3/4/5 wickets), approaching milestones, partnerships, exceptional overs, acceleration/restriction and verified records where supported. Thresholds pending P3. |
| F2.4 | Critical situations | Close finish, demanding chase, collapse, resource loss, significant partnership, major shift or decisive delivery; use F3 context rather than raw event alone. |
| F2.5 | Significance/relevance | Separate routine/notable/important/critical match significance from low/general/indirect/direct user relevance. Explicit requested alerts can matter even for routine events. |
| F2.6 | Smart notifications | Choose notification, feed update and/or state recording independently; concise what happened + why relevant + link to details. |
| F2.7 | Management | Group related simultaneous events, deduplicate delivery/alert IDs, suppress repeats, respect user mode, consolidate at accelerated replay or forward jumps. |
| F2.8 | Anticipated involvement (secondary) | Distinguish estimates from confirmed facts; no future replay knowledge. |

Minimal: decisive events/results and selected important tracked milestones; Balanced: also tracked player starts, wickets, XI and meaningful involvement; Detailed: additional relevant phase and analytical updates; Silent: no alerts. Explicit event preferences override defaults except Silent. Routine boundaries/dots not individually alerted by default. In foreground prefer unobtrusive banners and feed; simulated absence may show in-app notification tray. No production broadcast-delay sync; cursor-based spoiler protection required.

Triggers: delivery, state transition, confirmed metadata event. F2 records events and uses F3 signals; F4/F5 may enrich selected events. Handle duplicate/corrected deliveries, extras, wickets not credited to bowler, early innings end, pause, seek and restart. Do not announce unavailable metadata at invented times.

Acceptance: detect lifecycle/involvement/milestones; context-sensitive significance; different alert outcomes for same event across personas; grouped and deduplicated alerts; Silent retains feed; replay jumps avoid floods and future information; fact-only fallback when analytics unavailable.

## F3 — Match intelligence

| ID | Requirement | Behaviour |
|---|---|---|
| F3.1 | Match state | Track format, teams, venue, innings, score, legal deliveries, wickets, phase, active players, target, current/required rates and resources. |
| F3.2 | Benchmarks | Compare competition, venue, phase, team, opposition and resource-adjusted historical states where supported; identify actual comparison scope. |
| F3.3 | First innings | Explain scoring relative to appropriate benchmarks, remaining resources, acceleration opportunities and historically supported final-score ranges (not exact predictions). |
| F3.4 | Chase | Explain runs/balls/wickets remaining, required rate, active and available players, opposition resources and comparable chase outcomes. |
| F3.5 | Resources | Identify remaining batting options and bowling quota under applicable rules; available does not imply future usage; unknown substitutions/roles disclosed. |
| F3.6 | Progression | Explain observable changes in scoring, required rate, wickets, partnerships and phases; potential turning points during play, not arbitrary momentum scores. |
| F3.7 | Comparable states | Retrieve historical situations, assess evidence, broaden filters when appropriate, disclose sample/scope; historical outcome frequency is not live probability. |
| F3.8 | Outlook | Explain current position, recent changes, historical context and what matters next; concise with expandable details. |
| F3.9 | Win prediction (optional) | Not required; any future probability model needs calibration and evaluation. |

Update factual state every delivery, reassess analysis at meaningful changes (wickets, phases, key player changes, over completion or material pressure shifts). No LLM paragraph per ball. Venue history is not evidence of today's physical pitch. Unsupported shortened matches, super overs and unusual rules handled explicitly, not guessed. Use revised targets/lengths if supported. Factual fallback when historical evidence or AI unavailable.

Acceptance: accurate standard T20 state/rates; first-innings vs chase differentiation; venue/phase/opposition comparisons when supported; resources and progression; comparable outcomes with limitations; personalised emphasis without altering facts; no future leakage; demonstrate scorecard vs contextual insight.

## F4 — Situational player intelligence

| ID | Requirement | Behaviour |
|---|---|---|
| F4.1 | Player context | Identity, role, active involvement, innings, phase, entry/current state, opponent, matchup, venue, competition and current performance. |
| F4.2 | Bowling | Opening-over wicket frequency, runs conceded, dot/boundary rates; powerplay/middle/death economy and wickets; final-over comparable defences. |
| F4.3 | Batting | Entry position/over/score/wickets, phase-specific scoring, dismissal rates, acceleration, chase and finishing context, first-N-ball scoring where supported. |
| F4.4 | Matchup | Head-to-head runs, balls, strike rate, credited dismissals, boundaries, dots and averages; broaden phase/venue restrictions when sparse. |
| F4.5 | Opposition/venue | Player records by opponent and venue, phase and relevant period where supported; account for changed roles and lineups without speculation. |
| F4.6 | Pressure | Comparable required runs, balls, wickets, role and phase; batting entry/chase and bowling defence outcomes with clear denominators. |
| F4.7 | Current vs history (secondary) | Compare current performance against meaningful phase/situation benchmarks; disclose short current samples. |
| F4.8 | Context-adjusted impact (secondary) | Benchmark-relative runs scored/conceded or other measurable differences; no universal arbitrary score or causal attribution. |
| F4.9 | Adaptive matching | Prefer closest supported comparison; broaden constraints transparently, then role/competition benchmarks or factual fallback. |
| F4.10 | Evidence | Source, historical period, format, filters, sample unit/count, metric definition, supporting records and limitations; uncertainty where appropriate. |

Triggers: participation, batting entry, bowling introduction/return, opponent change, phase change, material pressure change, milestone and involvement completion. Update current metrics each delivery; do not regenerate repetitive insights. Group relevant opposing tracked players without bias. Keep individual metrics' scopes independent rather than requiring every factor in one query.

Comparison hierarchy is conceptual: same player + situation + optional opponent/venue; same player + situation; same player + phase; role benchmark; competition benchmark; facts only. Never label a broader benchmark as player-specific. Metric-specific thresholds, matching ranges, sample units, uncertainty, role definitions, time weighting and broadening order pending P3. Distinguish team outcome conditioned on player presence from causal player impact or current win probability; historical not-out-conditioned outcomes are descriptive, not predictions. No shot/delivery-type analytics without supporting data. Fielding limited to recorded facts. Correct scoring definitions for extras, dismissals and undefined denominators must be established in P3.

Acceptance: phase and entry-specific batting/bowling; matchup and pressure comparisons; adaptive fallback; meaningful evidence and limitations; automatic change with replay context; correct metrics; no future match data or fabricated AI figures; custom personas can surface different relevant analyses.

## F5 — Personalised intelligence feed

| ID | Requirement | Behaviour |
|---|---|---|
| F5.1 | Unified feed | For You home combines match score, important events, contextual and player insights, matchups and catch-up; current relevance first, not endless timeline. |
| F5.2 | Selection | Personalise subject, analytical focus and presentation using follows, interests, situation and significance. |
| F5.3 | Ranking | Critical, highly relevant, supporting and background levels; consider novelty; evidence quality gates unsupported claims rather than being merely a weight. |
| F5.4 | Grouping | Merge related event/player/context insights, avoid duplicate cards and repeated facts; preserve independently meaningful events. |
| F5.5 | Grounded AI | Interpret verified facts, connect evidence, adapt emphasis and language; never invent/alter numbers, conditions, intent or outcome. |
| F5.6 | Depth | Headline/key takeaway, supporting context, expandable detailed evidence. Simple/Balanced/Advanced share factual basis and uncertainty. |
| F5.7 | Lifecycle | Active, updated, superseded, historical, completed; update metrics on routine balls, regenerate explanations on material change. Keep reading position stable. |
| F5.8 | Transparency | Why am I seeing this? (actual selection reasons) and historical evidence (actual provenance, filters, definitions, records and limitations). |
| F5.9 | Feedback (secondary) | Useful/less like this may adjust session preferences; no complex behavioural model or hiding critical context after one response. |

Candidate information: subject, category, context, related match/players, factual inputs, historical evidence, validity/cursor, limitations, relevance reasons and presentation. F5 consumes F2–F4 outputs, does not independently recalculate underlying facts. Ranking weights, display budget, material-change criteria, AI contracts, caching and grouping keys pending P3/P5. AI can assist selection among supported candidates, not override eligibility or evidence. If nothing notable occurs, show simple match status; do not invent novelty. AI failure: verified template/factual fallback; cached AI text must match inputs, be identified appropriately, and never show stale facts as current.

Acceptance: different subject/analytical selection for different personas and custom preferences; same facts across depth modes; grouping; meaningful refresh; independent persona history; evidence and actual ranking reasons; fallback; no stale/future insight; signature comparison works.

## F6 — Catch-up and summaries

| ID | Requirement | Behaviour |
|---|---|---|
| F6.1 | Last seen | Independent per persona and match; approximate active viewing, preserve on leaving/away; notification receipt does not imply reading. First visit gets match-so-far. |
| F6.2 | Missed events | Retrieve actual chronological interval (exclusive last-seen, inclusive current cursor); reuse F2; select important and user-relevant events. |
| F6.3 | Catch-up | Explain what happened, what matters to the user, how situation changed and what matters now; triggered by meaningful absence/significance. |
| F6.4 | Context changes | Compare previous/current score, resources, chase requirements, phases and progression; no unsupported causal claims. |
| F6.5 | Player summaries | Interval runs, balls, wickets, bowling figures, milestones and relevant history; distinguish interval from full-match totals; temporary watchlists included. |
| F6.6 | Post-match report (secondary) | Result, major events, followed player performance and supported benchmark comparisons, personalised takeaway. Basic recorded final result remains core. |
| F6.7 | Depth | Simple/Balanced/Advanced using same facts; concise default with optional expansion. |
| F6.8 | Timeline | Expand important missed events, their context and evidence; evaluator can navigate replay to moment, not video playback. |

Simulated absence freezes viewed cursor while match replay advances. On return generate catch-up before advancing acknowledged baseline; keep summary stable until consumed/dismissed; avoid repeatedly presenting same interval. Forward seek may offer catch-up instead of notifications; backwards seek must invalidate future content and establish appropriate branch/view state (exact strategy pending P5). Separate innings when interval crosses innings boundaries; show final result only when reached. No dedicated catch-up for uneventful tiny gaps; significant single event can warrant one. Factual fallback when AI/history unavailable. No surveillance or production attention tracking.

Acceptance: independent last-seen positions; accurate interval statistics and event selection; personalised player/team focus; context-change explanation; first visit and cross-innings handling; expandable timeline; simulated absence/return; no repeated summary or future leakage; secondary reports when implemented.

## Cross-module acceptance and scope control

Demonstrate actual replay-driven state, F2 events, F3/F4 evidence, F5 ranked and grounded explanation, and F6 catch-up through preset and custom personas. Same shared match state must produce different relevant outputs without factual discrepancies. Compare basic scorecard vs companion fairly. Every historical claim must be reproducible from available source data; only historical reference matches before replay match may contribute. Record feature coverage, fallback and known limitations; do not claim secondary features shipped unless verified.

Pending: P2 source feasibility/licensing/coverage; P3 metric definitions, reliability thresholds, matching and ranking, pressure and summary triggers, AI grounding; P4 final UX; P5 stack, persistence and architecture; P6 milestone priorities and acceptance tests. Assignment deadline remains unknown. No application implementation authorised by this document alone.
