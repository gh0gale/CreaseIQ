"use client";

// Walkthrough (M7–M8 guided demo, rebuilt in M7–M8-R2 as a full feature tour). Each stop fixes only WHERE to look:
// match, replay position, fan(s), view, which app tab is open and which app element is spotlighted. Everything shown
// (scores, insights, ranking, evidence, alerts, AI text) is produced live at that position; the cursor never reveals
// anything beyond it. Stops with `play` start the replay themselves and pause at the end position, so alerts come from
// the actual events as the replay passes them (a direct jump deliberately raises no alerts for the skipped interval).
// The evaluator keeps full control throughout: pause, step, switch tabs or leave the tour at any time.
// Positions come from the recorded events of IPL 1473458 (RCB v MI): Kohli walks out to open at event 2 (Salt is out at
// event 5), Bumrah's first over from 40 (Kohli v Bumrah), Kohli's 45 at 103 and 50 at 107, Mumbai's chase from 379,
// the result at 511.
// Spotlight targets are semantic: "name#ref" rings the element with data-tour="name" whose data-ref contains ref (a
// notification id, candidate id or player id), so a step never rings whichever card happens to sit in that place.
// Below 640 px (M9.4) the current stop docks at the bottom of the screen (GuideDock): stop, title, what to try and Back /
// Next, with the stop's story one tap away, so the app keeps the screen. The dock height is published as --dock-h so the
// app's tab bar and the page end sit above it. GuideStart folds its step list and scenarios on every size.

import { ArrowLeft, ArrowRight, ChevronDown, LogOut, Moon, Play, RotateCcw, Sun } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { type History, historyKey, usePersonas } from "@/features/f1_tracking/personas";
import { showNewInsight } from "@/features/f5_feed/for-you";
import { type Mode, type Tour, useWorkspace } from "./store";

const GUIDE_MATCH = "1473458";
const AUTOPLAY_DELAY_MS = 900;
const AWAY_SPEED_MS = 200;   // 5×: the absence plays on quickly
const PLAY_SPEED_MS = 1000;  // 1×: alert stops play at normal pace
/** How long a stop waits for its content after the replay reaches the stop's moment before offering a retry. */
const READY_LIMIT_MS = 45_000;
/** Pace of a stop that plays by itself; the visitor's own speed setting is kept for free play. */
export const stopSpeed = (c: { absence?: unknown }) => (c.absence ? AWAY_SPEED_MS : PLAY_SPEED_MS);

// What the visitor was doing before a tour started: fans, view, match and cursor, and their own alert/catch-up history
// for the tour's fans on the tour match (the tour resets those). Leaving on purpose puts all of it back.
let before: { active: string; compare: string; mode: Mode; matchId: string; position: number; history: Record<string, History | undefined> } | null = null;

type Checkpoint = {
  part: number; chapter: string; title: string; purpose: string; look: string; position: number; mode: Mode; active: string; compare?: string;
  spot?: string; tab?: "home" | "matches" | "following" | "profile";
  play?: { to: number; label: string; done: string }; absence?: { from: number; to: number }; behind?: boolean;
  /** When the play-to target is reached: press the fan's own "New insight" control (the normal interaction) if the
   * feed offers a newer top insight, then ring this target. */
  reveal?: { spot: string };
  /** Wording and target for screens below 768 px, where the two-phone views are the compact comparison (M9.4). */
  narrow?: { look?: string; done?: string; spot?: string };
};

const narrowScreen = () => typeof window !== "undefined" && window.matchMedia("(max-width: 767px)").matches;
/** The stop as this screen shows it: below 768 px the comparison views have no phones, so the stop says "both fans"
 * and rings what the compact comparison actually shows. */
function shown(c: Checkpoint): Checkpoint {
  if (!c.narrow || !narrowScreen()) return c;
  return { ...c, look: c.narrow.look ?? c.look, spot: c.narrow.spot ?? c.spot, play: c.play && { ...c.play, done: c.narrow.done ?? c.play.done } };
}

