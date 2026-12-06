"use client";

// Simulation section (M7–M8 workspace, redesigned M7–M8-R as part of the single scroll page). Evaluator controls on the
// left, the fan's real app inside a phone on the right (sticky on desktop). Views share one replay cursor
// (replay-driver.ts, mounted here once) and differ only in which phones they show:
//   single       one fan's phone beside the evaluator workspace
//   compare      Same Match, Different Fans: two phones, two independent personas, one cursor and the same facts
//   traditional  a fair conventional score app beside the fan's CreaseIQ phone at the same moment
// Persona preferences and histories are independent per persona (personas.ts); switching or comparing never alters
// another persona's state. Primary controls are always visible; finer stepping and jumps sit behind "More controls".
// Below 768 px (M9.4) the two-phone views become one compact comparison (compare.tsx): one shared score, both fans side
// by side. Below 640 px the remote is one row (speed and restart behind More) sticking to the top, and an active
// walkthrough step docks at the bottom of the screen (guide.tsx), so the app between them gets the height.

import { useEffect, useRef, useState } from "react";
import { ChevronDown, ChevronsLeft, ChevronsRight, Moon, Pause, Play, RotateCcw, SkipBack, SkipForward, StepBack, StepForward, Sun } from "lucide-react";
import { aiStatusText, api, type AIStatus, type ReplayUnit } from "@/lib/api";
import { BRAND } from "@/shared/brand";
import { eventText } from "@/shared/cricket";
import { ErrorNote, ScreenContext, Segmented, Sheet, TeamBadge, useNarrow } from "@/shared/ui";
import { historyKey, usePersonas } from "@/features/f1_tracking/personas";
import { ConventionalScoreboard, Scorecard } from "@/features/f3_match/match-overview";
import Companion from "./companion";
import MobileCompare from "./compare";
import { Browse, Featured, Recommended } from "./catalogue";
import { FAN_STORY, FanAvatar, fanSummary } from "./fans";
import { currentStop, GuideDock, GuidePanel, GuideStart, leaveGuide, stopSpeed } from "./guide";
import PhoneFrame from "./phone";
import StreamView from "./stream";
import { type Driver, useReplayDriver } from "./replay-driver";
import { type Mode, useWorkspace } from "./store";

const SPEEDS = [{ value: "2000", label: "0.5×" }, { value: "1000", label: "1×" }, { value: "500", label: "2×" }, { value: "200", label: "5×" }];
const MODES: { value: Mode; label: string; short: string; hint: string }[] = [
  { value: "stream", label: "Simulated stream", short: "Stream", hint: "Integration concept on the match replay" },
  { value: "single", label: "One fan", short: "One fan", hint: "One fan's phone" },
  { value: "compare", label: "Two fans", short: "Two fans", hint: "Same match, different fans" },
  { value: "traditional", label: "Score app vs CreaseIQ", short: "Score app", hint: "Traditional vs intelligent" },
];

function Card({ title, children, right }: { title?: string; children: React.ReactNode; right?: React.ReactNode }) {
  return (
    <section className="space-y-2.5 rounded-2xl bg-panel p-4">
      {title && <div className="flex items-center justify-between gap-2"><h3 className="tag text-[15px] text-fg">{title}</h3>{right}</div>}
      {children}
    </section>
  );
}

function Progress({ d }: { d: Driver }) {
  const s = useWorkspace((x) => x.replay);
  const matchId = useWorkspace((x) => x.matchId);
  const max = d.meta?.format_config.legal_balls ?? 120;
  const cur = s?.match_id === matchId ? s : null;
  return (
    <div className="flex gap-1" aria-hidden>
      {[1, 2].map((n) => {
        const inn = cur?.innings.find((i) => i.number === n);
        const pct = inn ? Math.min(100, (inn.legal_balls / (inn.max_legal_balls || max)) * 100) : 0;
        return <div key={n} className="h-1.5 flex-1 overflow-hidden rounded-full bg-sunk"><div className="h-full rounded-full bg-accent" style={{ width: `${inn?.closed ? 100 : pct}%` }} /></div>;
      })}
    </div>
  );
}

