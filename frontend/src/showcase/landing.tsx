"use client";

// The showcase as one continuous page (M7–M8-R), route /. The evaluator journey in reading order:
//   1. the problem, told through fans (#fans): same match, different fans, different needs; pick or create a fan
//   2. the solution (#simulation): that fan's real app in a phone, driven by the replay controls beside it, with
//      Two fans and Score app vs CreaseIQ views
//   3. how it works (#how) and, on request, Behind the Intelligence (#behind)
// Choosing a fan only selects which persona the simulation shows; its preferences are the persona's own.

import { useEffect, useState } from "react";
import { ChevronRight, Cpu, Play, UserPlus } from "lucide-react";
import { api, type PresetPersona } from "@/lib/api";
import { BRAND } from "@/shared/brand";
import { ErrorNote, Sheet, Wordmark } from "@/shared/ui";
import { usePersonas } from "@/features/f1_tracking/personas";
import CustomFanSetup from "@/features/f1_tracking/onboarding";
import Behind from "./behind";
import { FanCards } from "./fans";
import { startGuide } from "./guide";
import Simulation from "./simulation";
import { useWorkspace } from "./store";

const scrollTo = (id: string) => document.getElementById(id)?.scrollIntoView({ behavior: "smooth" });

const PILLARS = [
  ["Track", "Never miss what matters to you: your players, your team, your level of alerts."],
  ["Understand", "What the moment means: the chase, the matchup, the turning point."],
  ["Analyse", "How players have done in situations like this one, with the sample shown."],
];

const outline = { WebkitTextStroke: "1px rgba(255,255,255,0.09)", color: "transparent" } as const;

const HOW = [
  ["Real matches, replayed", "Recorded ball-by-ball data plays in order. Nothing after the current ball is known, including the result."],
  ["Real history, honestly measured", "Comparisons use only matches played before this one, show their sample, and are withheld when it is too small."],
  ["AI that explains, never invents", "The language model words explanations from verified facts and is checked before display. Without it, the facts still appear."],
];

function BehindSection() {
  const open = useWorkspace((s) => s.behind);
  return (
    <section id="behind" className="scroll-mt-16 border-t border-line" aria-labelledby="behind-title">
      <div className="mx-auto max-w-5xl space-y-4 px-4 py-12">
        <div className="flex flex-wrap items-end justify-between gap-3">
          <div className="space-y-1">
            <p className="tag text-accent">For evaluators</p>
            <h2 id="behind-title" className="rail-title">Behind the intelligence</h2>
            <p className="max-w-xl text-sm text-muted">The live pipeline behind the fan&apos;s phone at the current replay moment: data, statistics, reliability, ranking and AI, each with its own job.</p>
          </div>
          <button className="btn" aria-expanded={open} onClick={() => useWorkspace.getState().setBehind(!open)}><Cpu size={15} aria-hidden />{open ? "Hide" : "Show"} the pipeline</button>
        </div>
        {open && <Behind />}
      </div>
    </section>
  );
}

