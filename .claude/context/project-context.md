# Project Context

Condensed reference. The documents in `docs/` remain the source of truth; if this file disagrees with them, the docs win. For deliverable scope, `showcase_requirements.md` overrides production infrastructure implied by older docs (D-018).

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

Personalised AI Cricket Companion — **user context + live match context + historical context**, delivered proactively. Pillars: Track, Understand, Analyse. Fan companion sections: For You / Matches / Watchlist / Profile.

## Deliverable (P1, D-010)

A **deployed interactive product showcase**, not a production app. **Simulate the match, not the intelligence:** real historical IPL deliveries are replayed; analytics, evidence, personalisation and grounded AI genuinely run. Detail: `docs/showcase_requirements.md`.

- Two layers: evaluator-facing website (overview, persona/experience selection, replay controls, comparisons, Behind the Intelligence) and fan-facing companion in a device frame (For You, Matches, Watchlist, Profile), usable full-screen and responsive.
- Personas: Aarav (analytical, Bumrah + Kohli, advanced, detailed alerts), Rajesh (Mumbai Indians, simple, minimal alerts), Neha (Jadeja, balanced), Custom. Preferences only, never scripted outputs.
- Signature demos: Traditional vs intelligent; Same Match, Different Fans; simulated absence + catch-up.
- Replay controls: play/pause, speed, step/seek, significant-moment navigation, restart. Forward seek offers catch-up; backward seek removes future content.
- Excluded for the deliverable: production auth/accounts, real push, live API, video, full fantasy integration, multi-sport, production-scale infra. Session state and in-app notifications suffice.

## Functional modules (P1, D-009 — `docs/functional_requirements.md`)

| Module | Scope |
|---|---|
| F1 Tracking and preferences | Player/team follows, temporary watchlist, interests, depth (Simple/Balanced/Advanced), alerts (Minimal/Balanced/Detailed/Silent), NL setup (secondary) |
| F2 Event intelligence | Lifecycle, involvement, performance, critical situations, significance vs relevance, smart in-app notifications, grouping/dedup |
| F3 Match intelligence | State, benchmarks, first innings vs chase, resources, progression, comparable states, outlook |
| F4 Situational player intelligence | Bowling, batting, matchup, opposition/venue, pressure, adaptive matching, evidence |
| F5 Personalised intelligence feed | Selection, ranking, grouping, grounded AI, depth, lifecycle, transparency |
| F6 Catch-up and summaries | Per-persona per-match last-seen, missed events, context changes, player summaries, timeline |

Data needs: `docs/data_requirements.md`. Provider: Cricsheet (D-021). Feasibility: `docs/data_feasibility_report.md` (approved, D-024 to D-029).

Design (approved P3–P6, D-030 to D-040): intelligence I1–I8 in `docs/intelligence_system_design.md` (+ metric catalogue, policies); UI direction `docs/ui_ux_design.md`; architecture/stack `docs/system_architecture.md` (FastAPI + DuckDB/Parquet backend, Next.js frontend, modular monolith); roadmap `docs/implementation_roadmap.md` (M0–M9).

**Scope amendment (D-020):** limited-overs companion — IPL and men's T20I with full F1–F6; men's ODI included, depth set at P6; Test and other leagues excluded. One shared format-aware system. Pooling rules: D-022.

Phases (D-015): overs 1–6 powerplay, 7–15 middle, 16–20 death; over 20 final.

## Original feature list (`docs/proposed_solution.md` §3)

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
