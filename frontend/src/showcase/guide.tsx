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
import { type Mode, type Tour, useWorkspace } from "./store";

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
const VIEW: Record<Mode, string> = { single: "one phone", compare: "two phones", traditional: "score app vs CreaseIQ", stream: "simulated stream" };
const ALERT = "banner|bell";

export const CHECKPOINTS: Checkpoint[] = [
  { part: 1, chapter: "On the stream", title: "A simulated live stream", position: 0, mode: "stream", active: "aarav",
    purpose: "In a streaming app, CreaseIQ's alerts and top insight would sit over the video. Here it runs on a match replay for Aarav, who follows Kohli and Bumrah.",
    look: "Score bar, alert and insight are real at this ball; the ground is an illustration. Next: the same app on Aarav's phone." },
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

/** Quick highlights (about 90 seconds): six of the stops above, reused as they are (same replay positions, real
 * alerts, ranking and evidence), with shorter wording. Only the first changes where it looks: Aarav's own profile. */
const stop = (chapter: string, o: Partial<Checkpoint>): Checkpoint => ({ ...CHECKPOINTS.find((c) => c.chapter === chapter)!, ...o });
export const QUICK: Checkpoint[] = [
  stop("Profile", { chapter: "Preferences", title: "Each fan sets their own", active: "aarav", position: 0,
    purpose: "Aarav follows Kohli and Bumrah, wants advanced detail and detailed alerts. Everything that follows comes from these preferences.",
    look: "Pick or create a fan in the Fans section above." }),
  stop("Alerts", { title: "A real alert", purpose: "The first balls play. Kohli walks out and Aarav, who follows him, is alerted.", look: "Tap the alert to see why it was sent." }),
  stop("More for you", { chapter: "Matchup", title: "History for this moment", spot: "row-matchup|insight|more",
    purpose: "Bumrah bowls to Kohli. Aarav gets their record against each other from past IPL matches, with the sample behind it.",
    look: "Open the insight for every figure and the source matches." }),
  stop("Two fans", { purpose: "Rajesh, a Mumbai fan, watches the same balls with few alerts. Kohli's fifty alerts Aarav only.", look: "Same facts on both phones; different alerts and insights." }),
  stop("Catch-up", { purpose: "Rajesh puts his phone down during Mumbai's chase. The match plays on.", look: "When he is back, the catch-up shows the score change and the moment he missed." }),
  stop("Behind", { purpose: "Every insight comes from replay facts and historical records, checked for sample size, ranked per fan and only then explained by AI.", look: "Scroll through the live pipeline below." }),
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

export function startGuide(tour: Tour = useWorkspace.getState().tour) {
  const ws = useWorkspace.getState();
  if (ws.guide === null) before = { active: ws.active, compare: ws.compare, mode: ws.mode };
  ws.setTour(tour);
  const p = usePersonas.getState();
  for (const id of new Set(stopsOf(tour).flatMap((c) => [c.active, c.compare ?? c.active]))) p.resetHistory(id, GUIDE_MATCH);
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
  if (away && playing) return <p className="flex items-center gap-2 text-[13px] font-medium text-accent"><Moon size={14} aria-hidden />{label} is away. The match plays on without him…</p>;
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

/** The current stop: what it shows, what to try, Back / Next and progress. */
export function GuidePanel() {
  const step = useWorkspace((s) => s.guide);
  const tour = useWorkspace((s) => s.tour);
  if (step === null) return null;
  const list = stopsOf(tour);
  const c = list[step];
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
        <p className="text-xs text-muted">Demo set to {who} · {VIEW[c.mode]}</p>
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

/** Shown when no tour is running: quick highlights or the full walkthrough (each step can be opened directly), plus
 * other scenarios. */
export function GuideStart() {
  const step = useWorkspace((s) => s.guide);
  if (step !== null) return null;
  const open = (i: number) => { startGuide("full"); goToCheckpoint(i); };
  return (
    <section className="@container space-y-3 rounded-2xl bg-panel p-4" aria-label="Walkthrough">
      <div className="space-y-1">
        <p className="tag text-accent">Guided tour</p>
        <h3 className="display text-[2rem]">See it in action</h3>
        <p className="text-sm leading-snug text-muted">The tour sets the demo to the right fan, view and moment for each feature. Outside it, the demo is yours.</p>
      </div>
      <button className="btn btn-primary min-h-11 w-full text-[15px]" onClick={() => startGuide("quick")}><Play size={15} aria-hidden fill="currentColor" />Quick highlights · 90 s</button>
      <button className="btn min-h-11 w-full" onClick={() => startGuide("full")}>Full walkthrough · 15 steps, 5 min</button>
      <details className="text-[13px]">
        <summary className="cursor-pointer font-semibold text-muted hover:text-fg">All 15 steps</summary>
        <ol className="mt-1.5 grid grid-cols-1 gap-x-3 gap-y-1 @sm:grid-cols-2">
          {CHECKPOINTS.map((x, i) => (
            <li key={x.title}><button className="flex w-full gap-1.5 rounded-md px-1 py-0.5 text-left text-muted hover:bg-white/5 hover:text-fg" onClick={() => open(i)}>
              <span className="w-4 shrink-0 text-right font-semibold text-accent">{i + 1}</span><span>{x.title}</span></button></li>
          ))}
        </ol>
      </details>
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