export default function Landing() {
  const [error, setError] = useState<string | null>(null);
  const [setup, setSetup] = useState<string | null>(null);
  const active = useWorkspace((s) => s.active);
  const label = usePersonas((s) => s.personas[active]?.label);
  useEffect(() => {
    api<PresetPersona[]>("/api/personas/presets").then((p) => usePersonas.getState().seed(p)).catch((e: unknown) => setError(e instanceof Error ? e.message : "Backend unreachable"));
  }, []);
  const create = () => setSetup(usePersonas.getState().order.find((id) => id.startsWith("custom-") && !usePersonas.getState().personas[id]?.players.length
    && !usePersonas.getState().personas[id]?.teams.length) ?? usePersonas.getState().addCustom());
  const watch = (id: string, matchId: string | null) => {
    const ws = useWorkspace.getState();
    ws.setGuide(null); ws.setPersonas(id); ws.setMode("single");
    if (matchId) ws.setMatch(matchId);
    setSetup(null);
    setTimeout(() => scrollTo("simulation"), 60);
  };
  const demo = (tour: "full" | "quick") => { startGuide(tour); setTimeout(() => scrollTo("simulation"), 60); };
  return (
    <div className="min-h-dvh">
      <nav className="sticky top-0 z-40 border-b border-white/5 bg-bg/85 backdrop-blur-md" aria-label="Page">
        <div className="mx-auto flex h-16 max-w-7xl items-center gap-8 px-4">
          <a href="#fans" aria-label={`${BRAND.name} home`}><Wordmark /></a>
          <span className="hidden h-full gap-7 whitespace-nowrap text-[15px] font-semibold text-muted lg:flex">
            {[["#fans", "Fans"], ["#simulation", "Match replay"], ["#how", "How it works"], ["#behind", "Behind the intelligence"]].map(([h, t]) => (
              <a key={h} href={h} onClick={h === "#behind" ? () => useWorkspace.getState().setBehind(true) : undefined}
                className="flex items-center border-b-2 border-transparent pt-0.5 transition-colors hover:border-accent hover:text-fg">{t}</a>
            ))}
          </span>
          <span className="flex-1" />
          <button className="btn btn-primary whitespace-nowrap rounded-full px-4" onClick={() => demo("quick")}><Play size={14} aria-hidden fill="currentColor" />Highlights</button>
        </div>
      </nav>

      <header id="fans" className="relative scroll-mt-16 overflow-hidden">
        <div className="pointer-events-none absolute inset-0" aria-hidden
          style={{ background: "radial-gradient(60% 70% at 88% 18%, rgba(255,90,31,0.35), transparent 60%), radial-gradient(50% 60% at 70% 60%, rgba(255,45,85,0.18), transparent 65%), radial-gradient(40% 50% at 0% 0%, rgba(90,167,255,0.08), transparent 60%)" }} />
        <div className="stripes pointer-events-none absolute inset-0 [mask-image:linear-gradient(to_left,black,transparent_70%)]" aria-hidden />
        <p className="display pointer-events-none absolute -right-6 top-10 hidden select-none text-[11rem] leading-[0.85] lg:block" style={outline} aria-hidden>Every<br />fan<br />counts</p>
        <div className="relative mx-auto max-w-7xl px-4 pb-12 pt-12 lg:pt-20">
          <div className="grid items-end gap-10 lg:grid-cols-[minmax(0,1fr)_380px]">
            <div className="max-w-3xl space-y-6">
              <span className="live-badge"><span className="live-dot" aria-hidden />Live replay demo</span>
              <h1 className="display text-[3.4rem] sm:text-[5rem] lg:text-[6.2rem]">Same match.<br />Different fans.<br /><span className="bg-gradient-to-r from-accent to-accent-2 bg-clip-text text-transparent">Different needs.</span></h1>
              <p className="max-w-xl text-base leading-relaxed text-fg/90 sm:text-lg">
                Every score app shows everyone the same scorecard. {BRAND.name} works out what matters to <em>you</em>, the player you follow,
                the team you support, the history you care about, and tells you when it matters.
              </p>
              <div className="flex flex-wrap items-center gap-3">
                <button className="btn btn-primary min-h-12 rounded-full px-6 text-base" onClick={() => watch(active, null)}><Play size={16} aria-hidden fill="currentColor" />Watch as {label ?? "this fan"}</button>
                <button className="btn min-h-12 rounded-full px-6 text-base" onClick={() => demo("quick")}>90-second highlights<ChevronRight size={16} aria-hidden /></button>
              </div>
            </div>
            <ol className="grid gap-2.5" aria-label="What it does">
              {PILLARS.map(([t, d], i) => (
                <li key={t} className="flex items-center gap-4 rounded-xl border border-white/10 bg-panel/70 p-4 backdrop-blur">
                  <span className="display w-10 text-5xl text-accent">{i + 1}</span>
                  <span><span className="display block text-3xl">{t}</span><span className="text-[13px] leading-snug text-muted">{d}</span></span>
                </li>
              ))}
            </ol>
          </div>
        </div>
      </header>

      <section className="mx-auto max-w-7xl space-y-4 px-4 pb-14 pt-4" aria-labelledby="pick-title">
        <div className="flex flex-wrap items-end justify-between gap-2">
          <h2 id="pick-title" className="rail-title flex items-center gap-1">Pick a fan<ChevronRight size={24} className="text-accent" aria-hidden /></h2>
          <div className="flex items-center gap-3"><p className="text-sm text-muted">Fictional fans, real recorded matches. No account needed.</p><button className="btn btn-sm" onClick={create}><UserPlus size={14} aria-hidden />Create your own</button></div>
        </div>
        {error && <ErrorNote message={`${error}. Start the backend and reload.`} />}
        <FanCards onCreate={create} onEdit={setSetup} />
      </section>

      <Simulation />

      <section id="how" className="scroll-mt-16 border-t border-line" aria-labelledby="how-title">
        <div className="mx-auto max-w-7xl space-y-6 px-4 py-14">
          <h2 id="how-title" className="rail-title flex items-center gap-1">How it works<ChevronRight size={24} className="text-accent" aria-hidden /></h2>
          <ol className="grid gap-4 md:grid-cols-3">
            {HOW.map(([t, d], i) => (
              <li key={t} className="relative overflow-hidden rounded-xl border border-line bg-panel p-5">
                <span className="display pointer-events-none absolute -right-1 -top-3 text-[6.5rem] text-white/[0.05]" aria-hidden>0{i + 1}</span>
                <p className="tag text-accent">Step 0{i + 1}</p>
                <p className="mt-1 text-lg font-bold">{t}</p>
                <p className="mt-1.5 text-sm leading-relaxed text-muted">{d}</p>
              </li>
            ))}
          </ol>
        </div>
      </section>

      <BehindSection />

      <footer className="border-t border-line bg-sunk">
        <div className="mx-auto flex max-w-7xl flex-wrap items-center justify-between gap-2 px-4 py-6 text-xs text-muted">
          <Wordmark size="sm" />
          <span>{BRAND.disclaimer} Match data: Cricsheet (cricsheet.org), used under its licence.</span>
        </div>
      </footer>

      <Sheet open={setup !== null} onClose={() => setSetup(null)} title="Create your fan" wide>
        {setup && <CustomFanSetup id={setup} onWatch={(m) => watch(setup, m)} />}
      </Sheet>
    </div>
  );
}
