// M9.4 glance rules (shared/cricket.ts alertTitle, features/f5_feed/glance.ts): type-aware wording built from a card's
// structured values, complete sentences, scope kept with the number, and a whole-sentence fallback for any other
// card type. Pure functions over fixtures trimmed from real replay payloads: no browser or server needed.
import { expect, test } from "@playwright/test";
import type { FeedCard, FeedEvidenceRef } from "../src/lib/api";
import { glance, MORE_ON_CARD, where } from "../src/features/f5_feed/glance";
import { alertTitle, shortName, shortSubject } from "../src/shared/cricket";

const ev = (e: Partial<FeedEvidenceRef>): FeedEvidenceRef => ({
  evidence_id: "ev", metric_id: "m", analysis: "a", role: "primary", status: "selected", tier: "standard", selected_label: null,
  scope: "IPL, matches completed before 2025-04-07", observations: 0, observation_unit: null, distinct_matches: 0, recovery: null, ...e,
});
const card = (c: Partial<FeedCard>): FeedCard => ({ takeaway: null, facts: [], evidence: [], ...c } as FeedCard);

const matchup = card({
  category: "player.matchup", subject: "V Kohli v DL Chahar",
  headline: "V Kohli v DL Chahar: 70 runs off 52 balls, 1 dismissals, strike rate 134.62, dot balls 36.5%, 11 fours and 0 sixes.",
  facts: [{ label: "This match: balls", value: 3, kind: "live" }, { label: "This match: runs", value: 2, kind: "live" }, { label: "This match: dismissals", value: 0, kind: "live" }],
  evidence: [ev({ metric_id: "matchup", observations: 52, observation_unit: "balls", distinct_matches: 9,
    values: { runs: 70, balls_faced: 52, dismissals: 1, strike_rate: 134.62, balls_per_dismissal: 52, dot_pct: 36.5, fours: 11, sixes: 0 } })],
});

const checkpoint = card({
  category: "match.checkpoint", subject: "Innings 1 scoring",
  headline: "After 3 overs: 33/1. In 119 innings that reached over 3, median 19 (middle half 14–25, p10–p90 11–30); 94.1% were at or below 33.",
  facts: [{ label: "Score after over 3", value: "33/1", kind: "live" }, { label: "Live score", value: "34/1 (3.1 ov)", kind: "live" }],
  evidence: [
    ev({ metric_id: "team.checkpoint", analysis: "Score at this checkpoint", scope: "IPL, at this venue, matches completed before 2025-04-07",
      observations: 119, observation_unit: "innings", distinct_matches: 119, values: { comparable_innings: 119, current_score: 33, share_at_or_below_current_pct: 94.1 } }),
    ev({ metric_id: "team.checkpoint", analysis: "Score at this checkpoint, comparable wickets", role: "supporting", scope: "IPL, IPL 2023 onwards, matches completed before 2025-04-07",
      observations: 155, observation_unit: "innings", distinct_matches: 155, values: { comparable_innings: 155, current_score: 33, share_at_or_below_current_pct: 88.4 } }),
  ],
});

test("alert titles keep player, event and figures; only worded notes and a trailing score go", () => {
  expect(alertTitle("Wicket: D Padikkal 37 (22), 95/2")).toBe("Wicket: D Padikkal 37 (22)");
  expect(alertTitle("V Kohli comes to the crease (non-striker), batting at 2.")).toBe("V Kohli comes to the crease, batting at 2.");
  expect(alertTitle("Innings 2: Mumbai Indians batting, target 222.")).toBe("Innings 2: Mumbai Indians batting, target 222.");
  expect(alertTitle("JJ Bumrah starts spell 1 at over 4 (early phase (overs 1-6)).")).toBe("JJ Bumrah starts spell 1 at over 4.");
});

test("glance names drop initials only", () => {
  expect(shortName("V Kohli")).toBe("Kohli");
  expect(shortName("AB de Villiers")).toBe("de Villiers");
  expect(shortName("Yash Dayal")).toBe("Yash Dayal");
  expect(shortSubject("V Kohli v JJ Bumrah")).toBe("Kohli v Bumrah");
});

test("scope reads as words and keeps venue and era", () => {
  expect(where("IPL, at this venue, matches completed before 2025-04-07")).toBe("in the IPL at this venue");
  expect(where("IPL, IPL 2023 onwards, matches completed before 2025-04-07")).toBe("in the IPL since 2023");
});