function MoreControls({ d }: { d: Driver }) {
  const s = useWorkspace((x) => x.replay);
  const matchId = useWorkspace((x) => x.matchId);
  const [inn, setInn] = useState(1);
  const [over, setOver] = useState(1);
  const cur = s?.match_id === matchId ? s : null;
  const atStart = !cur || cur.position === 0;
  const atEnd = !cur || cur.is_final;
  const step = (u: ReplayUnit, dir: "forward" | "back") => { useWorkspace.getState().setPlaying(false); d.step(u, dir); };
  const rows: { unit: ReplayUnit; label: string }[] = [{ unit: "event", label: "Event" }, { unit: "over", label: "Over" }, { unit: "innings", label: "Innings" }];
  return (
    <div className="space-y-2.5 pt-1">
      <div className="grid grid-cols-3 gap-1.5 text-xs">
        {rows.map((r) => (
          <div key={r.unit} className="flex items-center justify-between rounded-lg bg-sunk p-1">
            <button className="btn btn-sm btn-ghost" disabled={atStart} onClick={() => step(r.unit, "back")} aria-label={`Back one ${r.label.toLowerCase()}`}>{r.unit === "event" ? <StepBack size={13} /> : <ChevronsLeft size={13} />}</button>
            <span className="font-medium text-muted">{r.label}</span>
            <button className="btn btn-sm btn-ghost" disabled={atEnd} onClick={() => step(r.unit, "forward")} aria-label={`Forward one ${r.label.toLowerCase()}`}>{r.unit === "event" ? <StepForward size={13} /> : <ChevronsRight size={13} />}</button>
          </div>
        ))}
      </div>
      <form className="flex flex-wrap items-center gap-1.5 text-xs text-muted" onSubmit={(e) => { e.preventDefault(); useWorkspace.getState().setPlaying(false); d.seek(inn, over); }}>
        Jump to innings
        <select className="input min-h-8 px-1.5" value={inn} onChange={(e) => setInn(Number(e.target.value))} aria-label="Innings">{[1, 2].map((n) => <option key={n} value={n}>{n}</option>)}</select>
        over
        <input className="input min-h-8 w-16 px-1.5" type="number" min={1} max={d.meta?.format_config.overs ?? 50} value={over} onChange={(e) => setOver(Number(e.target.value))} aria-label="Over" />
        <button className="btn btn-sm" type="submit">Go</button>
      </form>
      <p className="text-xs text-muted">A jump does not replay alerts for the skipped part: they arrive as one combined update, as they would after a long gap.</p>
    </div>
  );
}

/** Compact replay remote: what is happening now, previous ball / play-pause / next ball, progress, speed; finer
 * stepping and jumps behind "More". The same component drives every view. */
