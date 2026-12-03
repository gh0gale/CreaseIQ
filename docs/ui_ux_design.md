# UI/UX Design Direction — P4

Status: direction approved on 3 December 2026 (D-038). The detailed visual design is built in M7 and M8. The M1 frontend is a functional development interface only, so it is not polished.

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

## Not blockers

The final product name and branding.
