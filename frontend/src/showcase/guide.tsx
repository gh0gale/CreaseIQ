"use client";

// Guided evaluator experience (M7–M8). A checkpoint fixes only WHERE to look: match, replay position, persona(s) and
// view. Everything shown at a checkpoint (scores, insights, ranking, evidence, alerts, AI text) is produced live by the
// application at that position. Positions were chosen from the recorded events of IPL 1473458 (RCB v MI); the replay
// cursor never reveals anything beyond the chosen position.

import { ArrowLeft, ArrowRight, LogOut, Moon, RotateCcw, Sun } from "lucide-react";
import { usePersonas } from "@/features/f1_tracking/personas";
import { type Mode, useWorkspace } from "./store";

const GUIDE_MATCH = "1473458";

type Checkpoint = {
  title: string; purpose: string; look: string; position: number; mode: Mode; active: string; compare?: string;
  absence?: { from: number; to: number };
};

export const CHECKPOINTS: Checkpoint[] = [
  { title: "A followed player walks out", position: 2, mode: "companion", active: "aarav",
    purpose: "Aarav follows Kohli and Bumrah. The companion notices Kohli's arrival without being asked.",
    look: "Watchlist shows Kohli's live status; For You leads with what is relevant to Aarav." },
  { title: "Automatic matchup history", position: 40, mode: "companion", active: "aarav",
    purpose: "Bumrah comes on to bowl at Kohli. Their past meetings surface automatically, with the sample disclosed.",
    look: "Find the Kohli v Bumrah card, then open Evidence for the full record and source matches." },
  { title: "An alert that matters", position: 107, mode: "companion", active: "aarav",
    purpose: "Kohli reaches 50. Aarav's alert mode decides whether this interrupts him.",
    look: "Open the bell: the alert, why it was sent, and the mode that controls it." },
  { title: "Same match, different fans", position: 107, mode: "compare", active: "aarav", compare: "rajesh",
    purpose: "Same ball, same facts. Aarav (player-focused, advanced) and Rajesh (Mumbai fan, simple, minimal alerts) see different priorities.",
    look: "Compare each Top for you card, the explanation depth and the alert counts." },
  { title: "Step away, come back", position: 379, mode: "companion", active: "rajesh", absence: { from: 379, to: 453 },
    purpose: "Rajesh leaves during Mumbai's chase. The match carries on without him.",
    look: "Step away, then come back: the catch-up separates what happened while away from match totals." },
  { title: "Traditional vs intelligent", position: 453, mode: "traditional", active: "rajesh",
    purpose: "The same moment as a conventional scorecard and as Rajesh's companion.",
    look: "Both show the facts; the companion adds what they mean, historical context and why it matters to him." },
  { title: "Behind the intelligence", position: 453, mode: "behind", active: "aarav",
    purpose: "How the answer was produced: replay facts, historical comparisons, reliability, ranking and AI, each with its own job.",
    look: "Follow the pipeline, inspect candidate ranking and the comparison populations." },
  { title: "The final result", position: 511, mode: "companion", active: "aarav",
    purpose: "The replay reaches the recorded result; only now is the match report available.",
    look: "Open your match report for a personal post-match summary." },
];

export const MORE: { title: string; note: string; matchId: string; position: number; active: string }[] = [
  { title: "Neha follows Jadeja", note: "IPL · RCB v CSK · Jadeja comes in during the chase", matchId: "1473489", position: 322, active: "neha" },
  { title: "T20I: India v England", note: "Chase context and IPL + T20I matchup evidence", matchId: "1512772", position: 300, active: "aarav" },
  { title: "ODI: Australia v India", note: "ODI benchmarks and a Smith v Jadeja matchup", matchId: "1466426", position: 283, active: "aarav" },
];

