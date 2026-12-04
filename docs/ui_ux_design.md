# UI/UX Design Direction — P4

Status: direction approved on 3 December 2026 (D-038). Implemented in the combined M7–M8 cycle (D-051); the M1–M6 development interface has been removed.

## Visual direction

- **Style:** a modern, minimal sports-analytics interface.
- **Colour:** a dark navy and charcoal theme, with restrained green accents.
- **Typography:** Poppins, using tabular figures for all numbers so that score columns stay aligned.
- **Surfaces:** subtle borders and clean cards.
- **Motion:** used only where it carries meaning, such as a score update, an arriving insight or a catch-up expanding. It respects `prefers-reduced-motion`.
- **Screen sizes:** desktop, tablet and mobile are all supported.

## Experience layers (from showcase_requirements.md)

- **Evaluator showcase:**
  - product overview;
  - experience selection;
  - persona selection;
  - replay controls;
  - comparison modes;
  - the Behind the Intelligence panel.

  On desktop, the showcase controls sit next to the interactive companion.
- **Fan-facing companion:**
  - navigation: For You, Matches, Watchlist and Profile;
  - dynamic score;
  - insights;
  - alerts;
  - evidence on demand;
  - catch-up.

  It appears inside a device frame on desktop, has a usable full-screen view, and adapts to the available space on mobile.

## Signature demonstrations to support

1. **Traditional versus intelligent:** a basic scorecard and the companion, synchronised at the same replay cursor.
2. **Same Match, Different Fans:** two independently configured personas side by side, sharing one cursor.
3. **Simulated absence and catch-up:** the fan leaves the match, the replay advances, and on return the fan gets a personalised summary of what they missed.

## Labelling

- The Match Replay label and the match date are always visible.
- Each value carries a label: live, historical, derived or estimate.
- Cached AI output and factual fallbacks are labelled.
- Totals are qualified as "in available ball-by-ball data".

## As implemented (M7–M8)

- **Name:** provisional **CreaseIQ** ("Your match, understood."), set in one place (`frontend/src/shared/brand.ts`) and pending approval. The footer states it is an independent showcase with no affiliation to Dream11, the IPL, the BCCI or the ICC, using Cricsheet data.
- **Tokens:** background #0B1018, panels #111827-range, accent #4ADE80, warning and danger tones; Poppins 400–700 with tabular figures (`frontend/src/app/globals.css`). Lucide icons. No component library; charts are small purpose-built SVG/div components (chase bar, runs per over, ball strip).
- **Routes:** `/` landing (problem, solution, Track/Understand/Analyse, a live preview card from a real feed, entry points); `/start` persona choice and custom onboarding; `/experience` the workspace.
- **Workspace:** desktop has evaluator controls in a 330 px left column and the companion on the right (phone-width frame, or wide view). Tablet and mobile move the controls into a left drawer with play and next-ball buttons in the header; there is no miniature phone frame on a phone.
- **View modes:** Companion; Two fans; vs Scorecard; Behind.
- **Companion:** header (persona, teams, notification bell with unread count), Match Replay strip, For You (overview, summaries, primary card, three supporting cards, recent events), Matches, Watchlist, Profile; bottom navigation. At wide widths For You uses two columns (container query).
- **Labels:** every stat tile carries a Live, Historical, Derived or Estimate tag in text; evidence tiers are text badges ("Stronger evidence", "Standard evidence", "Limited sample"); AI source badges are small and textual ("AI explanation", "AI explanation (reused)", "Verified facts, no AI"). Colour is never the only signal.
- **Cricket presentation:** overs count legal balls only; a wide or no-ball shows as "14.3+" with a "wd"/"nb" mark; a player confirmation is "Player confirmation (no ball bowled)". No raw keys or developer terms in the fan view.
- **Loading:** skeleton lines inside the card that is waiting; no full-screen loaders; AI text arrives under facts that are already shown.
- **Accessibility:** visible focus outlines, labelled controls, native `<dialog>` sheets (Escape closes), radiogroup segmented controls, reduced-motion support.

## Not blockers

Final approval of the provisional product name.

