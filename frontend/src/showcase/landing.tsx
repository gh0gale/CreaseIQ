"use client";

// The showcase as one continuous page (M7–M8-R), route /. The evaluator journey in reading order:
//   1. the problem, told through fans (#fans): same match, different fans, different needs; pick or create a fan
//   2. the solution (#simulation): that fan's real app in a phone, driven by the replay controls beside it, with
//      Two fans and Score app vs CreaseIQ views
//   3. how it works (#how) and, on request, Behind the Intelligence (#behind)
// Choosing a fan only selects which persona the simulation shows; its preferences are the persona's own.

import { useEffect, useState } from "react";
import { ChevronDown, ChevronRight, Play, UserPlus } from "lucide-react";
import { aiStatusText, api, type AIStatus, type DatasetInfo, type PresetPersona } from "@/lib/api";
import { BRAND } from "@/shared/brand";
import { ErrorNote, ServerStarting, Sheet, Wordmark } from "@/shared/ui";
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
  ["Fans are inputs, not scripts", "A fan is only a set of preferences. Nothing is written per fan: create your own and the same system builds a new feed for it."],
];

const millions = (n: number) => (n >= 1e6 ? `${(n / 1e6).toFixed(1)} million` : n.toLocaleString());

/** Says what the page is (an interactive demo of a working prototype, not a released app), how to use it, and that the
 * engine behind it is real, with figures read live from the running backend (/api/dataset, /api/ai/status). */
function AboutDemo({ ds, ai, onTour, onPipeline }: { ds: DatasetInfo | null; ai: AIStatus | null; onTour: () => void; onPipeline: () => void }) {
  const years = ds?.competitions.map((c) => `${c.competition_id === "ipl" ? "IPL" : c.competition_id.toUpperCase()} ${c.first_match.slice(0, 4)}–${c.last_match.slice(0, 4)}`).join(" · ");
  const aiOn = !!ai && ai.enabled && ai.configured && !ai.mock && (ai.generation ?? "enabled") === "enabled";
  const facts: [string, string][] = ds ? [
    [ds.counts.matches.toLocaleString(), "Matches"],
    [millions(ds.counts.deliveries), "Balls"],
    [ds.counts.players.toLocaleString(), "Players"],
  ] : [["…", "Matches"], ["…", "Balls"], ["…", "Players"]];
  const steps: { n: number; title: string; sub: string; go: () => void; primary?: boolean }[] = [
    { n: 1, title: "Pick a fan", sub: "Or create your own", go: () => scrollTo("pick-title") },
    { n: 2, title: "Watch the match replay", sub: "Then start the 90-second highlights", go: onTour, primary: true },
    { n: 3, title: "Open the pipeline", sub: "See how any insight was made", go: onPipeline },
  ];
  return (
    <section className="relative overflow-hidden border-y border-white/5 bg-sunk/70" aria-labelledby="about-title">
      <div className="stripes pointer-events-none absolute inset-0 [mask-image:linear-gradient(to_right,black,transparent_60%)]" aria-hidden />
      <div className="relative mx-auto max-w-7xl space-y-7 px-4 py-10">
        <div className="grid items-end gap-8 lg:grid-cols-[minmax(0,1fr)_auto]">
          <div className="max-w-xl space-y-3">
            <p className="tag text-accent">About this demo</p>
            <h2 id="about-title" className="display text-[2.6rem] sm:text-[3.2rem]">Real engine.<br />Replayed match.</h2>
            <p className="text-[15px] leading-relaxed text-fg/80">
              {BRAND.name} is a working prototype, not a released app. A real recorded match replays ball by ball as if it were live,
              and the phone shows what each fan would see. Only the clock is simulated.
            </p>
          </div>
          <div className="space-y-2">
            <dl className="flex divide-x divide-white/10" aria-label="Running on">
              {facts.map(([v, t]) => (
                <div key={t} className="px-4 first:pl-0 last:pr-0 sm:px-5">
                  <dd className="display text-[2rem] text-fg min-[400px]:text-[2.6rem] sm:text-5xl">{v}</dd>
                  <dt className="tag mt-1 text-muted">{t}</dt>
                </div>
              ))}
            </dl>
            <p className="max-w-md text-xs leading-relaxed text-muted">
              Cricsheet ball-by-ball data{years ? `: ${years}` : ""}. Every figure is computed live
              {ai ? (aiOn ? `; ${ai.provider[0].toUpperCase()}${ai.provider.slice(1)} words the explanations from those facts.` : `; AI ${aiStatusText(ai)}.`) : "."}
            </p>
          </div>
        </div>
        <ol className="grid gap-3 md:grid-cols-3" aria-label="How to use this demo">
          {steps.map((s) => (
            <li key={s.n}>
              <button onClick={s.go}
                className={`group flex w-full items-center gap-4 rounded-xl border p-4 text-left transition-colors ${s.primary ? "border-accent/60 bg-gradient-to-r from-accent/25 to-accent-2/10 hover:border-accent" : "border-white/10 bg-panel/70 hover:border-white/30"}`}>
                <span className="display w-8 text-5xl text-accent">{s.n}</span>
                <span className="min-w-0 flex-1"><span className="block font-bold leading-tight">{s.title}</span><span className="text-[13px] text-muted">{s.sub}</span></span>
                {s.primary ? <span className="flex h-10 w-10 shrink-0 items-center justify-center rounded-full bg-accent text-white"><Play size={15} aria-hidden fill="currentColor" /></span>
                  : <ChevronRight size={20} className="shrink-0 text-muted transition-transform group-hover:translate-x-0.5 group-hover:text-fg" aria-hidden />}
              </button>
            </li>
          ))}
        </ol>
      </div>
    </section>
  );
}

