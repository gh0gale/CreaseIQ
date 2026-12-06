# UI/UX Design Direction — P4

Status: direction approved on 3 December 2026 (D-038). Implemented in the combined M7–M8 cycle (D-051) and redesigned in M7–M8-R (D-052): the visual identity below supersedes the original dark navy and green direction. The M1–M6 development interface has been removed.

## Visual direction

- **Brand symbol (M9.3, D-064):** "Ci": a C arc (the crease) in the accent orange-to-red, a white stem (the crease line, the "i") and a red ball as its dot, on the near-black page colour. Source `frontend/src/app/icon.svg`; the Wordmark (`shared/ui.tsx`) uses the same drawing without the tile. Favicon, touch icon and the 1200x630 link preview (`public/og.png`, final editorial version: the wordmark, "Personalised cricket intelligence", the three-line headline with the gradient on "Different needs.", "Your match, understood.", a subtle crease line over "Track · Understand · Analyse", and the landing page's outlined "Every fan counts" and diagonal texture) derive from it. Functional icons (bell, settings, playback, evidence) are unchanged.

- **Style:** a modern, minimal sports-analytics interface.
- **Colour (M7–M8-R):** a warm off-white page, white content surfaces and charcoal type, with one restrained vermilion accent for action and selection, a dark surface for the live score, and semantic colours for wickets, boundaries, cautions and information. (Originally dark navy and green.)
- **Typography (M7–M8-R):** Inter, using tabular figures for all numbers so that score columns stay aligned. (Originally Poppins.)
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

## As redesigned (M7–M8-R, D-052)

The M7–M8 interface showed too much at once and read as a technical dashboard. M7–M8-R keeps every capability and changes its presentation. Influence of the evaluator's reference: a product story on the left and a realistic, working phone on the right, with scenario selection beside the phone. No branding, copy or colours were taken from it.

**Evaluator journey: one continuous page** (`/`; `/start` and `/experience` redirect to its anchors):
1. *The problem, through fans* (`#fans`): "Same match. Different fans. Different needs." in one short paragraph, then the four approved presets and "Create your own" as cards. Each card has a name, a one-line description, a speech bubble with what that fan wants, and a preference line read from the persona's real preferences. The story copy is illustrative (fictional fans) and does not change preferences. Selecting a card sets the fan; "Watch the match as …" scrolls to the simulation. Custom setup is a drawer: one compact form (name, plain-language statement with a proposal to confirm, teams, players, interests, detail, alerts) ending in F1 recommendations; choosing a match opens that fan on that match.
2. *The solution* (`#simulation`): views One fan, Two fans, and Score app vs CreaseIQ.
3. *How it works* (`#how`), then *Behind the intelligence* (`#behind`), collapsed until opened. A guide step can open it.

**Simulation layout.**
- *One fan, desktop:* a workspace on the left and the phone on the right, sticky while the left column scrolls. The workspace has: fan (avatar, description, preference line, quick switch), replay (current event, per-innings progress, previous ball / play-pause / next ball, speed; "More" for event, over and innings steps, jump to over and restart), guided demo, step away and come back, match (change via a drawer with recommended, featured and all replays), full scorecard (folded), and AI status.
- *Two fans and Score app vs CreaseIQ:* a sticky horizontal replay bar above two phones, side by side from 768 px, each with its fan's header and absence control. Below 768 px a switch shows one phone at a time. The conventional score app is fair: the same dark score card, ball by ball, last-ball text and full scorecard, nothing personal.
- *Phone frame* (`showcase/phone.tsx`): bezel, status bar and home indicator from 640 px up; on smaller screens the app fills the width with no frame. In-app detail screens, the notification centre and the banner stay inside the screen (`ScreenContext`).

**The app inside the phone.** Header (wordmark, bell with unread count, fan avatar), bottom navigation (Home, Matches, Following, Profile). Home in three layers:
1. *Immediate:* the dark live-score card (teams, score, overs, chase need, batters, bowler, this over's balls; rates, partnership and runs per over under "Match details"), a returning fan's catch-up, and one top insight. The top insight shows its headline, up to three figures with value-kind tags, one short takeaway (AI explanation clamped to four lines, or the verified takeaway), its first limitation and evidence tier.
2. *Quick:* "More for you" as short rows, the three latest "Recent moments" (more on request), "Earlier insights", and background context (folded).
3. *Detail:* a screen per insight with every figure, the full AI explanation with observations and "For you", every limitation, "Why am I seeing this?" (reasons and score components) and Evidence (scope, sample, values, full record and source matches).

**Attention rules.** The score updates every ball; the top insight does not:
- The pinned insight stays while its group is active. A new revision of the same insight updates in place.
- A materially different top insight is offered as "New insight · Show" ("Key moment" for critical); it never replaces what the fan is reading.
- When the pinned insight's context ends, it moves to "Earlier insights" with the score at which it was last current, and the current top insight takes its place.
- A detail screen is a frozen snapshot that states the moment it describes. Once the replay moves on it says so, with "Back to latest"; an earlier insight is labelled as no longer current.
- Rewind and restart drop memory from later positions. Memory is per fan and match, in memory only, and bounded.
- No layout change adds model calls: only the pinned card is explained automatically.

**Notifications.**
- An in-app banner at the top of the phone shows the app identity, title and brief detail. It drops in, can be dismissed, hides after about 6.5 s, and stays in the notification centre. Tapping it opens the centre with that alert expanded and its reason.
- Only notifications the backend selected for that fan are shown, with no extra or rewritten text. Banners are hidden while the fan is away and in Silent mode.
- A burst during fast playback shows the newest alert with "+N more". A banner about a moment after the cursor is dropped on rewind. It is labelled as an in-app simulation, not device push.
- Why alerts were rarely seen in M7–M8: the guide jumped straight to its checkpoints, and a jump correctly raises no alerts for the skipped interval (seek protection). The alert was then only a badge on the bell. Guide steps 1, 3 and 4 now start a few events early and offer "Play to …", so the banner comes from the actual event (Kohli's arrival, his 45 and his 50).

**Catch-up.** Concise by default: how the score changed while away, the chase need then and now, the biggest moment (an actual event, the fan's own players first), and the AI headline with "what matters now". "Full catch-up" adds every narrative section, the followed players' interval and match figures, and the full timeline. "Back to the match" dismisses it.

**Visual identity.**
- *Tokens:* page #F5F5F3, surfaces #FFFFFF, sunk #EFEEEA, lines #E4E2DC, text #171717 and #66645F, accent #CF3B1E (4.9:1 on white; the suggested #D84325 is 4.4:1, too low for small text), secondary accent #FF6B35 (chase need and live dot on the dark card only), match surface #232931.
- *Semantic colours:* wicket #C42B2B, boundary and stronger evidence #13795B, information and AI label #1D5FBF, caution #A15C07.
- *Type and components:* Inter with tabular figures; compact sentence-case labels instead of uppercase; one button hierarchy (dark for playback, vermilion for primary actions, white for secondary); segmented controls on a sunk track.

**Visual identity, revised (M7–M8-R2, D-053).** After review the light identity read as dated and generic. Replaced with a dark sports-media look in the spirit of modern Indian cricket apps (reference screenshots of FanCode and Dream11 supplied by the product owner; no logos, names, imagery or copy taken from them):
- *Tokens:* page #07090D, surfaces #10141B / #161B24, lines #1F2530, text #F3F4F6 and #98A1B0 (7:1), accent #FF5A1F for text and marks (5.9:1 on surfaces), primary buttons a #D9380F to #C8241A gradient with white text (4.6:1 or better), live badge #E11D48, semantic wicket #FF4D5E, boundary #22C58B, information #5AA7FF, caution #F5A524.
- *Type:* Barlow Condensed bold italic uppercase for headlines, section rails, tags, the wordmark and the live score; Inter for reading.
- *Patterns:* hero with orange and red glow, diagonal stripes and an outlined watermark; "Pick a fan >" rail of poster tiles (gradient poster, speech bubble, tag, Watching / Select) with arrow buttons; live badge with pulsing dot; glowing striped live-score card; phone with a warm glow.
- *Phone mock-up (R2, second follow-up):* a light titanium device (light frame, black inner bezel, side buttons, warm glow) so it stands out on the dark page; the app inside uses the site's own dark design. Below 640 px the app fills the width, unframed.
- *Third follow-up (R2):* the score card leads the phone; the top insight is compact (headline up to three lines, up to three figures that fill the row, a two-line takeaway, one limitation line, then Details). Every figure and the full text stay one tap away in Details. No visible scrollbar in the phone, minimal side padding. Cards and panels use plain surfaces without outlines or coloured rings. Pressing Play leaves the walkthrough (except to finish a walkthrough step's own playback); starting the walkthrough pauses free play. Restart sits on the remote. From 768 px the demo section fills the screen below the nav and snaps into place; tablets get controls | phone, wide screens walkthrough | phone | controls. The walkthrough spotlight is a pulsing orange ring with a "Look here" label, clipped to the visible app area.
- *One screen:* on desktop the simulation section fills one screen below the navigation (compact header row: live badge, title, view switch). The phone screen height is clamp(560 px, 100dvh − 13.25 rem, 860 px) for one phone and clamp(520 px, 100dvh − 18.25 rem, 800 px) for two, width from the 9:19.5 ratio; side columns take the same height and scroll on their own. Viewports shorter than about 775 px keep the 560 px minimum and scroll slightly rather than squash the phone.
- *Layout per view:* One fan uses three columns: walkthrough on the left, the phone centred, fan and replay controls (remote, step away, match, scorecard, AI status) on the right. Two fans and Score app vs CreaseIQ use a control column (remote, walkthrough, match) beside the two phones. Below 1024 px the pieces stack in reading order (fan, sticky remote, phone, walkthrough, rest); below 768 px the two-phone views show one phone at a time.
- *Walkthrough (superseded in part by the fourth follow-up: four-part story, 15 stops):* 14 stops on IPL 1473458 (live score, alerts, top insight, evidence, More for you, milestone alert, Following, two fans, step away and catch-up, score app comparison, Matches, Profile, Behind the intelligence, result and report). Each stop sets match position, fan(s), view and app tab, spotlights the relevant element inside the phone (data-tour anchors; a ring with the rest dimmed, scrolled into view inside the app only) and starts the replay itself where alerts are the point, pausing at the end position. The evaluator can pause, step, tap or leave at any time; when it is not running, the left column lists every stop for direct access.
- *Readability:* muted text raised to #B3BBC8 (about 9:1 on surfaces); small helper text 12 px minimum in the workspace.
- *Checked sizes (headless Chrome):* 1280×800 and 1536×864 laptops, 1920×1080 desktop, iPad 11 in portrait 820×1180 and landscape 1180×820, iPad 13 in landscape 1366×1024, iPhone 15 393×852, iPhone 15/17 Pro Max 430×932, Galaxy 360×780. No horizontal overflow at any of them.
- Journey, attention rules and functions are unchanged.

**Responsive.**
- *1024 px and up:* side by side.
- *640–1023 px:* stacked, with the replay card sticky under the nav and a framed phone.
- *Under 640 px:* the app at full width, no frame, sticky replay card, and a phone switch in Two fans.
- Verified with no horizontal overflow at 1440, 1280, 1024, 820 and 390 px.

## Not blockers

Final approval of the provisional product name.
- *Fourth follow-up (R2):* insight cards are split into small headed sections: the situation now (first sentence of the deterministic headline), the figures, History (the rest of the headline) and What it means (the AI focus line or its first two whole sentences; full text in Details). No ellipsis anywhere on the card. The walkthrough tells one story in four parts over 15 stops and returns the evaluator's own fan when they leave. The spotlight rings the alert banner while it is on screen (then the bell) and disappears when its target is on another tab, scrolled away or covered. A fourth view, On the stream, is a concept of the product on a live broadcast: the drawn field stands in for video, while the alert, top insight and score bar are live for the fan.
- *Fifth follow-up (R2):* the walkthrough is presented as a feature tour, not one fan's story: its parts are Following a match, Why it is different, Different fans and Full time; each step says which fan and view it sets in the demo, and the demo header shows "Set by the feature tour, step N" while it runs. On the stream now looks like a broadcast: a perspective ground with stands, outfield, 30-yard circle, pitch and an illustrative field (labelled as a drawing), and a broadcast score bar in the teams' colours built from the live replay state (score, overs, both batters with striker marker, chase or phase context, bowler figures and this over). Inspired by broadcast score bars generally; no league or broadcaster branding.
- *Sixth follow-up (R2):* On the stream is the default and first view (then One fan, Two fans, Score app vs CreaseIQ). The feature tour starts there (stop 1, before the first ball, the score bar showing both teams and the toss), then moves to Aarav's phone for the features in detail.

### Final product polish before M9 (D-054)

- *Quick highlights:* a second tour of six existing checkpoints (about 90 seconds): Aarav's preferences (Profile tab, before the first ball), a real alert (Kohli walks out), the Kohli v Bumrah matchup record at Bumrah's first over, Same match, different fans (Kohli's fifty alerts Aarav only), Step away, come back (Rajesh, Mumbai's chase) and Behind the intelligence. Same replay positions, alerts, ranking and evidence as the full walkthrough; shorter wording only. The start panel offers Quick highlights first, the full 15-step walkthrough second, and lists the 15 steps under a collapsed "All 15 steps".
- *Insight card (default):* the first headline sentence as the headline; at most three figures whose values are not already written in the headline (no number shown twice); the historical comparison under "In history"; one plain-language line under "For you" (the first AI or deterministic sentence without figures); then the evidence sample ("Based on N balls in M matches") and the first limitation. All figures, the full AI explanation, every limitation and the evidence stay in Details. The stream overlay uses the same summary with two figures.
- *Catch-up:* "You missed 5.3 overs (33 balls)"; before → after score; runs and wickets while away in overs; for chases, what was needed then and now and whether the asking rate rose or fell; the biggest moment; the AI "what matters now". The full moment count and timeline stay under Full catch-up.
- *Two phones:* inside side-by-side phones the score card keeps only the score lines and the chase, so each fan's alerts and insights show first. Both phones still share one cursor and the same facts.
- *Labels:* team names on the score card sit on their own line (never truncated or under the score); fan taglines and match names wrap; Create your own has a button next to Pick a fan.
- *Wording:* the demo badge reads Live replay, the navigation Match replay, the first view Simulated stream; the stream frame is labelled "Simulated stream · Match replay" and "Illustrative field: not recorded positions".

### Final guided-experience corrections (D-055)

- *Guided highlights are semantic:* a step names its target as `name#ref`. The ring goes only to the element with that `data-tour` whose `data-ref` holds the notification, candidate or player id, for example Kohli's arrival alert or the Kohli v Bumrah matchup row, never "whatever card is in that place". A target inside the fan's feed counts only once that feed matches the replay position. Fallback targets wait 2.5 s. A notification ringed by the current step stays up until the step changes.
- *Kohli's arrival:* the alert stop plays 0→3, so the real "V Kohli comes to the crease" notification is the banner. Salt's wicket (event 5) is not reached.
- *Two fans:* at Kohli's fifty (position 108), the guide presses Aarav's own New insight control once his feed has arrived. His top insight becomes Kohli's innings (51 off 29) while Rajesh's stays the team checkpoint (After 8 overs: 85/1), and both cards are ringed. Same score on both phones; ranking and preferences unchanged.
- *Behind the intelligence:* the final step of both tours goes back to Bumrah's first over (position 40) and opens on History. The evidence behind the fan's own cards comes first, including Kohli v Bumrah (95 balls, 16 matches), with the qualifications that apply. The copy follows the match state: before the end, future balls and the result are hidden; after the final event, the result is known.
- *Catch-up:* "While you were away", then balls missed (overs), Before and Now scores, runs scored and wickets lost, "You missed" (the key moment), the chase now ("now need 63 from 26 balls; required rate up from 14.03 to 14.54") and one AI takeaway under "What matters now". Balanced and advanced detail add the fan's players while away. Full catch-up and Back to the match share one row; Full catch-up keeps every narrative section, the players and the timeline.
- *Replay wording:* the phone score card reads Replay running only while the replay plays, and otherwise Replay paused, Innings break or Result. The value tag for current-match facts reads "this match", not LIVE. The score-app phone header reads Scores.
- *Two phones:* each fan has one compact line (name, fan switch, what they follow). The phone height follows the viewport down to 380 px, with a minimum width of 252 px so text keeps its size. Both phones fit at 1920×1080, 1440×900 and 1366×768. At 1280×720 only the bottom 19 px of the bezel falls below the fold, and the tab bar stays visible.

## Mobile experience and attention-aware delivery (M9.4, D-066)

### Baseline (owner's phone recording, 62 s at 384x848, and code audit)

| Problem seen | Root cause |
|---|---|
| Phone inside a phone: page navigation, app header, app tab bar and view tabs all on screen; the app scrolled inside a fixed-height frame | The phone frame kept a fixed height and an inner scroller below 640 px, so the page and the app competed for scrolling |
| Stream: the alert banner (about 46% of the width) and the insight overlay (about 40%) covered most of the field | Two desktop overlays were reused at phone size |
| Two fans shown one at a time behind tabs | Two phones cannot fit side by side, and the tab switch hid the comparison it was meant to show |
| A tall control block and a large tour panel before the app | Two-row playback controls (speeds, restart, More) and the full GuideStart and GuidePanel at every width |
| Fan cards clipped at the edge; "5,699" stat at the edge | A horizontal carousel of fixed 272 px cards; large stat type |
| Metric-heavy insight cards; dense "More for you" | The glance card showed the whole headline, figures, the AI line and limitations, and every supporting row was always open |

### Layout (phones, below 640 px)

- **Flow mode.** The app is the page: no frame, no fixed height, no inner scroll. The app header shows the fan ("Aarav's CreaseIQ", tap for the profile) and the bell; the page navigation is not sticky on phones. The alert banner and the app tab bar are sticky; the tab bar sits above the walkthrough dock and the bottom safe area. In-app screens (insight detail, notifications) open full screen.
- **Controls.** One row: previous, play, next, status, a speed button that cycles 0.5x, 1x, 2x and 5x, and More (restart and the rest). View tabs use short labels: Stream, One fan, Two fans, Score app.
- **Stream.** The field is full width. The alert is a one-line strip on the field ("Wicket: PD Salt 4 (2) +2"); the top insight sits below the field with "Open Aarav's app". The transparency note stays.
- **Two fans and Score app vs CreaseIQ (below 768 px).** One "Same match, same ball for both" header (score, overs, innings, phase, chase, current ball), then two columns from each fan's own feed request: who they follow, depth and alert level, their latest alert or why there is none (phone down, silent, nothing has met the level), their top insight at glance depth, their own New insight control, and "Open {fan}'s app". Score app vs CreaseIQ puts the conventional score app (batters, bowler, this over) beside the fan. Below 360 px the columns stack.
- **Walkthrough.** A compact start panel; while a tour runs, a fixed bottom dock shows the stop, title (tap for the purpose), "Try:", the play-to or away status, Back and Next, and Leave. The desktop GuidePanel is unchanged. The spotlight scrolls the page once per stop on phones.
- **Pick a fan.** A vertical list (avatar, name, summary, Watching or Select, Edit for custom fans, Create your own).

### Three information layers (all widths)

1. **Glance** (the card): a short title (the player, matchup or topic, initials dropped), one current line, one history line that keeps its figure, depth-dependent figures and the evidence source ("Past record · 95 balls in 16 matches · IPL, …").
2. **Understand** ("Why it matters"): the full headline where the glance shortened it, the AI or plain takeaway (labelled), why this fan sees it, and the limitations. The card is frozen while open; "Updated since you opened it · Show latest" offers the newer revision. A rewind closes it.
3. **Analyse** ("Full analysis"): the existing InsightDetail screen with every figure, the full explanation and the evidence, plus the complete past-record scope under the headline (competition, venue and "matches completed before" the replay date), which the glance source line omits.

Glance text is derived from the structured, deterministic headline: parenthetical notes with words are dropped, numeric ones kept, and the sentence is cut at clause boundaries only. Words are never changed and no AI text is generated for it.

### Quantity and depth

- One primary insight by default; supporting insights fold under "More insights (N)"; earlier insights and background context fold too. When nothing ranks for the fan the card says so: "Nothing stands out for you right now. Enjoy the match…". Ranking is unchanged.
- Depth sets density only: Simple shows one clause and no figures, Balanced two clauses and one figure, Advanced three clauses and two figures. Alerts stay a separate preference.

### Notifications and catch-up

- Banners show the first clause of the title ("Wicket: PD Salt 4 (2)") with the score in the detail line; the full title stays in the notification centre and the element's title. One banner at a time; a burst shows "+N". Pinned and frozen behaviour is unchanged.
- The catch-up already opens concise (D-055) with Full catch-up on demand; M9.4 keeps its calculations and adds no AI summary.

### Owner refinement (D-067)

The owner reviewed the M9.4 screenshots and recording. This cycle replaced or refined parts of the M9.4 design above. Where they differ, this subsection takes precedence.

- **Match first on phones.** A single app header ("Aarav's CreaseIQ · Switch fan") replaces the fan card on phones. It opens a "Whose app?" sheet with the fan list, that fan's preferences and "Create your own fan". The score is the first substantial content under the controls. The remote and the app scroll together and stop being sticky after the app, so neither stays pinned over the showcase content below. The alert banner sits above the score and does not cover it.
- **Glance wording is type-aware** (`features/f5_feed/glance.ts`). It replaces the clause cutting described above. Each card type builds its own complete sentences from the card's structured values:
  - matchup;
  - batting phase, entry, current innings and role;
  - bowling phase, spell, opening over and defending a target;
  - checkpoint;
  - first-innings outlook;
  - chase and final over;
  - target.

  Scope travels with the number, for example "in the IPL at this venue" or "in the IPL since 2023". Past outcomes read as past results, never as a forecast. Any other card type shows its complete first sentence. The source line is "Past record · N unit in M matches". For this, the backend feed sends evidence values at every depth (D-067); before, it sent them at Advanced only.
- **Layers.**
  - The glance shows the title, the current line, the takeaway, the depth-dependent extra sentences and the source.
  - "Why it matters" shows the rest of the record, the AI or plain takeaway (with AI observations folded), why this fan sees it, and the limitations. The "In full" repetition is gone.
  - "Full analysis" is unchanged, including the "matches completed before" cutoff.
- **Depth.** Simple shows the takeaway only. Balanced adds one supporting fact. Advanced adds two, plus the record and evidence on demand. Alerts remain a separate preference.
- **Alerts.** Titles drop only bracketed notes that contain words and a trailing score ("Wicket: D Padikkal 37 (22)"). Player, event and milestone wording stay. The phone strip and banner have about 40 px targets.
- **Two fans on phones.** Each column shows the fan's own top insight: title, takeaway, and "Why for {fan}" with the ranking reason. Below 360 px a one-line pair summary is added. The walkthrough rings the fan's insight on the comparison and uses mobile wording ("both fans", "two columns").
- **Catch-up.** When the AI's "what matters now" only restates the runs and balls that the chase box shows, the initial view points to Full catch-up instead of repeating them. The AI text itself is not edited.
