// Glance wording for one insight card (M9.4 owner refinement). Entry point: glance(card, depth).
//
// A card's headline is a complete analytical sentence written for the record ("JJ Bumrah starts spell 1 at over 4
// (early phase (overs 1-6)). Historical early-phase record: economy 6.38, 11 credited wickets (strike rate 31.6), …").
// The glance says the same thing the way a fan reads it: one current line, one complete takeaway built from the
// card's structured evidence values and live facts, and a few further sentences for higher depth. Rules:
//   - every number comes from the card (evidence values, live facts, or a number the deterministic headline states);
//     nothing is computed except percentage formatting and "above/below/level with" from two given numbers
//   - the scope travels with the number ("in the IPL at this venue", "in the IPL since 2023")
//   - historical outcomes are described as past results, never as a forecast
//   - a card type without a builder, or whose evidence was withheld, falls back to its complete first sentence
// The full headline, every figure, the AI explanation, limitations and evidence stay in the detail views.

import type { Depth, FeedCard, FeedEvidenceRef } from "@/lib/api";
import { human, shortName, shortSubject } from "@/shared/cricket";

export type Glance = {
  title: string;
  now: string | null;      // the current-match situation, when the card has one
  take: string;            // the one complete takeaway
  more: string[];          // further sentences, most useful first; depth shows some on the card, the rest in "Why it matters"
  source: string | null;   // "Past record · N <unit> in M matches"
};

/** How many of `more` show on the card: Simple keeps one takeaway; Balanced adds the key figure; Advanced adds two. */
export const MORE_ON_CARD: Record<Depth, number> = { simple: 0, balanced: 1, advanced: 2 };

type Values = Record<string, number | null>;

const sentences = (t: string) => t.split(/(?<=[.!?])\s+(?=[A-Z])/).filter(Boolean);
const cap = (t: string) => t.charAt(0).toUpperCase() + t.slice(1);
const pct = (v: number | null | undefined) => `${Number((v ?? 0).toFixed(1))}%`;
const times = (n: number) => (n === 1 ? "once" : n === 2 ? "twice" : `${n} times`);
const plural = (n: number, one: string, many = `${one}s`) => `${n} ${n === 1 ? one : many}`;

/** Drops parenthetical notes that hold words ("(early phase (overs 1-6))"); numbers in brackets stay. */
function clean(sentence: string): string {
  let s = sentence.trim();
  for (let prev = ""; prev !== s;) { prev = s; s = s.replace(/\s*\(([^()]*)\)/g, (m, inner: string) => (/[A-Za-z]/.test(inner) ? "" : m)); }
  return s;
}

/** "IPL, at this venue, matches completed before 2025-04-07" reads "in the IPL at this venue". */
export function where(scope: string | null | undefined): string {
  const parts = (scope ?? "").split(", ").filter((p) => p && !p.startsWith("matches completed before"));
  if (!parts.length) return "in the past record";
  const comp = parts[0];
  const name = comp === "IPL" ? "the IPL" : comp === "IPL + T20I" ? "IPL and T20I matches" : comp === "T20I" ? "men's T20Is" : comp === "ODI" ? "men's ODIs" : comp;
  const since = parts.map((p) => /(\d{4}) onwards/.exec(p)?.[1]).find(Boolean);
  return `in ${name}${parts.includes("at this venue") ? " at this venue" : ""}${since ? ` since ${since}` : ""}`;
}