/** The walkthrough is one story told in four parts: one fan's match, why it differs from a score app, a second fan with
 * different needs, and full time. Each part opens with a sentence that links it to the one before. */
export const PARTS = ["", "Following a match", "Why it is different", "Different fans", "Full time"];
const VIEW: Record<Mode, string> = { single: "one phone", compare: "two phones", traditional: "score app vs CreaseIQ", stream: "simulated stream" };
// Kohli (Cricsheet ba607b88) and Bumrah (462411b3), Aarav's two follows.
const KOHLI = "ba607b88", BUMRAH = "462411b3";
const KOHLI_ARRIVES = `banner#batter_arrival:${KOHLI}|bell`;
const MATCHUP = `row-matchup#${KOHLI}`;

export const CHECKPOINTS: Checkpoint[] = [
  { part: 1, chapter: "On the stream", title: "A simulated live stream", position: 0, mode: "stream", active: "aarav",
    purpose: "In a streaming app, CreaseIQ's alerts and top insight would sit over the video. Here it runs on a match replay for Aarav, who follows Kohli and Bumrah.",
    look: "Score bar, alert and insight are real at this ball; the ground is an illustration. Next: the same app on Aarav's phone." },
  { part: 1, chapter: "Meet Aarav", title: "Meet Aarav", position: 0, mode: "single", active: "aarav", spot: "score",
    purpose: "The same intelligence on Aarav's phone. He follows Kohli and Bumrah and likes detail; we follow one recorded IPL match, RCB v MI. The score card always sits at the top.",
    look: "Tap Match details on the card for run rates, partnership and runs per over." },
  { part: 1, chapter: "Alerts", title: "Alerts as they happen", position: 0, mode: "single", active: "aarav", spot: KOHLI_ARRIVES,
    play: { to: 3, label: "Play the first ball", done: "Done. Tap the alert, or the bell, to see why it was sent." },
    purpose: "The match starts. Kohli walks out to open the batting, and because Aarav follows him, an alert drops in at the top of his phone.",
    look: "Tap the alert, or the bell, to see each alert and why it was sent." },
  { part: 1, chapter: "Insight", title: "One insight that stays put", position: 40, mode: "single", active: "aarav", spot: `insight#${BUMRAH}`,
    purpose: "A few overs later Bumrah, the other player Aarav follows, comes on to bowl. Below the score, Aarav gets one insight: what is happening now, the history behind it and what it means for him.",
    look: "Step a few balls with the controls: the score updates every ball, the top insight does not jump around." },
  { part: 1, chapter: "Evidence", title: "Every figure, with its evidence", position: 40, mode: "single", active: "aarav", spot: "details",
    purpose: "Nothing is shown without its source. The same insight opens into every figure, the reasons it was chosen for Aarav and the matches behind it.",
    look: "Tap Details: see the sample size, the comparison used and the source matches." },
  { part: 1, chapter: "More for you", title: "More for you", position: 40, mode: "single", active: "aarav", spot: `${MATCHUP}|more`,
    purpose: "Under the top insight: shorter insights ranked for Aarav. The first is Kohli against Bumrah, their record from past IPL matches.",
    look: "Open the Kohli v Bumrah row for every figure and the source matches." },
  { part: 1, chapter: "Milestone", title: "An alert that matters", position: 100, mode: "single", active: "aarav", spot: "banner#batting_milestone|banner|bell",
    play: { to: 108, label: "Play to Kohli's fifty", done: "Done. Two alerts arrived: Kohli on 45, then his fifty." },
    purpose: "Back to Kohli, now on 44. Aarav chose detailed alerts, so his milestones interrupt him.",
    look: "Watch two alerts arrive, at 45 and at 50. A newer insight is offered as New insight, never forced." },
  { part: 1, chapter: "Following", title: "Players you follow", position: 108, mode: "single", active: "aarav", tab: "following", spot: "tab-following",
    purpose: "The Following tab tracks Kohli and Bumrah through this match, live.",
    look: "See Kohli's innings and Bumrah's spell so far; tap a player for detail." },

  { part: 2, chapter: "Score app", title: "Score app vs CreaseIQ", position: 108, mode: "traditional", active: "aarav",
    purpose: "Same moment, Kohli's fifty, in a conventional score app and in Aarav's CreaseIQ. Both show the facts; only one says what they mean for this fan.",
    look: "Compare the two phones: score and balls on the left; Aarav's alert, insight and evidence on the right.",
    narrow: { look: "Compare the two columns: the score app's score and balls on the left; Aarav's alert and top insight on the right." } },

  { part: 3, chapter: "Two fans", title: "Same match, different fans", position: 100, mode: "compare", active: "aarav", compare: "rajesh",
    play: { to: 108, label: "Play to Kohli's fifty", done: "Done. Same score on both phones; Aarav's top insight is Kohli's innings, Rajesh's is the team's position." },
    reveal: { spot: "insight" },
    purpose: "Now meet Rajesh, a busy Mumbai supporter who wants few alerts. Same balls, same facts, side by side with Aarav.",
    look: "Aarav is alerted to Kohli's fifty and his top insight becomes Kohli's innings; Rajesh's phone stays quiet and keeps the team's position.",
    narrow: { done: "Done. Same score for both fans; Aarav's top insight is Kohli's innings, Rajesh's is the team's position.",
      look: "Aarav is alerted to Kohli's fifty and his top insight becomes Kohli's innings; Rajesh gets no alert and keeps the team's position." } },
  { part: 3, chapter: "Catch-up", title: "Step away, come back", position: 379, mode: "single", active: "rajesh", absence: { from: 379, to: 453 },
    purpose: "Mumbai's chase starts and Rajesh puts his phone down. The match plays on without him; his alerts wait.",
    look: "When he comes back, a short catch-up shows how the chase changed and the biggest moment he missed." },
  { part: 3, chapter: "Matches", title: "Find a match", position: 453, mode: "single", active: "rajesh", tab: "matches", spot: "tab-matches",
    purpose: "Rajesh's Matches tab holds the full scorecard, replays recommended for Mumbai fans and featured matches.",
    look: "Pick any recommended replay to watch it as Rajesh." },
  { part: 3, chapter: "Profile", title: "Make it yours", position: 453, mode: "single", active: "rajesh", tab: "profile", spot: "tab-profile",
    purpose: "Every difference so far came from preferences: who a fan follows, how much detail and how often alerts may interrupt. Rajesh sets his here.",
    look: "Change Rajesh's alert level, or create your own fan in the Fans section above." },

  { part: 4, chapter: "Result", title: "The result, and two reports", position: 511, mode: "compare", active: "aarav", compare: "rajesh", spot: "report",
    purpose: "The replay reaches the recorded result. Only now is the post-match report available, and each fan gets his own.",
    look: "Open each report: it is written for that fan's follows and detail level. If an alert covers the button, it clears in a few seconds.",
    narrow: { spot: "open-app", look: "Open each fan's app to read their report: it is written for that fan's follows and detail level." } },
  { part: 4, chapter: "Behind", title: "Behind the intelligence", position: 40, mode: "single", active: "aarav", behind: true,
    purpose: "To see how one answer is made, we go back to Bumrah's first over, when Kohli faces him. The pipeline below shows that ball: the history searched, the evidence, the ranking for Aarav and the AI.",
    look: "Click through the six steps below; move the ball or switch fan and the values change." },
];