function Playback({ d }: { d: Driver }) {
  const s = useWorkspace((x) => x.replay);
  const matchId = useWorkspace((x) => x.matchId);
  const playing = useWorkspace((x) => x.playing);
  const speed = useWorkspace((x) => x.speed);
  const guide = useWorkspace((x) => x.guide);
  const [more, setMore] = useState(false);
  const phone = useNarrow(639);
  // Its height places the app's alert banner just below it on a phone (--remote-h).
  const box = useRef<HTMLElement>(null);
  useEffect(() => {
    const el = box.current, root = document.documentElement;
    if (!el) return;
    const ro = new ResizeObserver(() => root.style.setProperty("--remote-h", `${el.offsetHeight}px`));
    ro.observe(el);
    return () => { ro.disconnect(); root.style.removeProperty("--remote-h"); };
  }, []);
  const cur = s?.match_id === matchId ? s : null;
  const atStart = !cur || cur.position === 0;
  const atEnd = !cur || cur.is_final;
  const ball = (dir: "forward" | "back") => { useWorkspace.getState().setPlaying(false); d.step("delivery", dir); };
  // Free play and the walkthrough never run at once. Inside a walkthrough stop that plays to a moment, Play resumes
  // that stop; anywhere else, starting free play leaves the walkthrough.
  const toggle = () => {
    const ws = useWorkspace.getState();
    if (playing) { ws.setPlaying(false); return; }
    const stop = currentStop();
    const to = stop?.play?.to ?? stop?.absence?.to;
    if (to !== undefined && ws.position < to) { ws.playTo(to, stopSpeed(stop ?? {})); return; }
    if (stop) leaveGuide();
    ws.setPlaying(true);
  };
  const restart = () => { leaveGuide(); useWorkspace.getState().setPlaying(false); useWorkspace.getState().setPosition(0); };
  const speedLabel = SPEEDS.find((x) => x.value === String(speed))?.label ?? "1×";
  const nextSpeed = () => { const i = SPEEDS.findIndex((x) => x.value === String(speed)); useWorkspace.getState().setSpeed(Number(SPEEDS[(i + 1) % SPEEDS.length].value)); };
  return (
    <section ref={box} className="space-y-2 rounded-2xl bg-panel/95 p-2 shadow-lg shadow-black/30 backdrop-blur sm:space-y-2.5 sm:p-3" aria-label="Replay controls">
      <div className="flex items-center gap-1">
        <button className="btn btn-ghost h-9 w-9 shrink-0 px-0 max-sm:hidden" disabled={atStart} onClick={restart} aria-label="Restart match" title="Restart match"><RotateCcw size={16} /></button>
        <button className="btn btn-ghost h-10 w-10 shrink-0 px-0 sm:h-9 sm:w-9" disabled={atStart} onClick={() => ball("back")} aria-label="Previous ball" title="Previous ball"><SkipBack size={17} /></button>
        <button className="btn btn-primary h-11 w-11 shrink-0 rounded-full px-0 sm:h-12 sm:w-12" onClick={toggle} disabled={atEnd && !playing} aria-label={playing ? "Pause" : "Play"}>
          {playing ? <Pause size={18} fill="currentColor" /> : <Play size={18} fill="currentColor" className="translate-x-px" />}
        </button>
        <button className="btn btn-ghost h-10 w-10 shrink-0 px-0 sm:h-9 sm:w-9" disabled={atEnd} onClick={() => ball("forward")} aria-label="Next ball" title="Next ball"><SkipForward size={17} /></button>
        <div className="min-w-0 flex-1 pl-1 sm:pl-1.5">
          <p className="tag text-[11px] text-accent">{playing ? (guide !== null ? "Walkthrough playing" : "Playing") : "Paused"}</p>
          <p className="line-clamp-2 text-[12.5px] font-medium leading-snug sm:text-[13px]" title={cur ? eventText(cur) : undefined}>{cur ? eventText(cur, phone) : "Loading…"}</p>
        </div>
        <button className="btn btn-ghost h-10 min-w-10 shrink-0 px-1.5 text-xs sm:hidden" onClick={nextSpeed} aria-label={`Playback speed ${speedLabel}, change`} title="Playback speed">{speedLabel}</button>
        <button className="btn btn-ghost h-10 w-9 shrink-0 px-0 sm:hidden" aria-expanded={more} onClick={() => setMore(!more)} aria-label="More replay controls"><ChevronDown size={16} className={more ? "rotate-180" : ""} aria-hidden /></button>
      </div>
      <Progress d={d} />
      <div className="flex items-center justify-between gap-2 max-sm:hidden">
        <Segmented label="Playback speed" size="sm" value={String(speed)} options={SPEEDS} onChange={(v) => useWorkspace.getState().setSpeed(Number(v))} />
        <button className="inline-flex items-center gap-0.5 text-xs font-semibold text-muted hover:text-fg" aria-expanded={more} onClick={() => setMore(!more)}>More<ChevronDown size={13} className={more ? "rotate-180" : ""} aria-hidden /></button>
      </div>
      {more && <button className="btn btn-sm w-full sm:hidden" disabled={atStart} onClick={restart}><RotateCcw size={13} aria-hidden />Restart match</button>}
      {more && <MoreControls d={d} />}
      {d.error && <ErrorNote message={d.error} />}
    </section>
  );
}

function Absence({ personaId, compact = false }: { personaId: string; compact?: boolean }) {
  const matchId = useWorkspace((s) => s.matchId);
  const position = useWorkspace((s) => s.position);
  const label = usePersonas((s) => s.personas[personaId]?.label ?? personaId);
  const h = usePersonas((s) => s.history[historyKey(personaId, matchId)]);
  const away = h?.awayFrom !== null && h?.awayFrom !== undefined && !h.returning;
  const { leave, comeBack } = usePersonas.getState();
  return away
    ? <button className={`btn btn-primary whitespace-nowrap ${compact ? "btn-sm shrink-0" : "w-full"}`} onClick={() => comeBack(personaId, matchId)}><Sun size={13} aria-hidden />{compact ? "Come back" : `${label} comes back`}</button>
    : <button className={`btn whitespace-nowrap ${compact ? "btn-sm shrink-0" : "w-full"}`} onClick={() => leave(personaId, matchId, position)}><Moon size={13} aria-hidden />{compact ? "Step away" : `${label} steps away`}</button>;
}

