"use client";

// Evaluator workspace (M7–M8), route /experience. Evaluator controls on the left (a drawer on mobile), the actual fan
// companion on the right. Views share one replay cursor (replay-driver.ts) and differ only in what they place beside
// the companion:
//   companion    one fan's companion
//   compare      Same Match, Different Fans: two independent personas, one cursor, the same facts
//   traditional  a conventional scoreboard beside the companion at the same moment
//   behind       Behind the Intelligence beside the companion
// Persona preferences and histories are independent per persona (personas.ts); switching or comparing never alters
// another persona's state.

import { useEffect, useState } from "react";
import Link from "next/link";
import { ChevronsLeft, ChevronsRight, Columns2, Cpu, LayoutList, Moon, Pause, Play, Rewind, Settings2, SkipBack, SkipForward, Smartphone,
  StepBack, StepForward, Sun, UserPlus } from "lucide-react";
import { api, type AIStatus, type PresetPersona, type ReplayUnit } from "@/lib/api";
import { BRAND } from "@/shared/brand";
import { eventText } from "@/shared/cricket";
import { ErrorNote, Segmented, Sheet, TeamBadge, Wordmark } from "@/shared/ui";
import { historyKey, usePersonas } from "@/features/f1_tracking/personas";
import { ConventionalScoreboard } from "@/features/f3_match/match-overview";
import Companion from "./companion";
import Behind from "./behind";
import { Browse, Featured } from "./catalogue";
import { GuidePanel, MORE, startGuide } from "./guide";
import { type Driver, useReplayDriver } from "./replay-driver";
import { type Mode, useWorkspace } from "./store";

const SPEEDS = [{ value: "2000", label: "0.5×" }, { value: "1000", label: "1×" }, { value: "500", label: "2×" }, { value: "200", label: "5×" }, { value: "80", label: "Fast" }];
const MODES: { value: Mode; label: string; hint: string }[] = [
  { value: "companion", label: "Companion", hint: "One fan's experience" },
  { value: "compare", label: "Two fans", hint: "Same match, different fans" },
  { value: "traditional", label: "vs Scorecard", hint: "Traditional vs intelligent" },
  { value: "behind", label: "Behind", hint: "Behind the intelligence" },
];
const MODE_ICON: Record<Mode, typeof Smartphone> = { companion: Smartphone, compare: Columns2, traditional: LayoutList, behind: Cpu };

function Panel({ title, children, right }: { title: string; children: React.ReactNode; right?: React.ReactNode }) {
  return (
    <section className="space-y-2">
      <div className="flex items-center justify-between"><h2 className="label">{title}</h2>{right}</div>
      {children}
    </section>
  );
}