const fact = (c: FeedCard, label: string | RegExp) => c.facts.find((f) => (typeof label === "string" ? f.label === label : label.test(f.label)));
const factValue = (c: FeedCard, label: string | RegExp) => fact(c, label)?.value ?? null;
const usable = (e: FeedEvidenceRef | undefined): e is FeedEvidenceRef & { values: Values } => !!e && e.observations > 0 && !!e.values;
const primary = (c: FeedCard) => c.evidence.find((e) => e.role === "primary" && usable(e)) as (FeedEvidenceRef & { values: Values }) | undefined;
const other = (c: FeedCard, test: (e: FeedEvidenceRef) => boolean) => c.evidence.find((e) => e.role !== "primary" && usable(e) && test(e)) as (FeedEvidenceRef & { values: Values }) | undefined;
const phaseOf = (c: FeedCard) => /\b(early|middle|death)[ -]phase/.exec(c.headline)?.[1] ?? null;
const headlineNumber = (c: FeedCard, re: RegExp) => { const m = re.exec(c.headline); return m ? m.slice(1) : null; };
const person = (c: FeedCard) => shortName(c.subject);

type Built = Omit<Glance, "source"> | null;

// ---- builders by card type ---------------------------------------------------------------------------------------
function matchup(c: FeedCard): Built {
  const e = primary(c);
  const [bat, bowl] = c.subject.split(" v ").map(shortName);
  if (!e || !bat || !bowl) return null;
  const v = e.values;
  const balls = Number(factValue(c, "This match: balls") ?? 0);
  const out = Number(factValue(c, "This match: dismissals") ?? 0);
  const now = balls > 0
    ? `Today ${bat} has ${factValue(c, "This match: runs")} off ${plural(balls, "ball")} from ${bowl}${out ? `, and has been dismissed by ${bowl}` : ""}.`
    : `${bat} has not faced ${bowl} yet in this match.`;
  const dis = Number(v.dismissals ?? 0);
  const take = `${cap(where(e.scope))}, ${bat} has ${v.runs} runs off ${v.balls_faced} balls from ${bowl}, and ${bowl} has ${dis ? `dismissed ${bat} ${times(dis)}` : `never dismissed ${bat}`}.`;
  const more = [`Strike rate ${v.strike_rate}, with ${pct(v.dot_pct)} dot balls.`,
    `${plural(Number(v.fours ?? 0), "four")} and ${plural(Number(v.sixes ?? 0), "six", "sixes")}${dis ? `; a dismissal every ${v.balls_per_dismissal} balls` : ""}.`];
  return { title: `${bat} v ${bowl}`, now, take, more };
}

function battingPhase(c: FeedCard): Built {
  const e = primary(c), phase = phaseOf(c);
  if (!e || !phase) return null;
  const v = e.values, p = person(c);
  const innings = factValue(c, "This innings");
  const take = `${cap(where(e.scope))}, ${p} has a strike rate of ${v.strike_rate} in the ${phase} phase${v.average !== null ? `, averaging ${v.average}` : ""}.`;
  const more = [`${v.runs} runs off ${v.balls_faced} balls, out ${times(Number(v.dismissals ?? 0))}.`,
    `Dot balls ${pct(v.dot_pct)}, boundaries ${pct(v.boundary_pct)} of balls.`];
  return { title: `${p} in the ${phase} phase`, now: innings !== null ? `This innings: ${innings}.` : null, take, more };
}

/** Phase bowling record (spell starts and phase cards). */
function bowlingPhase(c: FeedCard): Built {
  const e = primary(c), phase = phaseOf(c);
  if (!e || !phase || e.metric_id !== "bowling.phase") return null;
  const v = e.values, p = person(c);
  const today = factValue(c, "Figures so far");
  const spell = factValue(c, "Spell");
  const bench = other(c, (x) => x.metric_id === "phase.benchmark" && x.analysis.toLowerCase().includes(phase));
  const take = `${cap(where(e.scope))}, ${p} has conceded ${v.economy} runs an over in the ${phase} phase, with ${plural(Number(v.wickets ?? 0), "wicket")} in ${v.legal_balls} balls.`;
  const more = [`${v.wickets ? `A wicket every ${v.strike_rate} balls; ` : ""}${pct(v.dot_pct)} dot balls.`];
  if (bench) more.push(`All bowlers ${where(bench.scope)} concede ${bench.values.economy} an over in this phase.`);
  return { title: spell !== null ? `${p} starts spell ${spell}` : `${p} in the ${phase} phase`, now: today !== null ? `Today: ${String(today).replace(/(^|[^.\d])1 (run|wicket)s(?=\W|$)/g, "$1" + "1 $2")}.` : null, take, more };
}

