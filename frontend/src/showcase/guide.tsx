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
import { usePersonas } from "@/features/f1_tracking/personas";
import { type Mode, useWorkspace } from "./store";

const GUIDE_MATCH = "1473458";
const AUTOPLAY_DELAY_MS = 900;

type Checkpoint = {
  chapter: string; title: string; purpose: string; look: string; position: number; mode: Mode; active: string; compare?: string;
  spot?: string; tab?: "home" | "matches" | "following" | "profile";
  play?: { to: number; label: string }; absence?: { from: number; to: number }; behind?: boolean;
};

export const CHECKPOINTS: Checkpoint[] = [
  { chapter: "Live", title: "The live score", position: 0, mode: "single", active: "aarav", spot: "score",
    purpose: "Aarav opens the app before the first ball. The score card is always at the top: score, chase, batters, bowler and this over.",
    look: "Tap Match details on the card for run rates, partnership and runs per over." },
  { chapter: "Alerts", title: "Alerts as they happen", position: 0, mode: "single", active: "aarav", spot: "bell", play: { to: 6, label: "Play the first balls" },
    purpose: "The match starts. Aarav follows Kohli, so Kohli walking out is an alert. It drops in at the top of the phone.",
    look: "Tap the banner, or the bell, to see each alert and why it was sent." },
  { chapter: "Insight", title: "One insight that stays put", position: 40, mode: "single", active: "aarav", spot: "insight",
    purpose: "Bumrah has come on to bowl. The top card is the single most relevant insight for Aarav right now, with the history behind it.",
    look: "Step a few balls with the controls: the score updates every ball, the top insight does not jump around." },
  { chapter: "Evidence", title: "Every figure, with its evidence", position: 40, mode: "single", active: "aarav", spot: "details",
    purpose: "Nothing is shown without its source. Each insight opens into its figures, the reasons it was chosen for Aarav and the matches behind it.",
    look: "Tap Details: see the sample size, the comparison used and the source matches." },
  { chapter: "Feed", title: "More for you", position: 40, mode: "single", active: "aarav", spot: "more",
    purpose: "Below the top card: shorter insights ranked for Aarav, then the recent moments of the match.",
    look: "Open any row; scroll for Recent moments and Earlier insights." },
  { chapter: "Alerts", title: "An alert that matters", position: 100, mode: "single", active: "aarav", spot: "bell", play: { to: 108, label: "Play to Kohli's fifty" },
    purpose: "Kohli is on 44. Aarav chose Detailed alerts, so his milestones interrupt him.",
    look: "Watch two alerts arrive, at 45 and at 50. A newer insight is offered as New insight, never forced." },
  { chapter: "Following", title: "Players you follow", position: 108, mode: "single", active: "aarav", tab: "following", spot: "tab-following",
    purpose: "The Following tab tracks everyone Aarav follows in this match, live.",
    look: "See Kohli's innings and Bumrah's spell so far; tap a player for detail." },
  { chapter: "Fans", title: "Same match, different fans", position: 100, mode: "compare", active: "aarav", compare: "rajesh", play: { to: 108, label: "Play to Kohli's fifty" },
    purpose: "Same balls, same facts. Aarav follows Kohli with Detailed alerts; Rajesh follows Mumbai with Minimal alerts.",
    look: "Aarav's phone gets the fifty alert, Rajesh's stays quiet. Each sees what matters to him." },
  { chapter: "Catch-up", title: "Step away, come back", position: 379, mode: "single", active: "rajesh", spot: "summary", absence: { from: 379, to: 453 },
    purpose: "Rajesh puts his phone down during Mumbai's chase. The match carries on without him.",
    look: "Step away, then come back: a short catch-up shows how the chase changed and the biggest moment." },
  { chapter: "Compare", title: "Score app vs CreaseIQ", position: 453, mode: "traditional", active: "rajesh",
    purpose: "The same moment in a conventional score app and in Rajesh's CreaseIQ.",
    look: "Both show the facts. CreaseIQ adds what they mean for Rajesh, with history and alerts at his level." },
  { chapter: "Matches", title: "Find a match", position: 453, mode: "single", active: "rajesh", tab: "matches", spot: "tab-matches",
    purpose: "The Matches tab holds the full scorecard, replays recommended for Rajesh's team and featured matches.",
    look: "Pick any recommended replay to watch it as Rajesh." },
  { chapter: "Profile", title: "Make it yours", position: 453, mode: "single", active: "rajesh", tab: "profile", spot: "tab-profile",
    purpose: "Each fan sets who they follow, how much detail they want and how often alerts may interrupt. A new fan can describe it in one sentence.",
    look: "Change Rajesh's alert level here, or use Create your own in the Fans section above." },
  { chapter: "Behind", title: "Behind the intelligence", position: 453, mode: "single", active: "aarav", behind: true,
    purpose: "How each answer was produced: replay facts, historical comparisons, reliability, ranking and AI.",
    look: "Scroll through the live pipeline below the demo." },
  { chapter: "Result", title: "The result, and your report", position: 511, mode: "single", active: "aarav", spot: "report",
    purpose: "The replay reaches the recorded result. Only now is the post-match report available.",
    look: "Open your match report for a personal summary of the match." },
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
  if (c.play) {
    const to = c.play.to;
    setTimeout(() => { if (useWorkspace.getState().guide === i) useWorkspace.getState().playTo(to, 1000); }, AUTOPLAY_DELAY_MS);
  }
}