/** Quick highlights (about 90 seconds): six of the stops above, reused as they are (same replay positions, real
 * alerts, ranking and evidence), with shorter wording. Only the first changes where it looks: Aarav's own profile. */
const stop = (chapter: string, o: Partial<Checkpoint>): Checkpoint => ({ ...CHECKPOINTS.find((c) => c.chapter === chapter)!, ...o });
export const QUICK: Checkpoint[] = [
  stop("Profile", { chapter: "Preferences", title: "Each fan sets their own", active: "aarav", position: 0,
    purpose: "Aarav follows Kohli and Bumrah, wants advanced detail and detailed alerts. Everything that follows comes from these preferences.",
    look: "Pick or create a fan in the Fans section above." }),
  stop("Alerts", { title: "A real alert", purpose: "The first ball. Kohli walks out to open and Aarav, who follows him, is alerted.", look: "Tap the alert to see why it was sent." }),
  stop("More for you", { chapter: "Matchup", title: "History for this moment", spot: MATCHUP,
    purpose: "Bumrah comes on to bowl at Kohli. Aarav gets their record against each other from past IPL matches, with the sample behind it.",
    look: "Tap the Kohli v Bumrah row for every figure and the source matches." }),
  stop("Two fans", { purpose: "Rajesh, a Mumbai fan, watches the same balls with few alerts. Kohli's fifty alerts Aarav only, and each gets a different top insight.",
    look: "Same score on both phones; Aarav sees Kohli's innings, Rajesh the team's position.",
    narrow: { look: "Same score for both fans; Aarav sees Kohli's innings, Rajesh the team's position.",
      done: "Done. Same score for both fans; Aarav's top insight is Kohli's innings, Rajesh's is the team's position." } }),
  stop("Catch-up", { purpose: "Rajesh puts his phone down during Mumbai's chase. The match plays on.", look: "When he is back, the catch-up shows the score change and the moment he missed." }),
  stop("Behind", { purpose: "Back to Bumrah's first over, to see how Aarav's insight was made: history searched, sample checked, ranked for him, then explained by AI.", look: "Click through the six steps below." }),
];
export const stopsOf = (tour: Tour) => (tour === "quick" ? QUICK : CHECKPOINTS);
/** The stop the guide is on, or null. */
export function currentStop(): Checkpoint | null {
  const ws = useWorkspace.getState();
  return ws.guide === null ? null : stopsOf(ws.tour)[ws.guide] ?? null;
}

