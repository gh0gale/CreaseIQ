"use client";

// Walkthrough (M7–M8 guided demo, rebuilt in M7–M8-R2 as a full feature tour). Each stop fixes only WHERE to look:
// match, replay position, fan(s), view, which app tab is open and which app element is spotlighted. Everything shown
// (scores, insights, ranking, evidence, alerts, AI text) is produced live at that position; the cursor never reveals
// anything beyond it. Stops with `play` start the replay themselves and pause at the end position, so alerts come from
// the actual events as the replay passes them (a direct jump deliberately raises no alerts for the skipped interval).
// The evaluator keeps full control throughout: pause, step, switch tabs or leave the tour at any time.
// Positions come from the recorded events of IPL 1473458 (RCB v MI): Kohli's arrival at event 2, his 45 at 103 and
// 50 at 107, Mumbai's chase from 379, the result at 511.

import { ArrowLeft, ArrowRight, LogOut, Moon, Play, RotateCcw, Sun } from "lucide-react";
import { useEffect } from "react";
import { historyKey, usePersonas } from "@/features/f1_tracking/personas";
import { type Mode, useWorkspace } from "./store";

const GUIDE_MATCH = "1473458";
const AUTOPLAY_DELAY_MS = 900;
const AWAY_SPEED_MS = 200;

// The fan selection before the walkthrough started; leaving the walkthrough on purpose returns to it.
let before: { active: string; compare: string; mode: Mode } | null = null;

type Checkpoint = {
  part: number; chapter: string; title: string; purpose: string; look: string; position: number; mode: Mode; active: string; compare?: string;
  spot?: string; tab?: "home" | "matches" | "following" | "profile";
  play?: { to: number; label: string; done: string }; absence?: { from: number; to: number }; behind?: boolean;
};

/** The walkthrough is one story told in four parts: one fan's match, why it differs from a score app, a second fan with
 * different needs, and full time. Each part opens with a sentence that links it to the one before. */
export const PARTS = ["", "Following a match", "Why it is different", "Different fans", "Full time"];
const VIEW: Record<Mode, string> = { single: "one phone", compare: "two phones", traditional: "score app beside the app", stream: "stream concept" };
const ALERT = "banner|bell";