function FanPicker({ slot }: { slot: "active" | "compare" }) {
  const order = usePersonas((s) => s.order);
  const personas = usePersonas((s) => s.personas);
  const value = useWorkspace((s) => s[slot]);
  const other = useWorkspace((s) => (slot === "active" ? s.compare : s.active));
  const set = (id: string) => (slot === "active" ? useWorkspace.getState().setPersonas(id) : useWorkspace.getState().setPersonas(other, id));
  return (
    <div className="flex flex-wrap gap-1" role="radiogroup" aria-label={slot === "active" ? "Fan" : "Second fan"}>
      {order.filter((id) => slot === "active" || id !== other).map((id) => (
        <button key={id} role="radio" aria-checked={id === value} onClick={() => set(id)} title={personas[id]?.label}
          className={`rounded-full p-0.5 ${id === value ? "ring-2 ring-accent" : "opacity-60 hover:opacity-100"}`}>
          <FanAvatar id={id} label={personas[id]?.label ?? id} size="sm" />
        </button>
      ))}
    </div>
  );
}

function FanHeader({ personaId, slot, compact = false }: { personaId: string; slot: "active" | "compare"; compact?: boolean }) {
  const p = usePersonas((s) => s.personas[personaId]);
  const names = usePersonas((s) => s.names);
  if (!p) return null;
  // Above a two-phone view: one short block (name, fan switch, what they follow), so the phones get the height.
  if (compact) return (
    <div className="flex min-w-0 items-start gap-2.5">
      <FanAvatar id={personaId} label={p.label} size="md" />
      <div className="min-w-0 flex-1">
        <div className="flex flex-wrap items-center gap-x-2"><span className="text-base font-bold leading-tight">{p.label}</span><FanPicker slot={slot} /></div>
        <p className="text-[11px] leading-snug text-muted first-letter:uppercase max-sm:hidden">{fanSummary(p, names)}</p>
      </div>
    </div>
  );
  return (
    <div className="flex min-w-0 items-start gap-3">
      <FanAvatar id={personaId} label={p.label} size="lg" />
      <div className="min-w-0 flex-1 space-y-1">
        <p className="leading-tight"><span className="text-base font-bold">{p.label}</span> <span className={compact ? "block text-xs text-muted" : "text-[13px] text-muted"}>{FAN_STORY[personaId]?.who ?? "Your own fan"}</span></p>
        {!compact && <p className="text-xs leading-snug text-muted first-letter:uppercase">{fanSummary(p, names)}</p>}
        <FanPicker slot={slot} />
      </div>
    </div>
  );
}

function MatchCard({ d }: { d: Driver }) {
  const matchId = useWorkspace((s) => s.matchId);
  const active = useWorkspace((s) => s.active);
  const prefs = usePersonas((s) => s.personas[active]);
  const [open, setOpen] = useState(false);
  const m = d.meta?.match;
  const pick = (id: string) => { useWorkspace.getState().setGuide(null); useWorkspace.getState().setMatch(id); setOpen(false); };
  return (
    <Card title="Match" right={<button className="link text-xs max-sm:-my-2 max-sm:px-2 max-sm:py-3" onClick={() => setOpen(true)}>Change</button>}>
      {m ? (
        <div className="flex items-center gap-2.5">
          <span className="flex flex-col gap-1"><TeamBadge id={m.team1.team_id} name={m.team1.name} /><TeamBadge id={m.team2.team_id} name={m.team2.name} /></span>
          <span className="min-w-0 text-xs"><span className="block text-sm font-semibold leading-snug">{m.team1.name} v {m.team2.name}</span>
            <span className="text-muted">{m.competition_id.toUpperCase()} · {m.start_date} · {m.venue_name}</span></span>
        </div>
      ) : <p className="text-xs text-muted">Loading…</p>}
      <p className="text-xs text-muted">A recorded match replayed ball by ball. Nothing after the current ball is known, including the result.</p>
      <Sheet open={open} onClose={() => setOpen(false)} title="Choose a replay" wide>
        <div className="space-y-5">
          {prefs && (prefs.players.length > 0 || prefs.teams.length > 0) && <section className="space-y-2"><p className="label">Recommended for {prefs.label}</p><Recommended prefs={prefs} onPick={pick} current={matchId} /></section>}
          <section className="space-y-2"><p className="label">Featured</p><Featured onPick={pick} current={matchId} /></section>
          <section className="space-y-2"><p className="label">All replays</p><Browse onPick={pick} current={matchId} /></section>
        </div>
      </Sheet>
    </Card>
  );
}