export const MORE: { title: string; note: string; matchId: string; position: number; active: string }[] = [
  { title: "Neha follows Jadeja", note: "IPL · RCB v CSK · Jadeja comes in during the chase", matchId: "1473489", position: 322, active: "neha" },
  { title: "T20I: India v England", note: "Chase context and IPL + T20I matchup evidence", matchId: "1512772", position: 300, active: "aarav" },
  { title: "ODI: Australia v India", note: "ODI benchmarks and a Smith v Jadeja matchup", matchId: "1466426", position: 283, active: "aarav" },
];

export function goToCheckpoint(i: number) {
  const ws = useWorkspace.getState();
  const c = stopsOf(ws.tour)[i];
  // Alert, absence and pipeline stops start from a clean history, so the only alerts shown are the ones played through
  // and nothing from a later moment survives a rewind.
  if (c.absence || c.play || c.behind) for (const id of [c.active, c.compare ?? c.active]) usePersonas.getState().resetHistory(id, GUIDE_MATCH);
  ws.setGuide(i);
  ws.setPlaying(false);
  ws.setMatch(GUIDE_MATCH, c.position);
  ws.setPersonas(c.active, c.compare);
  ws.setMode(c.mode);
  ws.setBehind(!!c.behind);
  ws.showTab(c.tab ?? "home");
  ws.setSpot(shown(c).spot ?? null);
  if (c.behind) setTimeout(() => document.getElementById("behind")?.scrollIntoView({ behavior: "smooth" }), 80);
  if (c.absence) usePersonas.getState().leave(c.active, GUIDE_MATCH, c.absence.from);
  const to = c.play?.to ?? c.absence?.to;
  if (to !== undefined) {
    setTimeout(() => { if (useWorkspace.getState().guide === i) useWorkspace.getState().playTo(to, stopSpeed(c)); }, AUTOPLAY_DELAY_MS);
  }
}