export const CHECKPOINTS: Checkpoint[] = [
  { part: 1, chapter: "On the stream", title: "Built for the live stream", position: 0, mode: "stream", active: "aarav",
    purpose: "CreaseIQ belongs on the live broadcast: alerts and the fan's top insight sit on the video, above the score bar. Here it is for Aarav, who follows Kohli and Bumrah, just before the first ball.",
    look: "The score bar, alert and insight are live. The ground is a drawing standing in for video. Next, the same app on Aarav's phone, where every feature can be explored." },
  { part: 1, chapter: "Live score", title: "Meet Aarav", position: 0, mode: "single", active: "aarav", spot: "score",
    purpose: "The same intelligence on Aarav's phone. He follows Kohli and Bumrah and likes detail; we follow one recorded IPL match, RCB v MI. The score card always sits at the top.",
    look: "Tap Match details on the card for run rates, partnership and runs per over." },
  { part: 1, chapter: "Alerts", title: "Alerts as they happen", position: 0, mode: "single", active: "aarav", spot: ALERT,
    play: { to: 6, label: "Play the first balls", done: "Done. Tap the alert, or the bell, to see why it was sent." },
    purpose: "The match starts. Kohli walks out to bat, and because Aarav follows him, an alert drops in at the top of his phone.",
    look: "Tap the alert, or the bell, to see each alert and why it was sent." },
  { part: 1, chapter: "Insight", title: "One insight that stays put", position: 40, mode: "single", active: "aarav", spot: "insight",
    purpose: "A few overs later Bumrah, the other player Aarav follows, comes on to bowl. Below the score, Aarav gets one insight: what is happening now, the history behind it and what it means for him.",
    look: "Step a few balls with the controls: the score updates every ball, the top insight does not jump around." },
  { part: 1, chapter: "Evidence", title: "Every figure, with its evidence", position: 40, mode: "single", active: "aarav", spot: "details",
    purpose: "Nothing is shown without its source. The same insight opens into every figure, the reasons it was chosen for Aarav and the matches behind it.",
    look: "Tap Details: see the sample size, the comparison used and the source matches." },
  { part: 1, chapter: "More for you", title: "More for you", position: 40, mode: "single", active: "aarav", spot: "more",
    purpose: "Under the top insight: shorter insights ranked for Aarav, then the recent moments of the match.",
    look: "Open any row for its full detail." },
  { part: 1, chapter: "Milestone", title: "An alert that matters", position: 100, mode: "single", active: "aarav", spot: ALERT,
    play: { to: 108, label: "Play to Kohli's fifty", done: "Done. Two alerts arrived: Kohli on 45, then his fifty." },
    purpose: "Back to Kohli, now on 44. Aarav chose detailed alerts, so his milestones interrupt him.",
    look: "Watch two alerts arrive, at 45 and at 50. A newer insight is offered as New insight, never forced." },
  { part: 1, chapter: "Following", title: "Players you follow", position: 108, mode: "single", active: "aarav", tab: "following", spot: "tab-following",
    purpose: "The Following tab tracks Kohli and Bumrah through this match, live.",
    look: "See Kohli's innings and Bumrah's spell so far; tap a player for detail." },

  { part: 2, chapter: "Score app", title: "Score app vs CreaseIQ", position: 108, mode: "traditional", active: "aarav",
    purpose: "Same moment, Kohli's fifty, in a conventional score app and in Aarav's CreaseIQ. Both show the facts; only one says what they mean for this fan.",
    look: "Compare the two phones: score and balls on the left; Aarav's alert, insight and evidence on the right." },

  { part: 3, chapter: "Two fans", title: "Same match, different fans", position: 100, mode: "compare", active: "aarav", compare: "rajesh",
    play: { to: 108, label: "Play to Kohli's fifty", done: "Done. Aarav was alerted; Rajesh's phone stayed quiet." },
    purpose: "Now meet Rajesh, a busy Mumbai supporter who wants few alerts. Same balls, same facts, side by side with Aarav.",
    look: "Aarav's phone gets the fifty alert, Rajesh's stays quiet. Each sees what matters to him." },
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
    look: "Open each report: it is written for that fan's follows and detail level. If an alert covers the button, it clears in a few seconds." },
  { part: 4, chapter: "Behind", title: "Behind the intelligence", position: 511, mode: "single", active: "aarav", behind: true,
    purpose: "How every answer in this story was produced: replay facts, historical comparisons, reliability, ranking and AI.",
    look: "Scroll through the live pipeline below the demo." },
];

export const MORE: { title: string; note: string; matchId: string; position: number; active: string }[] = [
  { title: "Neha follows Jadeja", note: "IPL · RCB v CSK · Jadeja comes in during the chase", matchId: "1473489", position: 322, active: "neha" },
  { title: "T20I: India v England", note: "Chase context and IPL + T20I matchup evidence", matchId: "1512772", position: 300, active: "aarav" },
  { title: "ODI: Australia v India", note: "ODI benchmarks and a Smith v Jadeja matchup", matchId: "1466426", position: 283, active: "aarav" },
];

export function goToCheckpoint(i: number) {
  const c = CHECKPOINTS[i];
  const ws = useWorkspace.getState();
  // Alert and absence stops start from a clean history, so the only alerts shown are the ones played through.
  if (c.absence || c.play) for (const id of [c.active, c.compare ?? c.active]) usePersonas.getState().resetHistory(id, GUIDE_MATCH);
  ws.setGuide(i);
  ws.setPlaying(false);
  ws.setMatch(GUIDE_MATCH, c.position);
  ws.setPersonas(c.active, c.compare);
  ws.setMode(c.mode);
  ws.setBehind(!!c.behind);
  ws.showTab(c.tab ?? "home");
  ws.setSpot(c.spot ?? null);
  if (c.behind) setTimeout(() => document.getElementById("behind")?.scrollIntoView({ behavior: "smooth" }), 80);
  if (c.absence) usePersonas.getState().leave(c.active, GUIDE_MATCH, c.absence.from);
  const to = c.play?.to ?? c.absence?.to;
  if (to !== undefined) {
    const speed = c.absence ? AWAY_SPEED_MS : 1000;
    setTimeout(() => { if (useWorkspace.getState().guide === i) useWorkspace.getState().playTo(to, speed); }, AUTOPLAY_DELAY_MS);
  }
}