/** Over-by-over bowling record: the opening over, or defending a target. */
function bowlingOvers(c: FeedCard): Built {
  const e = primary(c);
  if (!e || e.metric_id !== "bowling.over") return null;
  const v = e.values, p = person(c);
  const more: string[] = [];
  if (c.category === "player.bowling.pressure") {
    const phase = phaseOf(c);
    const need = factValue(c, "Runs required"), balls = factValue(c, "Balls remaining");
    const take = `Defending a target${phase ? ` in the ${phase} phase` : ""} ${where(e.scope)}, ${p} has conceded ${v.runs_per_over} runs an over (${plural(Number(v.overs ?? 0), "over")}).`;
    more.push(`A wicket in ${pct(v.wicket_over_pct)} of those overs; ${pct(v.dot_pct)} dot balls.`);
    const all = other(c, (x) => x.metric_id === "bowling.phase");
    if (all && phase) more.push(`In all ${phase}-phase overs ${where(all.scope)}: ${all.values.economy} an over.`);
    return { title: `${p} bowls in the chase`, now: need !== null && balls !== null ? `${need} needed from ${balls} balls.` : null, take, more };
  }
  const over = factValue(c, "Over");
  if (over === null) return null;
  const take = `In over ${over} ${where(e.scope)}, ${p} has conceded ${v.runs_per_over} runs an over and taken a wicket in ${pct(v.wicket_over_pct)} of ${plural(Number(v.overs ?? 0), "over")}.`;
  const bench = other(c, (x) => x.role === "benchmark" && x.metric_id === "bowling.over");
  if (bench) more.push(`All bowlers in over ${over} ${where(bench.scope)}: ${bench.values.runs_per_over} runs an over.`);
  more.push(`${pct(v.dot_pct)} dot balls.`);
  return { title: Number(over) === 1 ? `${p} opens the bowling` : `${p} bowls over ${over}`, now: null, take, more };
}

function battingEntry(c: FeedCard): Built {
  const e = primary(c);
  const pos = factValue(c, "Batting position");
  if (!e || pos === null) return null;
  const v = e.values, p = person(c);
  const band = /position (\d+)±(\d+)/.exec(`${e.selected_label ?? ""} ${c.headline}`);
  const at = band ? `at positions ${Math.max(1, Number(band[1]) - Number(band[2]))}–${Number(band[1]) + Number(band[2])}` : `at position ${pos}`;
  const score = factValue(c, "Entry score"), overs = factValue(c, "Entry overs");
  const take = `Batting ${at} ${where(e.scope)}, ${p} averages ${v.average} at a strike rate of ${v.strike_rate} (${plural(Number(v.innings ?? 0), "innings", "innings")}).`;
  const more: string[] = [];
  const median = headlineNumber(c, /median (\d+) runs per innings/);
  if (median) more.push(`Median ${median[0]} runs per innings.`);
  const first = other(c, (x) => x.metric_id === "batting.first_balls");
  if (first?.values.dismissed_within_window_pct !== undefined && first.values.dismissed_within_window_pct !== null) {
    more.push(`Out within the first 10 balls in ${pct(first.values.dismissed_within_window_pct)} of ${plural(Number(first.values.innings ?? 0), "innings", "innings")} ${where(first.scope)}.`);
  }
  const verb = c.headline.includes(" opens at ") ? "opens" : "comes in";
  return { title: `${p} ${verb} at ${pos}`, now: score !== null && overs !== null ? `${score} after ${overs} overs.` : null, take, more };
}