export function startGuide() {
  const p = usePersonas.getState();
  for (const id of new Set(CHECKPOINTS.flatMap((c) => [c.active, c.compare ?? c.active]))) p.resetHistory(id, GUIDE_MATCH);
  goToCheckpoint(0);
}

export function leaveGuide() {
  const ws = useWorkspace.getState();
  ws.setGuide(null);
  ws.setSpot(null);
}

function Absence({ c }: { c: Checkpoint & { absence: { from: number; to: number } } }) {
  const position = useWorkspace((s) => s.position);
  const away = usePersonas((s) => { const h = s.history[`${c.active}:${GUIDE_MATCH}`]; return h?.awayFrom !== null && h?.awayFrom !== undefined && !h.returning; });
  const { leave, comeBack } = usePersonas.getState();
  if (!away && position <= c.absence.from) {
    return <button className="btn btn-dark w-full" onClick={() => leave(c.active, GUIDE_MATCH, position)}><Moon size={14} aria-hidden />1. Step away</button>;
  }
  if (away) {
    return <button className="btn btn-primary w-full" onClick={() => { useWorkspace.getState().setPosition(c.absence.to); comeBack(c.active, GUIDE_MATCH); }}>
      <Sun size={14} aria-hidden />2. Skip ahead and come back</button>;
  }
  return <p className="text-[13px] font-medium text-success">Back. Read the catch-up on the phone, then continue.</p>;
}

function PlayTo({ c }: { c: Checkpoint & { play: { to: number; label: string } } }) {
  const position = useWorkspace((s) => s.position);
  const playing = useWorkspace((s) => s.playing);
  if (position >= c.play.to) return <p className="text-[13px] font-medium text-success">Done. Tap an alert or the bell to see why it was sent.</p>;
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
        <p className="tag text-accent">Walkthrough · {step + 1} of {CHECKPOINTS.length}</p>
        <span className="flex gap-0.5">
          <button className="btn btn-sm btn-ghost" onClick={startGuide} aria-label="Restart walkthrough" title="Restart"><RotateCcw size={14} /></button>
          <button className="btn btn-sm btn-ghost" onClick={leaveGuide} aria-label="Leave walkthrough" title="Leave and explore freely"><LogOut size={14} /></button>
        </span>
      </div>
      <div className="space-y-2">
        <h3 className="display text-[2rem]">{c.title}</h3>
        <p className="text-[15px] leading-snug">{c.purpose}</p>
        <p className="text-sm leading-snug text-muted"><span className="font-semibold text-fg">Try: </span>{c.look}</p>
      </div>
      {c.play && <PlayTo c={c as Checkpoint & { play: { to: number; label: string } }} />}
      {c.absence && <Absence c={c as Checkpoint & { absence: { from: number; to: number } }} />}
      <div className="flex gap-2 pt-1">
        <button className="btn flex-1" disabled={step === 0} onClick={() => goToCheckpoint(step - 1)}><ArrowLeft size={14} aria-hidden />Back</button>
        {step < CHECKPOINTS.length - 1
          ? <button className="btn btn-primary flex-[2]" onClick={() => goToCheckpoint(step + 1)}>Next: {CHECKPOINTS[step + 1].chapter}<ArrowRight size={14} aria-hidden /></button>
          : <button className="btn btn-primary flex-[2]" onClick={leaveGuide}>Explore freely</button>}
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
        <p className="tag text-accent">New here?</p>
        <h3 className="display text-[2rem]">Take the walkthrough</h3>
        <p className="text-sm leading-snug text-muted">It plays one IPL match and points out every feature on the phone, start to finish. About four minutes; pause or explore at any time.</p>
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