export function startGuide() {
  const ws = useWorkspace.getState();
  if (ws.guide === null) before = { active: ws.active, compare: ws.compare, mode: ws.mode };
  const p = usePersonas.getState();
  for (const id of new Set(CHECKPOINTS.flatMap((c) => [c.active, c.compare ?? c.active]))) p.resetHistory(id, GUIDE_MATCH);
  goToCheckpoint(0);
}

/** restore: the evaluator chose to leave (Leave, Explore freely), so their own fan and view come back. Pressing Play
 * during a stop also leaves, but keeps what is on screen. */
export function leaveGuide(restore = false) {
  const ws = useWorkspace.getState();
  ws.setGuide(null);
  ws.setSpot(null);
  if (restore && before) { ws.setPlaying(false); ws.setPersonas(before.active, before.compare); ws.setMode(before.mode); }
  before = null;
}

/** Step away, come back: the stop puts the fan's phone down and plays on by itself; when the replay reaches the end of
 * the absence the fan comes back and the catch-up is ringed. */
function AwayStory({ c }: { c: Checkpoint & { absence: { from: number; to: number } } }) {
  const position = useWorkspace((s) => s.position);
  const playing = useWorkspace((s) => s.playing);
  const h = usePersonas((s) => s.history[historyKey(c.active, GUIDE_MATCH)]);
  const label = usePersonas((s) => s.personas[c.active]?.label ?? c.active);
  const away = h?.awayFrom !== null && h?.awayFrom !== undefined && !h.returning;
  useEffect(() => {
    if (!away || position < c.absence.to) return;
    usePersonas.getState().comeBack(c.active, GUIDE_MATCH);
    useWorkspace.getState().setSpot("summary");
  }, [away, position, c]);
  if (away && playing) return <p className="flex items-center gap-2 text-[13px] font-medium text-accent"><Moon size={14} aria-hidden />{label} is away. The match plays on, {Math.max(0, c.absence.to - position)} events to go…</p>;
  if (away) return <button className="btn btn-dark w-full" onClick={() => useWorkspace.getState().playTo(c.absence.to, AWAY_SPEED_MS)}><Moon size={14} aria-hidden />Play on while {label} is away</button>;
  if (position >= c.absence.to) return <p className="flex items-center gap-2 text-[13px] font-medium text-success"><Sun size={14} aria-hidden />{label} is back. His catch-up is at the top of the phone.</p>;
  return null;
}

function PlayTo({ c }: { c: Checkpoint & { play: { to: number; label: string; done: string } } }) {
  const position = useWorkspace((s) => s.position);
  const playing = useWorkspace((s) => s.playing);
  if (position >= c.play.to) return <p className="text-[13px] font-medium text-success">{c.play.done}</p>;
  if (playing) return <p className="flex items-center gap-2 text-[13px] font-medium text-accent"><span className="live-dot" aria-hidden />Playing the match…</p>;
  return <button className="btn btn-dark w-full" onClick={() => useWorkspace.getState().playTo(c.play.to, 1000)}><Play size={14} aria-hidden />{c.play.label}</button>;
}