function ScorecardCard() {
  const s = useWorkspace((x) => x.replay);
  const matchId = useWorkspace((x) => x.matchId);
  const [open, setOpen] = useState(false);
  const cur = s?.match_id === matchId ? s : null;
  return (
    <section className="rounded-2xl bg-panel">
      <button className="flex w-full items-center justify-between p-4 text-left" aria-expanded={open} onClick={() => setOpen(!open)}>
        <span><span className="block text-sm font-bold">Full scorecard</span><span className="text-xs text-muted">The conventional view at this moment, for reference</span></span>
        <ChevronDown size={16} className={`text-muted ${open ? "rotate-180" : ""}`} aria-hidden />
      </button>
      {open && <div className="px-4 pb-4">{cur ? <Scorecard s={cur} /> : <p className="text-xs text-muted">Loading…</p>}</div>}
    </section>
  );
}

function AIStatusNote() {
  const [ai, setAi] = useState<AIStatus | null>(null);
  useEffect(() => { api<AIStatus>("/api/ai/status").then(setAi).catch(() => setAi(null)); }, []);
  return (
    <p className="text-xs text-muted">
      AI: {ai ? aiStatusText(ai) : "…"}.{" "}
      <a className="link inline-flex min-h-11 items-center sm:min-h-0" href="#behind" onClick={() => useWorkspace.getState().setBehind(true)}>How it works</a>
    </p>
  );
}

/** A fair conventional score app: same facts at the same moment, no personalisation. */
function ScoreApp() {
  const s = useWorkspace((x) => x.replay);
  const matchId = useWorkspace((x) => x.matchId);
  const cur = s?.match_id === matchId ? s : null;
  return (
    <ScreenContext.Provider value>
      <section className="flex h-full flex-col bg-bg" aria-label="Conventional score app">
        <header className="border-b border-line bg-panel px-3 py-2.5 text-sm font-bold">Scores</header>
        <div className="no-scrollbar min-h-0 flex-1 overflow-y-auto overscroll-contain p-2.5">{cur ? <ConventionalScoreboard s={cur} /> : <p className="text-xs text-muted">Loading…</p>}</div>
      </section>
    </ScreenContext.Provider>
  );
}

/** Supporting cards below the remote: step away (one-fan view), match, scorecard, AI status. */
function RestCards({ single, d }: { single: boolean; d: Driver }) {
  const active = useWorkspace((s) => s.active);
  return (
    <>
      {single && <Card title="Step away and come back"><p className="text-[13px] text-muted">Put the phone down, let the match run on, then come back to a personal catch-up.</p><Absence personaId={active} /></Card>}
      <MatchCard d={d} />
      <ScorecardCard />
      <AIStatusNote />
    </>
  );
}

/** One fan. From 1280 px: walkthrough | phone | fan and controls. From 768 px: a control column (fan, remote,
 * walkthrough, the rest) beside the phone. Both fit one screen height (.stage-h) and each side column scrolls on its own
 * if it runs long. Below 768 px the column dissolves (display: contents) and the pieces stack in reading order: fan,
 * sticky remote, phone, walkthrough, the rest. The walkthrough renders in one place per breakpoint. */