function ReplayControls({ d }: { d: Driver }) {
  const s = useWorkspace((x) => x.replay);
  const matchId = useWorkspace((x) => x.matchId);
  const playing = useWorkspace((x) => x.playing);
  const speed = useWorkspace((x) => x.speed);
  const meta = d.meta;
  const [inn, setInn] = useState(1);
  const [over, setOver] = useState(1);
  const cur = s?.match_id === matchId ? s : null;
  const atStart = !cur || cur.position === 0;
  const atEnd = !cur || cur.is_final;
  const step = (u: ReplayUnit, dir: "forward" | "back") => { useWorkspace.getState().setPlaying(false); d.step(u, dir); };
  const rows: { unit: ReplayUnit; label: string }[] = [{ unit: "event", label: "Event" }, { unit: "delivery", label: "Ball" }, { unit: "over", label: "Over" }, { unit: "innings", label: "Innings" }];
  return (
    <div className="space-y-2.5">
      <div className="flex items-center gap-1.5">
        <button className="btn btn-sm" onClick={() => { useWorkspace.getState().setPlaying(false); useWorkspace.getState().setPosition(0); }} disabled={atStart} aria-label="Restart replay" title="Restart"><Rewind size={14} /></button>
        <button className="btn flex-1" onClick={() => useWorkspace.getState().setPlaying(!playing)} disabled={atEnd && !playing} aria-label={playing ? "Pause" : "Play"}>
          {playing ? <><Pause size={15} aria-hidden />Pause</> : <><Play size={15} aria-hidden />Play</>}
        </button>
      </div>
      <Segmented label="Playback speed" value={String(speed)} options={SPEEDS} onChange={(v) => useWorkspace.getState().setSpeed(Number(v))} />
      <div className="grid grid-cols-[auto_1fr_auto] items-center gap-x-1.5 gap-y-1 text-xs">
        {rows.map((r) => (
          <div key={r.unit} className="contents">
            <button className="btn btn-sm" disabled={atStart} onClick={() => step(r.unit, "back")} aria-label={`Back one ${r.label.toLowerCase()}`}>{r.unit === "event" ? <StepBack size={13} /> : r.unit === "innings" ? <ChevronsLeft size={13} /> : <SkipBack size={13} />}</button>
            <span className="text-center text-muted">{r.label}</span>
            <button className="btn btn-sm" disabled={atEnd} onClick={() => step(r.unit, "forward")} aria-label={`Forward one ${r.label.toLowerCase()}`}>{r.unit === "event" ? <StepForward size={13} /> : r.unit === "innings" ? <ChevronsRight size={13} /> : <SkipForward size={13} />}</button>
          </div>
        ))}
      </div>
      <form className="flex items-center gap-1.5 text-xs text-muted" onSubmit={(e) => { e.preventDefault(); useWorkspace.getState().setPlaying(false); d.seek(inn, over); }}>
        Jump to innings
        <select className="input min-h-8 px-1.5" value={inn} onChange={(e) => setInn(Number(e.target.value))} aria-label="Innings">{[1, 2].map((n) => <option key={n} value={n}>{n}</option>)}</select>
        over
        <input className="input min-h-8 w-14 px-1.5" type="number" min={1} max={meta?.format_config.overs ?? 50} value={over} onChange={(e) => setOver(Number(e.target.value))} aria-label="Over" />
        <button className="btn btn-sm" type="submit">Go</button>
      </form>
      {cur && <p className="rounded-lg bg-white/[0.03] px-2 py-1.5 text-[11px]"><span className="text-muted">Now: </span>{eventText(cur)}</p>}
      {d.error && <ErrorNote message={d.error} />}
    </div>
  );
}

function WideToggle() {
  const wide = useWorkspace((s) => s.wide);
  return <button className="hidden text-[11px] text-accent lg:inline" aria-pressed={wide} onClick={() => useWorkspace.getState().setWide(!wide)}>{wide ? "Phone width" : "Wide view"}</button>;
}

function PersonaPicker({ slot }: { slot: "active" | "compare" }) {
  const order = usePersonas((s) => s.order);
  const personas = usePersonas((s) => s.personas);
  const value = useWorkspace((s) => s[slot]);
  const other = useWorkspace((s) => (slot === "active" ? s.compare : s.active));
  const set = (id: string) => (slot === "active" ? useWorkspace.getState().setPersonas(id) : useWorkspace.getState().setPersonas(other, id));
  return (
    <select className="input w-full" value={value} onChange={(e) => set(e.target.value)} aria-label={slot === "active" ? "Fan" : "Second fan"}>
      {order.filter((id) => slot === "active" || id !== other).map((id) => <option key={id} value={id}>{personas[id]?.label ?? id}</option>)}
    </select>
  );
}

function AbsenceControl({ personaId }: { personaId: string }) {
  const matchId = useWorkspace((s) => s.matchId);
  const position = useWorkspace((s) => s.position);
  const label = usePersonas((s) => s.personas[personaId]?.label ?? personaId);
  const h = usePersonas((s) => s.history[historyKey(personaId, matchId)]);
  const away = h?.awayFrom !== null && h?.awayFrom !== undefined && !h.returning;
  const { leave, comeBack } = usePersonas.getState();
  return away
    ? <button className="btn btn-sm btn-primary w-full" onClick={() => comeBack(personaId, matchId)}><Sun size={13} aria-hidden />{label}: come back</button>
    : <button className="btn btn-sm w-full" onClick={() => leave(personaId, matchId, position)}><Moon size={13} aria-hidden />{label}: step away</button>;
}

