// Cricket presentation rules shared by the fan companion and the evaluator workspace (M7–M8). Display only: every
// value comes from the backend. Legal balls drive over notation, so a wide or no-ball never advances the ball count
// and a staged player confirmation is never shown as a delivery.

import type { DeliveryView, ReplayState } from "@/lib/api";

export const human = (s: string) => s.replaceAll("_", " ").replaceAll(".", " · ");

/** Glance name (M9.4): leading initials dropped, so "V Kohli" reads "Kohli", "AB de Villiers" "de Villiers"; a name
 * without initials ("Yash Dayal") is unchanged. Full names stay in every detail view. */
export function shortName(name: string): string {
  const words = name.trim().split(/\s+/);
  const first = words.findIndex((w) => !/^[A-Z]{1,3}$/.test(w));
  return first > 0 ? words.slice(first).join(" ") : name;
}

/** "V Kohli v JJ Bumrah" reads "Kohli v Bumrah". */
export const shortSubject = (subject: string) => subject.split(" v ").map(shortName).join(" v ");

/** Alert title for the banner (M9.4): the event as the backend wrote it, minus notes in brackets that hold only words
 * ("(on strike)") and a trailing score ("…, 95/2"), which the banner shows on its own line. Player, event type, milestone
 * and target always stay; the full title stays in the notification centre. */
export function alertTitle(title: string): string {
  let s = title.trim();
  for (let prev = ""; prev !== s;) { prev = s; s = s.replace(/\s*\(([^()]*)\)/g, (m, inner: string) => (/[A-Za-z]/.test(inner) ? "" : m)); }
  return s.replace(/,\s*\d+\/\d+\.?$/, "");
}

/** "13.4" from legal balls (6 balls per over unless stated). */
export function overs(legalBalls: number, bpo = 6): string {
  return `${Math.floor(legalBalls / bpo)}${legalBalls % bpo ? `.${legalBalls % bpo}` : ""}`;
}

/** Ball label for one delivery: over.ball for legal balls; extras keep the previous legal count. */
export function ballLabel(d: DeliveryView, bpo = 6): string {
  const lb = d.after.legal_balls;
  if (d.legal) return `${Math.floor((lb - 1) / bpo)}.${((lb - 1) % bpo) + 1}`;
  return `${overs(lb, bpo)}+`;
}

/** Short outcome mark of a delivery for the ball strip: W, 4, 6, runs, or extras such as 1wd / 1nb. */
export function ballMark(d: DeliveryView): { text: string; tone: "wicket" | "boundary" | "extra" | "dot" | "run" } {
  if (d.wickets.some((w) => w.is_batter_dismissal)) return { text: "W", tone: "wicket" };
  if (d.extras.wides) return { text: `${d.runs_total}wd`, tone: "extra" };
  if (d.extras.noballs) return { text: `${d.runs_total}nb`, tone: "extra" };
  if (d.boundary) return { text: String(d.boundary), tone: "boundary" };
  if (d.runs_total === 0) return { text: "•", tone: "dot" };
  return { text: `${d.runs_total}${d.extras.byes ? "b" : d.extras.legbyes ? "lb" : ""}`, tone: "run" };
}

/** Plain description of the replay event at the cursor (evaluator controls). `short` drops initials (phone remote). */
export function eventText(s: ReplayState, short = false): string {
  const e = s.event;
  if (e.kind === "start") return "Before the first ball";
  if (e.kind === "innings_start") return `Innings ${e.innings} begins`;
  if (e.kind === "innings_end") return `Innings ${e.innings} ends`;
  if (e.kind === "end") return "Match complete";
  if (e.kind === "stage") return "Player confirmation (no ball bowled)";
  const d = s.last_delivery;
  if (!d) return "Delivery";
  const n = (x: string) => (short ? shortName(x) : x);
  return `${ballLabel(d)} · ${n(d.bowler.name)} to ${n(d.batter.name)}${d.legal ? "" : short ? " (extra)" : " (extra, not a legal ball)"}`;
}

/** Batting figures "34 (22)" / bowling "2/23 (3.4 ov)" from the feed's tracked-player lines. */
export function figureLine(x: Record<string, number | boolean | string>): string {
  if (x.kind === "batting") return `${x.runs}${x.out ? "" : "*"} (${x.balls})`;
  if (x.kind === "bowling") return `${x.wickets}/${x.runs} (${overs(Number(x.legal_balls))} ov)`;
  return Object.entries(x).map(([k, v]) => `${human(k)} ${String(v)}`).join(", ");
}

export const fixed = (v: number | null | undefined, digits = 2) => (v === null || v === undefined ? "—" : v.toFixed(digits));