test("matchup glance is built from evidence values, with today's figures and the sample", () => {
  const g = glance(matchup);
  expect(g.title).toBe("Kohli v Chahar");
  expect(g.now).toBe("Today Kohli has 2 off 3 balls from Chahar.");
  expect(g.take).toBe("In the IPL, Kohli has 70 runs off 52 balls from Chahar, and Chahar has dismissed Kohli once.");
  expect(g.more[0]).toBe("Strike rate 134.62, with 36.5% dot balls.");
  expect(g.source).toBe("Past record · 52 balls in 9 matches");
});

test("checkpoint glance compares with the median and never cuts mid-sentence", () => {
  const g = glance(checkpoint);
  expect(g.title).toBe("After 3 overs: 33/1");
  expect(g.now).toBe("Now 34/1 (3.1 ov).");
  expect(g.take).toBe("That is above the median of 19 after 3 overs for past innings in the IPL at this venue.");
  expect(g.more).toEqual([
    "94.1% of 119 past innings were at or below 33 at this point.",
    "With the same wickets down in the IPL since 2023: 88.4% of 155 were at or below.",
  ]);
});

test("a card without values or a builder falls back to its complete first sentence", () => {
  const partnership = glance(card({ category: "match.progression.partnership", subject: "Match progression",
    headline: "Partnership of 76 off 39 balls for wicket 2 (D Padikkal, V Kohli).", takeaway: "Contributions: D Padikkal 34, V Kohli 41." }));
  expect(partnership).toEqual({ title: "Partnership", now: null, take: "Partnership of 76 off 39 balls for wicket 2.",
    more: ["Contributions: D Padikkal 34, V Kohli 41."], source: null });
  // evidence withheld (no values): the matchup builder steps aside rather than inventing figures
  const bare = glance({ ...matchup, evidence: [{ ...matchup.evidence[0], values: null }] });
  expect(bare.title).toBe("Kohli v Chahar");
  expect(bare.take).toBe("70 runs off 52 balls, 1 dismissals, strike rate 134.62, dot balls 36.5%, 11 fours and 0 sixes.");
});

test("depth changes how much of the record shows on the card", () => {
  expect([MORE_ON_CARD.simple, MORE_ON_CARD.balanced, MORE_ON_CARD.advanced]).toEqual([0, 1, 2]);
});

test("a spell's live figures read in the singular for one run or wicket", () => {
  const spell = card({ category: "player.bowling.spell", subject: "JJ Bumrah",
    headline: "JJ Bumrah starts spell 1 at over 4 (early phase (overs 1-6)). Historical early-phase record: economy 6.38.",
    facts: [{ label: "Figures so far", value: "0.1 overs, 1 runs, 0 wickets", kind: "live" }, { label: "Spell", value: 1, kind: "live" }],
    evidence: [ev({ metric_id: "bowling.phase", scope: "IPL, at this venue, matches completed before 2025-04-07", observations: 348, observation_unit: "legal balls", distinct_matches: 41,
      values: { economy: 6.38, wickets: 11, legal_balls: 348, strike_rate: 31.6, dot_pct: 56 } })],
  });
  const g = glance(spell);
  expect(g.title).toBe("Bumrah starts spell 1");
  expect(g.now).toBe("Today: 0.1 overs, 1 run, 0 wickets.");
  expect(g.take).toBe("In the IPL at this venue, Bumrah has conceded 6.38 runs an over in the early phase, with 11 wickets in 348 balls.");
  expect(g.more[0]).toBe("A wicket every 31.6 balls; 56% dot balls.");
});

test("an opener's entry says opens, with the position band from the evidence", () => {
  const g = glance(card({ category: "player.batting.entry", subject: "PD Salt",
    headline: "PD Salt opens at 1, 0/0 after 0.0 overs (early phase (overs 1-6)). Historically (IPL 2023 onwards, position 1±1): average 36.05, strike rate 176.28, median 30 runs per innings.",
    facts: [{ label: "Batting position", value: 1, kind: "live" }, { label: "Entry score", value: "0/0", kind: "live" }, { label: "Entry overs", value: "0.0", kind: "live" }],
    evidence: [ev({ metric_id: "batting.entry", selected_label: "IPL 2023 onwards, position 1±1", scope: "IPL, IPL 2023 onwards, matches completed before 2025-04-07",
      observations: 21, observation_unit: "innings", distinct_matches: 21, values: { innings: 21, average: 36.05, strike_rate: 176.28 } })],
  }));
  expect(g.title).toBe("Salt opens at 1");
  expect(g.take).toBe("Batting at positions 1–2 in the IPL since 2023, Salt averages 36.05 at a strike rate of 176.28 (21 innings).");
  expect(g.more[0]).toBe("Median 30 runs per innings.");
});