export function startGuide(tour: Tour = useWorkspace.getState().tour) {
  const ws = useWorkspace.getState();
  const p = usePersonas.getState();
  if (ws.guide === null) {
    const keys = [...new Set([...CHECKPOINTS, ...QUICK].flatMap((c) => [c.active, c.compare ?? c.active]))].map((id) => historyKey(id, GUIDE_MATCH));
    before = { active: ws.active, compare: ws.compare, mode: ws.mode, matchId: ws.matchId, position: ws.position,
      history: Object.fromEntries(keys.map((k) => [k, p.history[k]])) };
  }
  ws.setTour(tour);
  for (const id of new Set(stopsOf(tour).flatMap((c) => [c.active, c.compare ?? c.active]))) p.resetHistory(id, GUIDE_MATCH);
  goToCheckpoint(0);
}

/** restore: the evaluator chose to leave (Leave, Explore freely), so their own fan and view come back. Pressing Play
 * during a stop also leaves, but keeps what is on screen. */
export function leaveGuide(restore = false) {
  const ws = useWorkspace.getState();
  ws.setGuide(null);
  ws.setSpot(null);
  if (restore && before) {
    const saved = before.history;
    ws.setPlaying(false);
    usePersonas.setState((s) => {
      const history = { ...s.history };
      for (const [k, h] of Object.entries(saved)) { if (h) history[k] = h; else delete history[k]; }
      return { history };
    });
    ws.setMatch(before.matchId, before.position);
    ws.setPersonas(before.active, before.compare);
    ws.setMode(before.mode);
  }
  before = null;
}

/** True once `waiting` has lasted READY_LIMIT_MS (a stop's content has not arrived): the stop then offers a retry
 * instead of a skeleton or a "Done" that is not true. */
function useOverdue(waiting: boolean): boolean {
  const [over, setOver] = useState(false);
  useEffect(() => {
    if (!waiting) return;
    const t = setTimeout(() => setOver(true), READY_LIMIT_MS);
    return () => { clearTimeout(t); setOver(false); };
  }, [waiting]);
  return waiting && over;
}

function Waiting({ text, overdue }: { text: string; overdue: boolean }) {
  if (!overdue) return <p className="flex items-center gap-2 text-[13px] font-medium text-accent" role="status"><span className="live-dot" aria-hidden />{text}</p>;
  return (
    <p className="flex flex-wrap items-center gap-2 text-[13px] font-medium text-danger" role="alert">
      The demo server is taking longer than usual.
      <button className="btn btn-sm" onClick={() => { const g = useWorkspace.getState().guide; if (g !== null) goToCheckpoint(g); }}>Retry this stop</button>
    </p>
  );
}

/** Step away, come back: the stop puts the fan's phone down and plays on by itself at 5×; when the replay reaches the
 * end of the absence the fan comes back, and the stop reports him back only once his catch-up has arrived. */
function AwayStory({ c }: { c: Checkpoint & { absence: { from: number; to: number } } }) {
  const position = useWorkspace((s) => s.position);
  const playing = useWorkspace((s) => s.playing);
  const h = usePersonas((s) => s.history[historyKey(c.active, GUIDE_MATCH)]);
  const label = usePersonas((s) => s.personas[c.active]?.label ?? c.active);
  const away = h?.awayFrom !== null && h?.awayFrom !== undefined && !h.returning;
  const caughtUp = !away && (h?.catchUp?.to_position ?? -1) >= c.absence.to;
  const overdue = useOverdue(position >= c.absence.to && !caughtUp);
  useEffect(() => {
    if (!away || position < c.absence.to) return;
    usePersonas.getState().comeBack(c.active, GUIDE_MATCH);
    useWorkspace.getState().setSpot("summary");
  }, [away, position, c]);
  if (away && playing) return <p className="flex items-center gap-2 text-[13px] font-medium text-accent"><Moon size={14} aria-hidden />{label} is away. The match plays on at 5× without him…</p>;
  if (away && position < c.absence.to) return <button className="btn btn-dark w-full" onClick={() => useWorkspace.getState().playTo(c.absence.to, stopSpeed(c))}><Moon size={14} aria-hidden />Play on while {label} is away</button>;
  if (caughtUp) return <p className="flex items-center gap-2 text-[13px] font-medium text-success"><Sun size={14} aria-hidden />{label} is back. His catch-up is at the top of the phone.</p>;
  if (position >= c.absence.to) return <Waiting text={`${label} is back. Loading his catch-up…`} overdue={overdue} />;
  return null;
}