function SingleLayout({ d }: { d: Driver }) {
  const active = useWorkspace((s) => s.active);
  const phoneSized = useNarrow(639);
  const stacked = useNarrow();
  const narrow = "mx-auto w-full max-w-xl md:max-w-none";
  // Below 768 px: the remote sticks only while the app is on screen (it is bounded by the block it shares with the
  // app), so it never pins over the demo controls further down. On a phone the app header is the fan's identity.
  if (stacked) return (
    <div className="mx-auto flex w-full max-w-xl flex-col gap-3">
      {!phoneSized && <Card><FanHeader personaId={active} slot="active" compact /></Card>}
      <div>
        <div className="sticky top-0 z-50 sm:top-[4.5rem]"><Playback d={d} /></div>
        <div className="mt-3 flex justify-center"><PhoneFrame label="The fan's phone"><Companion key={active} personaId={active} /></PhoneFrame></div>
      </div>
      <span className="max-sm:hidden"><GuidePanel /></span><GuideStart />
      <RestCards single d={d} />
    </div>
  );
  return (
    <div className="flex flex-col gap-4 md:grid md:grid-cols-[minmax(260px,300px)_minmax(0,1fr)] md:items-start md:gap-8 lg:grid-cols-[minmax(300px,340px)_minmax(0,1fr)] xl:grid-cols-[minmax(0,1fr)_auto_minmax(0,1fr)] xl:gap-12">
      <div className="hidden [scrollbar-width:thin] xl:col-start-1 xl:row-start-1 xl:flex xl:flex-col xl:gap-3 xl:stage-h xl:overflow-y-auto xl:overscroll-contain">
        <GuidePanel /><GuideStart />
      </div>
      <div className="flex justify-center max-md:order-3 md:col-start-2 md:row-start-1">
        <PhoneFrame label="The fan's phone"><Companion key={active} personaId={active} /></PhoneFrame>
      </div>
      <div className="flex flex-col gap-3 [scrollbar-width:thin] max-md:contents md:col-start-1 md:row-start-1 md:stage-h md:overflow-y-auto md:overscroll-contain md:pr-1 xl:col-start-3">
        <div className={`max-md:order-1 ${narrow}`}><Card><FanHeader personaId={active} slot="active" compact={phoneSized} /></Card></div>
        <div className={`sticky top-[4.5rem] z-50 max-sm:top-0 max-md:order-2 md:static ${narrow}`}><Playback d={d} /></div>
        <div className={`max-md:order-4 xl:hidden ${narrow}`}><span className="max-sm:hidden"><GuidePanel /></span><GuideStart /></div>
        <div className={`space-y-3 max-md:order-5 ${narrow}`}><RestCards single d={d} /></div>
      </div>
    </div>
  );
}

/** Two phones (Two fans, Score app vs CreaseIQ). Desktop: a control column on the left (remote, walkthrough, match),
 * the two phones on the right, each with a compact fan header; one screen height. Below 1024 px: sticky remote,
 * walkthrough, phones, the rest; below 768 px one phone at a time. */