function BehindSection() {
  const open = useWorkspace((s) => s.behind);
  return (
    <section id="behind" className="scroll-mt-16 border-t border-line" aria-labelledby="behind-title">
      <div className="mx-auto max-w-7xl space-y-5 px-4 py-14">
        <div className="flex flex-wrap items-end justify-between gap-3">
          <div className="space-y-1">
            <p className="tag text-accent">For evaluators</p>
            <h2 id="behind-title" className="rail-title">Behind the intelligence</h2>
            <p className="max-w-2xl text-sm text-muted">Follow one ball from raw data to the card on the fan&apos;s phone, with live values from the running system. Click a step, move the ball or switch fan to watch it change.</p>
          </div>
          <button className="btn rounded-full px-4" aria-expanded={open} onClick={() => useWorkspace.getState().setBehind(!open)}>{open ? "Hide" : "Open"} the pipeline<ChevronDown size={16} className={`transition-transform ${open ? "rotate-180" : ""}`} aria-hidden /></button>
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
  const [ds, setDs] = useState<DatasetInfo | null>(null);
  const [ai, setAi] = useState<AIStatus | null>(null);
  useEffect(() => {
    api<DatasetInfo>("/api/dataset").then(setDs).catch(() => setDs(null));
    api<AIStatus>("/api/ai/status").then(setAi).catch(() => setAi(null));
  }, []);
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
  const openPipeline = () => { useWorkspace.getState().setBehind(true); setTimeout(() => scrollTo("behind"), 60); };
  // Shows the simulated stream (the eye-catching default view) without starting a tour; the tour starts from the panel beside it.
  const showReplay = () => { const ws = useWorkspace.getState(); if (ws.guide === null) ws.setMode("stream"); setTimeout(() => scrollTo("simulation"), 60); };
  const demo = (tour: "full" | "quick") => { startGuide(tour); setTimeout(() => scrollTo("simulation"), 60); };
  return (
    <div className="min-h-dvh">
      <ServerStarting />
      <nav className="top-0 z-40 border-b sm:sticky border-white/5 bg-bg/85 backdrop-blur-md" aria-label="Page">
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
              <span className="live-badge"><span className="live-dot" aria-hidden />Working prototype · Interactive demo</span>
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

      <AboutDemo ds={ds} ai={ai} onTour={showReplay} onPipeline={openPipeline} />

      <section className="mx-auto max-w-7xl space-y-4 px-4 pb-14 pt-10" aria-labelledby="pick-title">
        <div className="flex flex-wrap items-end justify-between gap-2">
          <h2 id="pick-title" className="rail-title flex items-center gap-1">Pick a fan<ChevronRight size={24} className="text-accent" aria-hidden /></h2>
          <div className="flex items-center gap-3"><p className="text-sm text-muted">Fictional fans, real recorded matches. No account needed.</p><button className="btn btn-sm max-md:hidden" onClick={create}><UserPlus size={14} aria-hidden />Create your own</button></div>
        </div>
        {error && <ErrorNote message={`${error.replace(/.$/, "")}. Reload the page to try again.`} />}
        <FanCards onCreate={create} onEdit={setSetup} />
      </section>

      <Simulation />

      <section id="how" className="scroll-mt-16 border-t border-line" aria-labelledby="how-title">
        <div className="mx-auto max-w-7xl space-y-6 px-4 py-14">
          <div className="space-y-1">
            <h2 id="how-title" className="rail-title flex items-center gap-1">How it works: what is real<ChevronRight size={24} className="text-accent" aria-hidden /></h2>
            <p className="max-w-3xl text-sm text-muted">The demo simulates the match clock, not the intelligence. The data pipeline, statistics, reliability checks, personal ranking and grounded AI are the real system, running on every ball. The same engine would serve a live data feed.</p>
          </div>
          <ol className="grid gap-4 md:grid-cols-2 lg:grid-cols-4">
            {HOW.map(([t, d], i) => (
              <li key={t} className="relative overflow-hidden rounded-xl border border-line bg-panel p-5">
                <span className="display pointer-events-none absolute -right-1 -top-3 text-[6.5rem] text-white/[0.05]" aria-hidden>0{i + 1}</span>
                <p className="tag text-accent">Step 0{i + 1}</p>
                <p className="mt-1 text-lg font-bold">{t}</p>
                <p className="mt-1.5 text-sm leading-relaxed text-muted">{d}</p>
              </li>
            ))}
          </ol>
          <button className="btn rounded-full px-4" onClick={openPipeline}>See the pipeline for the current ball<ChevronRight size={16} aria-hidden /></button>
        </div>
      </section>

      <BehindSection />

      <footer className="border-t border-line bg-sunk">
        <div className="mx-auto flex max-w-7xl flex-wrap items-center justify-between gap-2 px-4 py-6 text-xs text-muted">
          <Wordmark size="sm" />
          <div className="flex flex-wrap items-center gap-x-4 gap-y-2">
            <span>{BRAND.disclaimer} Match data: Cricsheet (cricsheet.org), used under its licence.</span>
            <a href={BRAND.repo} target="_blank" rel="noopener noreferrer" aria-label="Source code on GitHub (opens in a new tab)"
              className="inline-flex min-h-8 items-center gap-1.5 rounded text-muted transition-colors hover:text-fg focus-visible:text-fg">
              <GitHubMark />Source code
            </a>
          </div>
        </div>
      </footer>

      <Sheet open={setup !== null} onClose={() => setSetup(null)} title="Create your fan" wide>
        {setup && <CustomFanSetup id={setup} onWatch={(m) => watch(setup, m)} />}
      </Sheet>
    </div>
  );
}

/** GitHub's mark (Octicons, MIT), inline so the footer needs no extra icon dependency. */
function GitHubMark() {
  return (
    <svg viewBox="0 0 16 16" width="14" height="14" fill="currentColor" aria-hidden>
      <path d="M8 0C3.58 0 0 3.58 0 8c0 3.54 2.29 6.53 5.47 7.59.4.07.55-.17.55-.38 0-.19-.01-.82-.01-1.49-2.01.37-2.53-.49-2.69-.94-.09-.23-.48-.94-.82-1.13-.28-.15-.68-.52-.01-.53.63-.01 1.08.58 1.23.82.72 1.21 1.87.87 2.33.66.07-.52.28-.87.51-1.07-1.78-.2-3.64-.89-3.64-3.95 0-.87.31-1.59.82-2.15-.08-.2-.36-1.02.08-2.12 0 0 .67-.21 2.2.82.64-.18 1.32-.27 2-.27.68 0 1.36.09 2 .27 1.53-1.04 2.2-.82 2.2-.82.44 1.1.16 1.92.08 2.12.51.56.82 1.27.82 2.15 0 3.07-1.87 3.75-3.65 3.95.29.25.54.73.54 1.48 0 1.07-.01 1.93-.01 2.2 0 .21.15.46.55.38A8.013 8.013 0 0016 8c0-4.42-3.58-8-8-8z" />
    </svg>
  );
}