function PlayTo({ c }: { c: Checkpoint & { play: { to: number; label: string; done: string } } }) {
  const position = useWorkspace((s) => s.position);
  const playing = useWorkspace((s) => s.playing);
  const fed = useWorkspace((s) => s.feeds[c.active]?.position);
  // Every phone of the stop must have its feed for the end position before the stop says "Done".
  const ready = useWorkspace((s) => [c.active, c.compare].every((id) => !id || (s.feeds[id]?.match_id === GUIDE_MATCH && s.feeds[id]?.position === s.position)));
  const overdue = useOverdue(position >= c.play.to && !playing && !ready);
  // Bounded readiness: reveal only once the fan's feed for the end position has arrived (the reveal is the fan's own
  // "New insight" control, so it does nothing when no newer insight is offered).
  useEffect(() => {
    if (!c.reveal || playing || position < c.play.to || fed !== position) return;
    showNewInsight(c.active, GUIDE_MATCH);
    useWorkspace.getState().setSpot(c.reveal.spot);
  }, [c, playing, position, fed]);
  if (position >= c.play.to && ready) return <p className="text-[13px] font-medium text-success">{c.play.done}</p>;
  if (position >= c.play.to && !playing) return <Waiting text={c.compare ? "Loading both fans' insights…" : "Loading the insight…"} overdue={overdue} />;
  if (playing) return <p className="flex items-center gap-2 text-[13px] font-medium text-accent"><span className="live-dot" aria-hidden />Playing the match…</p>;
  return <button className="btn btn-dark w-full" onClick={() => useWorkspace.getState().playTo(c.play.to, stopSpeed(c))}><Play size={14} aria-hidden />{c.play.label}</button>;
}

/** The current stop: what it shows, what to try, Back / Next and progress. */
export function GuidePanel() {
  const step = useWorkspace((s) => s.guide);
  const tour = useWorkspace((s) => s.tour);
  if (step === null) return null;
  const list = stopsOf(tour);
  const c = list[step] && shown(list[step]);
  if (!c) return null;
  const who = [c.active, c.compare].filter((x): x is string => !!x).map((id) => id.charAt(0).toUpperCase() + id.slice(1)).join(" and ");
  return (
    <section className="flex flex-col gap-3 rounded-2xl bg-gradient-to-b from-accent/20 to-panel to-40% p-4" aria-label="Walkthrough">
      <div className="flex items-center justify-between gap-2">
        <p className="tag text-accent">{tour === "quick" ? "Highlights" : `Walkthrough · Part ${c.part}/4: ${PARTS[c.part]}`} · {step + 1}/{list.length}</p>
        <span className="flex gap-0.5">
          <button className="btn btn-sm btn-ghost" onClick={() => startGuide()} aria-label="Restart walkthrough" title="Restart"><RotateCcw size={14} /></button>
          <button className="btn btn-sm btn-ghost" onClick={() => leaveGuide(true)} aria-label="Leave walkthrough" title="Leave and explore freely"><LogOut size={14} /></button>
        </span>
      </div>
      <div className="space-y-1.5">
        <h3 className="display text-[2rem]">{c.title}</h3>
        <p className="text-xs text-muted">Demo set to {who} · {c.mode === "compare" && c.narrow && narrowScreen() ? "both fans side by side" : VIEW[c.mode]}</p>
        <p className="text-[15px] leading-snug">{c.purpose}</p>
        <p className="text-sm leading-snug text-muted"><span className="font-semibold text-fg">Try: </span>{c.look}</p>
      </div>
      {c.play && <PlayTo c={c as Checkpoint & { play: { to: number; label: string; done: string } }} />}
      {c.absence && <AwayStory key={step} c={c as Checkpoint & { absence: { from: number; to: number } }} />}
      <div className="flex gap-2 pt-1">
        <button className="btn flex-1" disabled={step === 0} onClick={() => goToCheckpoint(step - 1)}><ArrowLeft size={14} aria-hidden />Back</button>
        {step < list.length - 1
          ? <button className="btn btn-primary flex-[2]" onClick={() => goToCheckpoint(step + 1)}>Next: {list[step + 1].chapter}<ArrowRight size={14} aria-hidden /></button>
          : <button className="btn btn-primary flex-[2]" onClick={() => leaveGuide(true)}>Explore freely</button>}
      </div>
      <ol className="flex gap-1" aria-label="Walkthrough stops">
        {list.map((x, i) => (
          <li key={x.title} className="flex-1"><button className={`h-1.5 w-full rounded-full ${i === step ? "bg-accent" : i < step ? "bg-accent/40" : "bg-line"}`}
            onClick={() => goToCheckpoint(i)} aria-label={`Stop ${i + 1}: ${x.title}`} title={x.title} aria-current={i === step ? "step" : undefined} /></li>
        ))}
      </ol>
    </section>
  );
}