function DualLayout({ d, mode }: { d: Driver; mode: "compare" | "traditional" | "stream" }) {
  const active = useWorkspace((s) => s.active);
  const compare = useWorkspace((s) => s.compare);
  const narrowScreen = useNarrow();
  const phoneSized = useNarrow(639);
  const labelA = usePersonas((s) => s.personas[active]?.label ?? active);
  const labelB = usePersonas((s) => s.personas[compare]?.label ?? compare);
  const right = mode === "compare" ? labelB : labelA;
  const fanOf = (i: number) => (i === 0 || mode === "traditional" ? active : compare);
  const narrow = "mx-auto w-full max-w-xl lg:max-w-none";
  if (narrowScreen) return (
    <div className="mx-auto flex w-full max-w-xl flex-col gap-3">
      {mode === "stream" && <Card><FanHeader personaId={active} slot="active" compact /></Card>}
      <div>
        <div className="sticky top-0 z-50 sm:top-[4.5rem]"><Playback d={d} /></div>
        <div className="mt-3">{mode === "stream" ? <StreamView /> : <MobileCompare mode={mode} />}</div>
      </div>
      <span className="max-sm:hidden"><GuidePanel /></span><GuideStart />
      <RestCards single={false} d={d} />
    </div>
  );
  return (
    <div className="flex flex-col gap-4 lg:grid lg:grid-cols-[minmax(300px,360px)_minmax(0,1fr)] lg:items-start lg:gap-10 xl:gap-14">
      <div className="flex flex-col gap-3 max-lg:contents lg:stage-h lg:overflow-y-auto lg:overscroll-contain lg:pr-1 [scrollbar-width:thin]">
        {mode === "stream" && <div className={`max-lg:order-1 ${narrow}`}><Card><FanHeader personaId={active} slot="active" compact={phoneSized} /></Card></div>}
        <div className={`sticky top-[4.5rem] z-50 max-sm:top-0 max-lg:order-1 lg:static ${narrow}`}><Playback d={d} /></div>
        <div className={`max-lg:order-2 max-sm:order-5 ${narrow}`}><span className="max-sm:hidden"><GuidePanel /></span><GuideStart /></div>
        <div className={`space-y-3 max-lg:order-4 ${narrow}`}><RestCards single={false} d={d} /></div>
      </div>
      <div className="space-y-3 max-lg:order-3">
        {mode === "stream" ? <StreamView /> : <>
        <div className="grid grid-cols-2 justify-items-center gap-6 xl:gap-10">
          {[0, 1].map((i) => (
            <div key={i} className="flex w-full flex-col items-center gap-2.5">
              <div className="flex min-h-[3.5rem] w-full max-w-[400px] items-start justify-between gap-2">
                {mode === "traditional" && i === 0
                  ? <div><p className="text-base font-bold">A conventional score app</p><p className="text-xs text-muted">Score, ball by ball, scorecard. Same moment, same data.</p></div>
                  : <><FanHeader personaId={fanOf(i)} slot={i === 0 || mode === "traditional" ? "active" : "compare"} compact />
                    {mode === "compare" && <Absence personaId={fanOf(i)} compact />}</>}
              </div>
              <PhoneFrame size="md" label={i === 0 ? (mode === "compare" ? labelA + "'s phone" : "Conventional score app") : right + "'s phone"}>
                {mode === "traditional" && i === 0 ? <ScoreApp /> : <Companion key={fanOf(i)} personaId={fanOf(i)} />}
              </PhoneFrame>
            </div>
          ))}
        </div></>}
      </div>
    </div>
  );
}

export default function Simulation() {
  const d = useReplayDriver();
  const mode = useWorkspace((s) => s.mode);
  const active = useWorkspace((s) => s.active);
  const order = usePersonas((s) => s.order);
  const label = usePersonas((s) => s.personas[active]?.label);
  const guide = useWorkspace((s) => s.guide);
  const narrowView = useNarrow(639);
  // A deleted or unknown persona falls back to the first available one.
  useEffect(() => { if (order.length && !order.includes(active)) useWorkspace.getState().setPersonas(order[0]); }, [order, active]);
  return (
    <section id="simulation" className={`relative snap-start scroll-mt-16 border-t border-line bg-sunk py-4 md:min-h-[calc(100dvh-4rem)] max-sm:scroll-mt-0 ${guide !== null ? "max-sm:pb-[calc(var(--dock-h,0px)+1rem)]" : ""}`} aria-labelledby="sim-title">
      <div className="mx-auto max-w-7xl space-y-3 px-4 sm:space-y-4">
        <div className="flex flex-wrap items-center sm:min-h-14 justify-between gap-x-6 gap-y-2 sm:gap-y-3">
          <div className="flex flex-wrap items-center gap-x-4 gap-y-1">
            <span className="live-badge"><span className="live-dot" aria-hidden />Live replay</span>
            {guide !== null && <span className="rounded-full bg-accent/15 px-2.5 py-1 text-xs font-semibold text-accent">Set by the tour, step {guide + 1}</span>}
            <h2 id="sim-title" className="display text-[1.75rem] max-sm:sr-only sm:text-[2.2rem]">
              {mode === "single" ? <>The match on {label ? `${label}'s` : "a fan's"} phone</> : mode === "compare" ? "Same match, two fans" : mode === "stream" ? <>Simulated live stream{label ? ` · ${label}` : ""}</> : "Score app vs CreaseIQ"}
            </h2>
          </div>
          <div className="max-sm:w-full"><Segmented label="View" value={mode} options={MODES} fill={narrowView} onChange={(m) => useWorkspace.getState().setMode(m)} /></div>
        </div>
        {mode === "single" ? <SingleLayout d={d} /> : <DualLayout d={d} mode={mode} />}
        <p className="text-xs leading-4 text-muted md:truncate">The phone runs the real {BRAND.name} app on a recorded match; alerts stay inside the app. {BRAND.disclaimer}</p>
      </div>
      {narrowView && <GuideDock />}
    </section>
  );
}