function Controls({ d, onMatches }: { d: Driver; onMatches: () => void }) {
  const mode = useWorkspace((s) => s.mode);
  const guide = useWorkspace((s) => s.guide);
  const active = useWorkspace((s) => s.active);
  const compare = useWorkspace((s) => s.compare);
  const prefs = usePersonas((s) => s.personas[active]);
  const names = usePersonas((s) => s.names);
  const [ai, setAi] = useState<AIStatus | null>(null);
  useEffect(() => { api<AIStatus>("/api/ai/status").then(setAi).catch(() => setAi(null)); }, []);
  const m = d.meta?.match;
  return (
    <div className="space-y-5">
      <GuidePanel />
      <Panel title="Replay" right={<button className="text-[11px] text-accent" onClick={onMatches}>Change</button>}>
        {m ? (
          <div className="flex items-center gap-2 rounded-xl border border-line bg-panel p-2.5">
            <span className="flex flex-col gap-1"><TeamBadge id={m.team1.team_id} name={m.team1.name} /><TeamBadge id={m.team2.team_id} name={m.team2.name} /></span>
            <span className="min-w-0 text-xs"><span className="block truncate font-medium">{m.team1.name} v {m.team2.name}</span>
              <span className="text-muted">Match Replay · {m.competition_id.toUpperCase()} · {m.start_date}</span>
              <span className="block truncate text-muted">{m.venue_name}</span></span>
          </div>
        ) : <p className="text-xs text-muted">Loading…</p>}
        <ReplayControls d={d} />
      </Panel>
      <Panel title="View" right={mode === "companion" ? <WideToggle /> : undefined}>
        <div className="grid grid-cols-2 gap-1.5">
          {MODES.map((x) => {
            const Icon = MODE_ICON[x.value];
            return <button key={x.value} className={`btn btn-sm justify-start ${mode === x.value ? "btn-on" : ""}`} aria-pressed={mode === x.value} title={x.hint}
              onClick={() => useWorkspace.getState().setMode(x.value)}><Icon size={13} aria-hidden />{x.label}</button>;
          })}
        </div>
      </Panel>
      <Panel title={mode === "compare" ? "Fans" : "Fan"} right={<Link href="/start" className="inline-flex items-center gap-1 text-[11px] text-accent"><UserPlus size={12} aria-hidden />Create</Link>}>
        <PersonaPicker slot="active" />
        {mode === "compare" && <PersonaPicker slot="compare" />}
        {prefs && <p className="text-[11px] text-muted">{[...prefs.players, ...prefs.teams].map((x) => names[x] ?? x).join(", ") || "No follows"} · {prefs.depth} · {prefs.alerts} alerts</p>}
      </Panel>
      <Panel title="Simulated absence">
        <AbsenceControl personaId={active} />
        {mode === "compare" && <AbsenceControl personaId={compare} />}
        <p className="text-[11px] text-muted">Step away, move the replay on, then come back for a personal catch-up.</p>
      </Panel>
      {guide === null && (
        <Panel title="Guided experience">
          <button className="btn btn-primary w-full" onClick={startGuide}>Start the 8-step guide</button>
          <ul className="space-y-1">
            {MORE.map((x) => (
              <li key={x.title}><button className="w-full rounded-lg px-2 py-1.5 text-left text-xs hover:bg-white/5" onClick={() => {
                const ws = useWorkspace.getState(); ws.setMatch(x.matchId, x.position); ws.setPersonas(x.active); ws.setMode("companion");
              }}><span className="block font-medium">{x.title}</span><span className="text-[11px] text-muted">{x.note}</span></button></li>
            ))}
          </ul>
        </Panel>
      )}
      <p className="text-[10px] text-muted">AI: {ai ? (!ai.enabled ? "off, verified facts only" : ai.mock ? "mock (tests only)" : ai.configured ? `${ai.provider} ${ai.model}` : "not configured, verified facts only") : "…"}. {BRAND.disclaimer}</p>
    </div>
  );
}