/** The current walkthrough stop: what it shows, what to try, Back / Next and the chapter progress. */
export function GuidePanel() {
  const step = useWorkspace((s) => s.guide);
  if (step === null) return null;
  const c = CHECKPOINTS[step];
  return (
    <section className="flex flex-col gap-3 rounded-2xl bg-gradient-to-b from-accent/20 to-panel to-40% p-4" aria-label="Walkthrough">
      <div className="flex items-center justify-between">
        <p className="tag text-accent">Tour · Part {c.part}/4: {PARTS[c.part]} · {step + 1}/{CHECKPOINTS.length}</p>
        <span className="flex gap-0.5">
          <button className="btn btn-sm btn-ghost" onClick={startGuide} aria-label="Restart walkthrough" title="Restart"><RotateCcw size={14} /></button>
          <button className="btn btn-sm btn-ghost" onClick={() => leaveGuide(true)} aria-label="Leave walkthrough" title="Leave and explore freely"><LogOut size={14} /></button>
        </span>
      </div>
      <div className="space-y-2">
        <h3 className="display text-[2rem]">{c.title}</h3>
        <p className="text-xs text-muted">Shown in the demo: {[c.active, c.compare].filter(Boolean).map((id) => id!.charAt(0).toUpperCase() + id!.slice(1)).join(" and ")}, {VIEW[c.mode]}. The tour picks the fan and view that best show this feature.</p>
        <p className="text-[15px] leading-snug">{c.purpose}</p>
        <p className="text-sm leading-snug text-muted"><span className="font-semibold text-fg">Try: </span>{c.look}</p>
      </div>
      {c.play && <PlayTo c={c as Checkpoint & { play: { to: number; label: string; done: string } }} />}
      {c.absence && <AwayStory key={step} c={c as Checkpoint & { absence: { from: number; to: number } }} />}
      <div className="flex gap-2 pt-1">
        <button className="btn flex-1" disabled={step === 0} onClick={() => goToCheckpoint(step - 1)}><ArrowLeft size={14} aria-hidden />Back</button>
        {step < CHECKPOINTS.length - 1
          ? <button className="btn btn-primary flex-[2]" onClick={() => goToCheckpoint(step + 1)}>Next: {CHECKPOINTS[step + 1].chapter}<ArrowRight size={14} aria-hidden /></button>
          : <button className="btn btn-primary flex-[2]" onClick={() => leaveGuide(true)}>Explore freely</button>}
      </div>
      <ol className="flex gap-1" aria-label="Walkthrough stops">
        {CHECKPOINTS.map((x, i) => (
          <li key={x.title} className="flex-1"><button className={`h-1.5 w-full rounded-full ${i === step ? "bg-accent" : i < step ? "bg-accent/40" : "bg-line"}`}
            onClick={() => goToCheckpoint(i)} aria-label={`Stop ${i + 1}: ${x.title}`} title={x.title} aria-current={i === step ? "step" : undefined} /></li>
        ))}
      </ol>
    </section>
  );
}

/** Shown when the walkthrough is not running: what it covers (each stop can be opened directly) and other scenarios. */
export function GuideStart() {
  const step = useWorkspace((s) => s.guide);
  if (step !== null) return null;
  return (
    <section className="@container space-y-3 rounded-2xl bg-panel p-4" aria-label="Walkthrough">
      <div className="space-y-1">
        <p className="tag text-accent">Feature tour</p>
        <h3 className="display text-[2rem]">Walk through every feature</h3>
        <p className="text-sm leading-snug text-muted">A guided tour of all the features on one IPL match, in four parts: following a match, why it differs from a score app, different fans, and full time. At each step it sets the demo to the fan, view and moment that best show the feature. About five minutes. Without the tour, the demo is yours: any fan, any view, any moment. Your own choice comes back when you leave the tour.</p>
      </div>
      <button className="btn btn-primary min-h-11 w-full text-[15px]" onClick={startGuide}><Play size={15} aria-hidden fill="currentColor" />Start the walkthrough</button>
      <ol className="grid grid-cols-1 gap-x-3 gap-y-1 text-[13px] @sm:grid-cols-2">
        {CHECKPOINTS.map((x, i) => (
          <li key={x.title}><button className="flex w-full gap-1.5 rounded-md px-1 py-0.5 text-left text-muted hover:bg-white/5 hover:text-fg" onClick={() => goToCheckpoint(i)}>
            <span className="w-4 shrink-0 text-right font-semibold text-accent">{i + 1}</span><span className="truncate">{x.title}</span></button></li>
        ))}
      </ol>
      <details className="text-[13px]">
        <summary className="cursor-pointer font-semibold text-muted hover:text-fg">Other scenarios</summary>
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