export function goToCheckpoint(i: number) {
  const c = CHECKPOINTS[i];
  const ws = useWorkspace.getState();
  if (c.absence) usePersonas.getState().resetHistory(c.active, GUIDE_MATCH);
  ws.setGuide(i);
  ws.setPlaying(false);
  ws.setMatch(GUIDE_MATCH, c.position);
  ws.setPersonas(c.active, c.compare);
  ws.setMode(c.mode);
}

export function startGuide() {
  const p = usePersonas.getState();
  for (const id of new Set(CHECKPOINTS.flatMap((c) => [c.active, c.compare ?? c.active]))) p.resetHistory(id, GUIDE_MATCH);
  goToCheckpoint(0);
}

function Absence({ c }: { c: Checkpoint & { absence: { from: number; to: number } } }) {
  const position = useWorkspace((s) => s.position);
  const away = usePersonas((s) => { const h = s.history[`${c.active}:${GUIDE_MATCH}`]; return h?.awayFrom !== null && h?.awayFrom !== undefined && !h.returning; });
  const { leave, comeBack } = usePersonas.getState();
  if (!away && position <= c.absence.from) {
    return <button className="btn btn-sm w-full" onClick={() => leave(c.active, GUIDE_MATCH, position)}><Moon size={13} aria-hidden />1. Step away now</button>;
  }
  if (away) {
    return <button className="btn btn-sm btn-primary w-full" onClick={() => { useWorkspace.getState().setPosition(c.absence.to); comeBack(c.active, GUIDE_MATCH); }}>
      <Sun size={13} aria-hidden />2. Skip ahead and come back</button>;
  }
  return <p className="text-[11px] text-accent">Back. Read the catch-up in For You, then continue.</p>;
}

export function GuidePanel() {
  const step = useWorkspace((s) => s.guide);
  if (step === null) return null;
  const c = CHECKPOINTS[step];
  return (
    <section className="space-y-2 rounded-xl border border-accent/30 bg-accent/[0.04] p-3" aria-label="Guided experience">
      <div className="flex items-center justify-between">
        <p className="label text-accent">Guided · {step + 1} of {CHECKPOINTS.length}</p>
        <span className="flex gap-1">
          <button className="btn btn-sm btn-ghost" onClick={startGuide} aria-label="Restart guide" title="Restart guide"><RotateCcw size={13} /></button>
          <button className="btn btn-sm btn-ghost" onClick={() => useWorkspace.getState().setGuide(null)} aria-label="Leave guide" title="Leave guide for free exploration"><LogOut size={13} /></button>
        </span>
      </div>
      <h2 className="text-sm font-semibold">{c.title}</h2>
      <p className="text-xs text-fg/90">{c.purpose}</p>
      <p className="text-[11px] text-muted"><span className="text-accent">Look for:</span> {c.look}</p>
      {c.absence && <Absence c={c as Checkpoint & { absence: { from: number; to: number } }} />}
      <div className="flex gap-1.5 pt-1">
        <button className="btn btn-sm flex-1" disabled={step === 0} onClick={() => goToCheckpoint(step - 1)}><ArrowLeft size={13} aria-hidden />Back</button>
        {step < CHECKPOINTS.length - 1
          ? <button className="btn btn-sm btn-primary flex-1" onClick={() => goToCheckpoint(step + 1)}>Next<ArrowRight size={13} aria-hidden /></button>
          : <button className="btn btn-sm btn-primary flex-1" onClick={() => useWorkspace.getState().setGuide(null)}>Explore freely</button>}
      </div>
      <ol className="flex gap-1" aria-label="Guide steps">
        {CHECKPOINTS.map((x, i) => (
          <li key={x.title} className="flex-1"><button className={`h-1.5 w-full rounded ${i === step ? "bg-accent" : i < step ? "bg-accent/40" : "bg-white/10"}`}
            onClick={() => goToCheckpoint(i)} aria-label={`Step ${i + 1}: ${x.title}`} aria-current={i === step ? "step" : undefined} /></li>
        ))}
      </ol>
    </section>
  );
}