export default function Workspace() {
  const d = useReplayDriver();
  const mode = useWorkspace((s) => s.mode);
  const active = useWorkspace((s) => s.active);
  const compare = useWorkspace((s) => s.compare);
  const replay = useWorkspace((s) => s.replay);
  const matchId = useWorkspace((s) => s.matchId);
  const playing = useWorkspace((s) => s.playing);
  const wide = useWorkspace((s) => s.wide);
  const order = usePersonas((s) => s.order);
  const [drawer, setDrawer] = useState(false);
  const [matches, setMatches] = useState(false);
  const [error, setError] = useState<string | null>(null);
  useEffect(() => {
    api<PresetPersona[]>("/api/personas/presets").then((p) => usePersonas.getState().seed(p)).catch((e: unknown) => setError(e instanceof Error ? e.message : "Backend unreachable"));
  }, []);
  // A deleted or unknown persona falls back to the first available one.
  useEffect(() => { if (order.length && !order.includes(active)) useWorkspace.getState().setPersonas(order[0]); }, [order, active]);
  const s = replay?.match_id === matchId ? replay : null;
  const pick = (id: string) => { useWorkspace.getState().setMatch(id); setMatches(false); };
  const cur = s?.innings.at(-1);
  return (
    <div className="flex h-dvh flex-col lg:flex-row">
      <header className="flex items-center gap-2 border-b border-line px-3 py-2 lg:hidden">
        <Link href="/" aria-label={`${BRAND.name} home`}><Wordmark size="sm" /></Link>
        <span className="min-w-0 flex-1 truncate text-center text-[11px] text-muted">{cur ? `${cur.batting_team.name} ${cur.runs}/${cur.wickets} (${cur.overs})` : "Match Replay"}</span>
        <button className="btn btn-sm" onClick={() => useWorkspace.getState().setPlaying(!playing)} aria-label={playing ? "Pause" : "Play"}>{playing ? <Pause size={14} /> : <Play size={14} />}</button>
        <button className="btn btn-sm" onClick={() => d.step("delivery")} aria-label="Next ball"><SkipForward size={14} /></button>
        <button className="btn btn-sm" onClick={() => setDrawer(true)} aria-label="Evaluator controls"><Settings2 size={14} /></button>
      </header>
      <aside className="hidden w-[330px] shrink-0 overflow-y-auto border-r border-line p-4 lg:block" aria-label="Evaluator controls">
        <div className="mb-5 flex items-center justify-between"><Link href="/" aria-label={`${BRAND.name} home`}><Wordmark /></Link><span className="text-[10px] uppercase tracking-wider text-muted">Evaluator</span></div>
        {error && <ErrorNote message={`${error}. Start the backend and reload.`} />}
        <Controls d={d} onMatches={() => setMatches(true)} />
      </aside>
      <Sheet open={drawer} onClose={() => setDrawer(false)} title="Evaluator controls" side="left">
        <Controls d={d} onMatches={() => { setDrawer(false); setMatches(true); }} />
      </Sheet>
      <Sheet open={matches} onClose={() => setMatches(false)} title="Choose a replay" wide>
        <div className="space-y-5"><Featured onPick={pick} current={matchId} /><Browse onPick={pick} current={matchId} /></div>
      </Sheet>
      <main className="min-h-0 flex-1 overflow-y-auto lg:p-4">
        {error && <div className="p-3 lg:hidden"><ErrorNote message={error} /></div>}
        {mode === "companion" && <div className={`mx-auto h-[calc(100dvh-49px)] lg:h-[calc(100dvh-2rem)] ${wide ? "max-w-[1100px]" : "max-w-[480px]"}`}><Companion personaId={active} /></div>}
        {mode === "compare" && (
          <div className="grid gap-4 lg:h-[calc(100dvh-2rem)] lg:grid-cols-2">
            {[active, compare].map((id) => <div key={id} className="h-[85dvh] min-w-0 lg:h-full"><Companion personaId={id} compact /></div>)}
          </div>
        )}
        {mode === "traditional" && (
          <div className="grid gap-4 lg:h-[calc(100dvh-2rem)] lg:grid-cols-2">
            <section className="card min-h-0 overflow-y-auto p-4" aria-label="Conventional scorecard">
              <h2 className="text-sm font-semibold">Conventional scorecard</h2>
              <p className="mb-3 text-[11px] text-muted">The facts every score app shows, at the same replay moment.</p>
              {s ? <ConventionalScoreboard s={s} /> : <p className="text-xs text-muted">Loading…</p>}
            </section>
            <div className="h-[85dvh] min-w-0 lg:h-full"><Companion personaId={active} /></div>
          </div>
        )}
        {mode === "behind" && (
          <div className="grid gap-4 p-3 lg:p-0 xl:grid-cols-[minmax(0,1fr)_480px]">
            <Behind />
            <div className="h-[85dvh] min-w-0 xl:sticky xl:top-0 xl:h-[calc(100dvh-2rem)]"><Companion personaId={active} /></div>
          </div>
        )}
      </main>
    </div>
  );
}