/** The current stop as a bottom dock on phone-sized screens (M9.4). Collapsed: stop number, title, what to try, the
 * stop's play status and Back / Next. Expanded: the full story of the stop. */
export function GuideDock() {
  const step = useWorkspace((s) => s.guide);
  const tour = useWorkspace((s) => s.tour);
  const [open, setOpen] = useState(false);
  const box = useRef<HTMLDivElement>(null);
  useEffect(() => {
    const el = box.current;
    const root = document.documentElement;
    if (!el) { root.style.removeProperty("--dock-h"); return; }
    const ro = new ResizeObserver(() => root.style.setProperty("--dock-h", `${el.offsetHeight}px`));
    ro.observe(el);
    return () => { ro.disconnect(); root.style.removeProperty("--dock-h"); };
  }, [step]);
  if (step === null) return null;
  const list = stopsOf(tour);
  const c = list[step] && shown(list[step]);
  if (!c) return null;
  return (
    <div ref={box} className="fixed inset-x-0 bottom-0 z-50 space-y-2 border-t border-accent/40 bg-panel/95 px-3 pt-2 shadow-[0_-12px_32px_rgba(0,0,0,0.55)] backdrop-blur pb-[max(0.5rem,env(safe-area-inset-bottom))]" role="region" aria-label="Walkthrough">
      <div className="flex items-start gap-2">
        <button className="min-w-0 flex-1 text-left" aria-expanded={open} onClick={() => setOpen(!open)}>
          <span className="tag text-[11px] text-accent">{tour === "quick" ? "Highlights" : `Walkthrough · part ${c.part}`} · {step + 1}/{list.length}</span>
          <span className="flex items-center gap-1 text-[15px] font-bold leading-tight">{c.title}<ChevronDown size={14} className={`shrink-0 text-muted ${open ? "rotate-180" : ""}`} aria-hidden /></span>
        </button>
        <button className="btn btn-sm btn-ghost h-9 w-9 px-0" onClick={() => leaveGuide(true)} aria-label="Leave walkthrough" title="Leave and explore freely"><LogOut size={15} /></button>
      </div>
      {open && <p className="arrive max-h-[30dvh] overflow-y-auto text-[13px] leading-snug">{c.purpose}</p>}
      <p className={`text-[12px] leading-snug text-muted ${open ? "" : "line-clamp-2"}`}><span className="font-semibold text-fg">Try: </span>{c.look}</p>
      {c.play && <PlayTo c={c as Checkpoint & { play: { to: number; label: string; done: string } }} />}
      {c.absence && <AwayStory key={step} c={c as Checkpoint & { absence: { from: number; to: number } }} />}
      <div className="flex gap-2">
        <button className="btn min-h-10 flex-1" disabled={step === 0} onClick={() => goToCheckpoint(step - 1)} aria-label="Previous stop"><ArrowLeft size={14} aria-hidden />Back</button>
        {step < list.length - 1
          ? <button className="btn btn-primary min-h-10 flex-[2]" onClick={() => goToCheckpoint(step + 1)}>Next: {list[step + 1].chapter}<ArrowRight size={14} aria-hidden /></button>
          : <button className="btn btn-primary min-h-10 flex-[2]" onClick={() => leaveGuide(true)}>Explore freely</button>}
      </div>
    </div>
  );
}