function role(c: FeedCard): Built {
  const e = primary(c);
  if (!e || e.metric_id !== "player.batting_usage") return null;
  const v = e.values, p = person(c), n = plural(Number(v.innings ?? 0), "innings", "innings");
  const opened = Number(v.opened_pct ?? 0), top3 = Number(v.top3_pct ?? 0), middle = Number(v.middle_order_pct ?? 0);
  const take = opened >= 50 ? `${p} opened in ${pct(opened)} of ${n} ${where(e.scope)}.`
    : top3 >= 50 ? `${p} batted in the top three in ${pct(top3)} of ${n} ${where(e.scope)}.`
      : `${p} batted in the middle order in ${pct(middle)} of ${n} ${where(e.scope)}.`;
  const more = opened >= 50 && top3 > opened ? [`In the top three in ${pct(top3)}.`] : [];
  return { title: `${p}'s batting role`, now: null, take, more };
}

function battingCurrent(c: FeedCard): Built {
  const runs = factValue(c, "Runs"), balls = factValue(c, "Balls");
  if (runs === null || balls === null) return null;
  const p = person(c);
  const diff = headlineNumber(c, /([+−-]\d+(?:\.\d+)?) runs against the population benchmark/);
  const bench = c.evidence.find((x) => x.metric_id === "phase.benchmark");
  const n = diff ? Number(diff[0].replace("−", "-")) : null;
  const take = n === null
    ? clean(sentences(c.headline)[0] ?? c.headline)
    : `That is ${Math.abs(n)} runs ${n >= 0 ? "more" : "fewer"} than the historical scoring rate of all batters ${where(bench?.scope)} gives for the same balls in these phases.`;
  const more = [`${plural(Number(factValue(c, "Fours") ?? 0), "four")}, ${plural(Number(factValue(c, "Sixes") ?? 0), "six", "sixes")} and ${plural(Number(factValue(c, "Dots") ?? 0), "dot ball")}.`];
  return { title: `${p}: ${runs} off ${balls}`, now: null, take, more };
}

function checkpoint(c: FeedCard): Built {
  const e = primary(c);
  const f = fact(c, /^Score after over \d+$/);
  const median = headlineNumber(c, /median (\d+)/);
  if (!e || !f || !median) return null;
  const over = /(\d+)$/.exec(f.label)?.[1];
  const cur = Number(e.values.current_score), med = Number(median[0]);
  const rel = cur > med ? "above" : cur < med ? "below" : "level with";
  const live = factValue(c, "Live score");
  const take = `That is ${rel} the median of ${med} after ${over} overs for past innings ${where(e.scope)}.`;
  const more = [`${pct(e.values.share_at_or_below_current_pct)} of ${e.values.comparable_innings} past innings were at or below ${cur} at this point.`];
  const same = other(c, (x) => x.metric_id === "team.checkpoint" && /wickets/.test(x.analysis));
  if (same) more.push(`With the same wickets down ${where(same.scope)}: ${pct(same.values.share_at_or_below_current_pct)} of ${same.values.comparable_innings} were at or below.`);
  return { title: `After ${over} overs: ${f.value}`, now: live !== null ? `Now ${live}.` : null, take, more };
}

function outlook(c: FeedCard): Built {
  const e = primary(c);
  const f = fact(c, /^Score after over \d+$/);
  const m = headlineNumber(c, /added a median (\d+) more runs/);
  if (!e || !f || !m) return null;
  const over = /(\d+)$/.exec(f.label)?.[1];
  const range = headlineNumber(c, /(\d+)–(\d+) \(middle half\)/);
  const take = `Comparable past innings ${where(e.scope)} added a median of ${m[0]} more runs from here. A record of past innings, not a prediction.`;
  return { title: `From ${f.value} after ${plural(Number(over), "over")}`, now: null, take, more: range ? [`The middle half added ${range[0]}–${range[1]} more runs.`] : [] };
}

