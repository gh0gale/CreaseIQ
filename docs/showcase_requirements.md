# Showcase Requirements — P1

Status: approved deliverable direction, 3 December 2026. The submission is a deployed interactive product showcase of a functional personalised AI cricket companion, not a production service. The distinction should be naturally understood through experience-oriented navigation, persona selection, replay controls and a fan-facing device interface, rather than repeated disclaimers. Honest labels remain necessary for replay, cached AI and unsupported capabilities.

## Purpose and scope

Demonstrate the three problems from problem_statement.md and the approved F1–F6 behaviour. Simulate the match, not the intelligence: replay real historical match events, calculate real historical evidence and use functional preference-based selection and grounded AI explanations. Predefined personas are inputs, not hardcoded output scripts. A curated guided sequence may use cached genuine calculations/AI explanations with transparent identification; custom inputs must exercise working logic. No claim of production scale, actual live data, push delivery or video broadcast.

## Two experience layers

- Evaluator-facing website: concise product overview, experience selection, controls, comparison modes, explanation of actual system behaviour and data/AI limitations.
- Fan-facing companion: For You, Matches, Watchlist, Profile; dynamic score and intelligence, alerts, evidence and catch-up. The device framing represents what fans would use, not a static screenshot. Offer usable larger/full-screen view; responsive on mobile. Final visual design deferred to P4.

## Personas and modes

| Persona | Preferences and purpose |
|---|---|
| Aarav, 22 | Analytical/fantasy-oriented; follows Bumrah and Kohli; advanced depth, detailed alerts, pressure/matchups/bowling/history; temporary match players. |
| Rajesh, 56 | Busy team-focused fan; Mumbai Indians; simple explanations and minimal alerts; team position, critical events and catch-up. |
| Neha, 28 | Selective player-focused fan; Jadeja; balanced depth and relevant player alerts; batting and player involvement. |
| Custom | Evaluator selects actual available teams/players, interests, depth, alert preferences and optionally temporary watchlist. Neutral and skipped onboarding supported. |

Personas are fictional behavioural examples; age/gender/occupation do not determine outputs. Keep independent preferences, alert and viewed state. Recommend replay by actual participants; explain unavailable combinations and offer closest match. Never substitute a different player silently.

Guided experience: select preset persona, show curated meaningful moments (XI where supported, involvement, phase, matchup, pressure finish, absence/catch-up and completed result). Aim to communicate value in approximately 2–3 minutes, not a measured target. Independent exploration: choose available match, play/pause, accelerate, seek important moments, restart, change personas/preferences, inspect evidence and navigate companion. Custom experience: onboarding plus relevant replay recommendation, same engine as presets.

## Signature demonstrations

1. Traditional vs intelligent experience: synchronized basic scorecard and companion showing same facts at same cursor. Demonstrate how contextual information and relevant history reduce manual interpretation. Do not imply every competitor lacks these features.
2. Same Match, Different Fans: side-by-side two independently configurable personas with identical match cursor and facts; show different subject, analytical focus, detail and alerts (including absence of alerts). Changes to one persona must not alter the other. Use genuine ranking/selection, not separate scripts.
3. Simulated absence: evaluator can leave fan experience, advance replay while viewed baseline stays fixed, return to personalised missed-event summary, expand events and continue following.

## Replay and interaction

Real historical delivery sequence with clear Match Replay label and match date. Controls: play/pause, speed, step/seek, significant-moment navigation and restart. Curated moments must correspond to real records. Pause stops progression. Forward seek reconstructs state and offers catch-up rather than flooding alerts; backward seek removes future insights, notifications and results. Historical reference corpus restricted to matches before replay match; current match facts restricted to cursor. No future bowling/batting changes inferred from later deliveries. Pre-match metadata timing must be labelled accurately if no timestamp. Initial matches standard uninterrupted IPL; unsupported situations explicitly handled. Replay is score/event simulation, not video streaming.

## Transparency and reliability

Optional Behind the Intelligence panel exposes actual detected context, candidate insights, selection reasons, supporting historical sample/filter/source and AI involvement. Fan-facing cards expose Why am I seeing this? and evidence on demand. Do not display invented ranking scores or fictional statistics as results. Cache genuine outputs only with input-aware keys and clear status; if AI unavailable show factual fallback and label it. Keep UI usable during latency and avoid layout churn. No unnecessary account setup; session preferences and replay history sufficient. Deployment should be accessible without evaluator credentials or paid subscription.

## Explicit exclusions and secondary work

Exclude production account/auth/password recovery, real mobile push, video broadcasting, full fantasy scoring/contests, social/news/betting, multi-sport, mandatory live API. Actual live ingestion is future optional, not a delivery dependency. Secondary: natural-language preference setup, anticipated involvement, current performance comparison/context-adjusted impact, post-match reports, lightweight feedback; scope by P6. Basic final result remains included. No validated fan research or production-scale claim.

## Acceptance

Evaluator understands product-showcase identity from UX, can start quickly without account, explore presets and custom persona, control real historical replay, compare synchronized experiences, inspect genuine evidence and selection reasons, simulate absence and recover context. Changing preferences causes observable non-scripted output changes; no future data or fabricated metrics; fallback is usable and transparent. Final design, replay catalogue, hosting and detailed performance targets pending P2–P6. Submission deadline unknown.

## Implementation status (M7–M8, D-051)

Implemented: landing page, persona presets with their real preferences plus Neutral, custom onboarding (skippable, searchable, NL proposal before applying, F1 recommendations), catalogue (featured replays, search, IPL/T20I/ODI and team filters, outcomes hidden), workspace with full replay controls (play/pause, five speeds, event/ball/over/innings steps both ways, jump to innings and over, restart), the eight-step guided demo on IPL 1473458 with additional entries (Neha and Jadeja in IPL 1473489, T20I 1512772, ODI 1466426), the three signature demonstrations (vs Scorecard, Two fans, simulated absence), evidence on demand with source pages, and Behind the Intelligence. Guided checkpoints fix only the match, position, persona and view; every output is computed live. Deployment remains M9.

## Final guided checkpoints (D-055)

Quick highlights (IPL 1473458, RCB v MI):
1. Preferences: Aarav's profile, position 0.
2. A real alert: plays 0→3, and Kohli's arrival notification is ringed and held.
3. History for this moment: position 40, Kohli v Bumrah matchup row.
4. Same match, different fans: plays 100→108. Aarav gets the fifty alert and his New insight (Kohli's innings) is revealed; Rajesh is quiet, with the team checkpoint.
5. Step away, come back: Rajesh is away 379→453, then the catch-up.
6. Behind the intelligence: position 40, History step.

The full walkthrough keeps its 15 stops. Its Alerts and Behind stops use the same targets as above, and its Result stop stays at 511 with both reports.

## Implementation status (M7–M8-R, D-052)

Redesigned presentation, no functional removal:
- *Journey:* one continuous page (problem told through fans, persona selection with speech bubbles and a compact custom-fan drawer, then the simulation) with the real app inside a realistic phone. Comparisons use two phones on one replay cursor: Two fans, and Score app vs CreaseIQ. Behind the Intelligence is an optional section after the demo.
- *Default fan view:* progressive disclosure. One stable top insight and a short takeaway; everything else on demand.
- *Notifications:* real F2 notifications appear as in-app banners. The guide's alert steps play through the real events instead of jumping past them.

Every M7–M8 capability remains: replay controls, all F1–F6 functions, evidence, recommendations, guide and additional scenarios. Details: `docs/ui_ux_design.md` (As redesigned).
