# Project Context

Condensed reference. The documents in `docs/` remain the source of truth; if this file disagrees with them, the docs win.

## Assignment

Dream11 internship: build one AI-powered artifact that solves a real problem fans face while following a live sports match. Judged on independent thinking, fan understanding, originality and thoughtful execution over complexity.

## Core problem

Fans get generic scores, commentary and stats but struggle to find what matters to *them* and understand its significance — without watching every ball or researching manually.

1. **Missing important information** — favourite-player involvement, milestones, critical moments.
2. **Lack of contextual understanding** — a score without its meaning (venue, phase, resources, benchmarks).
3. **Lack of situational player intelligence** — how a player performs in *this* kind of situation.

## Audience

Primary: fans who care but cannot or will not follow every ball (busy, player-focused, team-focused, casual, fantasy users). Secondary: analytical enthusiasts. Preferences and behaviour, not age, drive the experience. Personas: Aarav (analytical, advanced depth, player-focused) and Rajesh (team-focused, simple, critical-only alerts) — see `docs/user_example.md`.

## Product

Personalised AI Cricket Companion — **user context + live match context + historical context**, delivered proactively. Pillars: Track, Understand, Analyse. Mobile-first; sections For You / Matches / Watchlist / Profile; modes: watching live, checking occasionally, unable to watch.

## Approved features (`docs/proposed_solution.md` §3)

| # | Feature | Tier |
|---|---|---|
| 3.1 | Player and team watchlist | Core |
| 3.2 | Temporary fantasy player tracking (actual performance, no fantasy points) | Core |
| 3.3 | Personalised smart notifications (critical-only/detailed, event prefs, quiet periods, optional spoiler-aware) | Core |
| 3.4 | Live match state and score | Core |
| 3.5 | Contextual match intelligence (venue/competition benchmarks, resources, chase context) | Core |
| 3.6 | Situational batting intelligence | Core |
| 3.7 | Situational bowling intelligence | Core |
| 3.8 | Player matchup intelligence | Core |
| 3.9 | Personalised AI insight feed (primary interface) | Core |
| 3.10 | User interests and insight depth (simple / balanced / advanced) | Core |
| 3.11 | Personalised catch-up | Core |
| 3.12 | Historical evidence and transparency | Core |
| 3.13 | Context-adjusted player impact | Secondary |
| 3.14 | Personalised post-match reports | Secondary |
| 3.15 | Natural language preference setup | Secondary |

Secondary features may follow the core experience if scope must be constrained.

## Insight selection (§7)

Five factors: user relevance, situational relevance, event significance, statistical reliability, novelty. AI interprets preferences, selects insights and explains *verified* numbers at the user's depth. AI never invents numbers. Sparse evidence → broaden transparently → otherwise omit.

## Boundaries (§8)

Excluded: audio summaries, generic conversational assistant, fantasy points, fantasy leaderboards, multi-sport, social, streaming, betting, news portal, unvalidated exact predictions, dedicated advanced fielding analytics.

## Success criterion (§9)

Two fans following the same match receive different, useful and trustworthy experiences; fewer manual score checks and less research; no notification overload.

## Collaboration

ChatGPT plans, Claude implements, the user decides and relays. See `.claude/rules/collaboration.md`.