/** Shown when no tour is running: quick highlights or the full walkthrough (each step can be opened directly), plus
 * other scenarios. Below 640 px the heading and description fold away; the two tour buttons stay. */
export function GuideStart() {
  const step = useWorkspace((s) => s.guide);
  if (step !== null) return null;
  const open = (i: number) => { startGuide("full"); goToCheckpoint(i); };
  return (
    <section className="@container space-y-3 rounded-2xl bg-panel p-4 max-sm:space-y-2 max-sm:p-3" aria-label="Walkthrough">
      <div className="space-y-1">
        <p className="tag text-accent">Guided tour</p>
        <h3 className="display text-[2rem] max-sm:text-[1.5rem]">See it in action</h3>
        <p className="text-sm leading-snug text-muted max-sm:hidden">A guided tour of the working prototype. It sets the right fan, view and moment for each feature; outside it, the demo is yours.</p>
      </div>
      <div className="flex gap-2 max-sm:flex-row sm:flex-col">
        <button className="btn btn-primary min-h-11 w-full whitespace-nowrap text-[15px] max-sm:flex-1 max-sm:px-2 max-sm:text-sm" onClick={() => startGuide("quick")}><Play size={15} aria-hidden fill="currentColor" /><span className="sm:hidden">Highlights · 90 s</span><span className="max-sm:hidden">Quick highlights · 90 s</span></button>
        <button className="btn min-h-11 w-full whitespace-nowrap max-sm:flex-1 max-sm:px-2 max-sm:text-sm" onClick={() => startGuide("full")}><span className="sm:hidden">Full · 15 steps</span><span className="max-sm:hidden">Full walkthrough · 15 steps, 5 min</span></button>
      </div>
      <details className="text-[13px]">
        <summary className="cursor-pointer py-2.5 font-semibold text-muted hover:text-fg sm:py-0">All 15 steps</summary>
        <ol className="mt-1.5 grid grid-cols-1 gap-x-3 gap-y-1 @sm:grid-cols-2">
          {CHECKPOINTS.map((x, i) => (
            <li key={x.title}><button className="flex w-full gap-1.5 rounded-md px-1 py-0.5 text-left max-sm:min-h-10 max-sm:items-center text-muted hover:bg-white/5 hover:text-fg" onClick={() => open(i)}>
              <span className="w-4 shrink-0 text-right font-semibold text-accent">{i + 1}</span><span>{x.title}</span></button></li>
          ))}
        </ol>
      </details>
      <details className="text-[13px]">
        <summary className="cursor-pointer py-2.5 font-semibold text-muted hover:text-fg sm:py-0">Other scenarios</summary>
        <ul className="mt-1.5 space-y-1">
          {MORE.map((x) => (
            <li key={x.title}><button className="w-full rounded-lg px-2 py-1.5 text-left hover:bg-white/5" onClick={() => {
              const ws = useWorkspace.getState(); ws.setMatch(x.matchId, x.position); ws.setPersonas(x.active); ws.setMode("single");
            }}><span className="block font-semibold">{x.title}</span><span className="text-xs text-muted">{x.note}</span></button></li>
          ))}
        </ul>
      </details>
    </section>
  );
}