/** Chase states and final overs: past team outcomes from comparable situations. */
function outcomes(c: FeedCard): Built {
  const e = primary(c);
  if (!e || e.values.successes === undefined || e.values.decisive_results === undefined) return null;
  const v = e.values;
  const need = factValue(c, "Runs required"), balls = factValue(c, "Balls remaining");
  if (need === null || balls === null) return null;
  const asAt = headlineNumber(c, /comparison as at ([\d.]+) overs/);
  const words = sentences(c.headline).filter((s) => !/\d/.test(s));   // the deterministic verdict, e.g. "Historically extremely demanding."
  const more = [...words];
  if (Number(v.ties)) more.push(`Plus ${plural(Number(v.ties), "tie")}.`);
  if (c.category === "match.final_over") {
    const take = `Defending sides won ${v.successes} of ${v.decisive_results} comparable final overs ${where(e.scope)} (${pct(v.success_pct)}).`;
    return { title: `Final over: ${need} needed from ${plural(Number(balls), "ball")}`, now: null, take, more };
  }
  const rate = factValue(c, "Required rate"), wk = factValue(c, "Wickets in hand");
  const take = `Chasing sides won ${v.successes} of ${v.decisive_results} comparable chases ${where(e.scope)} (${pct(v.success_pct)})${asAt ? `, compared as at ${asAt[0]} overs` : ""}.`;
  return { title: `Need ${need} from ${plural(Number(balls), "ball")}`, now: rate !== null && wk !== null ? `Required rate ${Number(rate).toFixed(2)}, ${plural(Number(wk), "wicket")} in hand.` : null, take, more };
}

function target(c: FeedCard): Built {
  const e = primary(c);
  const t = factValue(c, "Target");
  if (!e || t === null || e.values.share_at_or_below_score_pct === undefined) return null;
  const median = headlineNumber(c, /median (\d+)/);
  const take = `${pct(e.values.share_at_or_below_score_pct)} of ${e.values.innings} first innings ${where(e.scope)} finished at or below ${e.values.score}.`;
  return { title: `Target ${t}`, now: null, take, more: median ? [`The median first-innings total was ${median[0]}.`] : [] };
}

const BUILDERS: Record<string, (c: FeedCard) => Built> = {
  "player.matchup": matchup,
  "player.batting.phase": battingPhase,
  "player.batting.entry": battingEntry,
  "player.batting.current": battingCurrent,
  "player.role": role,
  "player.bowling.spell": bowlingPhase,
  "player.bowling.phase": bowlingPhase,
  "player.bowling.opening_over": bowlingOvers,
  "player.bowling.pressure": bowlingOvers,
  "match.checkpoint": checkpoint,
  "match.first_innings_outlook": outlook,
  "match.chase": outcomes,
  "match.final_over": outcomes,
  "match.target": target,
};

export const topic = (c: FeedCard) => cap(human(c.category.replace(/^(match|player)\./, "")));

/** Any other card (match progressions, phases, new types): its complete first sentence as the takeaway and the
 * deterministic follow-up as further detail. Never cut inside a sentence. */
function fallback(c: FeedCard): Omit<Glance, "source"> {
  const [first = c.headline, ...rest] = sentences(c.headline).map(clean);
  const title = c.category.startsWith("match.progression.") ? cap(human(c.category.split(".").pop() ?? "")) : c.category.startsWith("match.") ? topic(c) : shortSubject(c.subject);
  const lead = first.replace(new RegExp(`^${c.subject.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")}\\s*[:—]\\s*`), "");
  return { title, now: null, take: cap(lead), more: [...rest, ...(c.takeaway ? [clean(c.takeaway)] : [])] };
}

export function glance(c: FeedCard): Glance {
  const built = BUILDERS[c.category]?.(c) ?? fallback(c);
  const e = primary(c);
  const unit = e?.observation_unit ?? "observations";
  const source = e ? `Past record · ${e.observations} ${unit}${unit === "matches" ? "" : ` in ${e.distinct_matches} matches`}` : null;
  return { ...built, more: built.more.filter(Boolean), source };
}
