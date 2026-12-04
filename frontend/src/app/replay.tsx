"use client";

// M2 replay development interface. The browser holds only (match, position); every state comes from the backend,
// which returns facts revealed up to that position. Playback timing here is synthetic presentation timing.

import { useCallback, useEffect, useRef, useState } from "react";
import EvidenceExplorer from "@/shared/evidence-explorer";
import IntelligencePanel from "@/features/intelligence/intelligence-panel";
import FeedPanel from "@/features/f5_feed/feed-panel";
import { api, type InningsView, type ReplayMeta, type ReplayState, type ReplayUnit } from "@/lib/api";

const SPEEDS = [
  { label: "0.5×", ms: 2000 },
  { label: "1×", ms: 1000 },
  { label: "2×", ms: 500 },
  { label: "4×", ms: 250 },
  { label: "10×", ms: 100 },
];

const fmt = (v: number | null, digits = 2) => (v === null ? "—" : v.toFixed(digits));

function errorText(e: unknown) {
  return e instanceof Error ? e.message : "Unexpected error";
}

/** One request in flight at a time; a newer request aborts the older one, so stale responses never land. */
function useReplay(matchId: string) {
  const [meta, setMeta] = useState<{ id: string; data: ReplayMeta } | null>(null);
  const [state, setState] = useState<ReplayState | null>(null);
  const [error, setError] = useState<string | null>(null);
  const ctrl = useRef<AbortController | null>(null);

  const request = useCallback((path: string, params: Record<string, string | number>) => {
    ctrl.current?.abort();
    const c = new AbortController();
    ctrl.current = c;
    api<ReplayState>(`/api/replay/${encodeURIComponent(matchId)}/${path}`, params, c.signal)
      .then((s) => {
        if (ctrl.current === c) {
          setState(s);
          setError(null);
        }
      })
      .catch((e: unknown) => {
        if ((e as Error).name !== "AbortError" && ctrl.current === c) setError(errorText(e));
      });
  }, [matchId]);

  useEffect(() => {
    const c = new AbortController();
    api<ReplayMeta>(`/api/replay/${encodeURIComponent(matchId)}`, {}, c.signal)
      .then((m) => setMeta({ id: matchId, data: m }))
      .catch((e: unknown) => {
        if ((e as Error).name !== "AbortError") setError(errorText(e));
      });
    request("state", { position: 0 });
    return () => {
      c.abort();
      ctrl.current?.abort();
    };
  }, [matchId, request]);

  const current = state?.match_id === matchId ? state : null;
  return {
    meta: meta?.id === matchId ? meta.data : null,
    state: current,
    error,
    goto: (position: number) => request("state", { position }),
    step: (unit: ReplayUnit, direction: "forward" | "back" = "forward") =>
      current && request("step", { position: current.position, unit, direction }),
    seek: (innings: number, over: number) => request("seek", { innings, over }),
  };
}

function Scoreboard({ inn, active }: { inn: InningsView; active: boolean }) {
  return (
    <div className={`rounded-lg border p-3 ${active ? "border-accent/40" : "border-white/10"}`}>
      <div className="flex items-baseline justify-between gap-2">
        <span className="font-medium">{inn.batting_team.name}</span>
        <span className="text-2xl font-semibold tabular-nums">
          {inn.runs}/{inn.wickets} <span className="text-sm text-muted">({inn.overs} ov)</span>
        </span>
      </div>
      <div className="mt-1 flex flex-wrap gap-x-4 gap-y-1 text-xs text-muted tabular-nums">
        <span>CRR {fmt(inn.current_run_rate)}</span>
        {inn.target_runs !== null && <span className="text-fg">Target {inn.target_runs}</span>}
        {inn.runs_required !== null && !inn.closed && <span className="text-fg">Need {inn.runs_required} from {inn.balls_remaining} balls</span>}
        {inn.required_run_rate !== null && <span>RRR {fmt(inn.required_run_rate)}</span>}
        {!inn.closed && <span>Balls left {inn.balls_remaining}</span>}
        {!inn.closed && <span>Wickets in hand {inn.wickets_remaining}</span>}
        {inn.phase && !inn.closed && <span className="text-accent">{inn.phase.label}</span>}
        <span>Extras {inn.extras.total} (w {inn.extras.wides}, nb {inn.extras.noballs}, b {inn.extras.byes}, lb {inn.extras.legbyes}{inn.extras.penalty ? `, pen ${inn.extras.penalty}` : ""})</span>
        {inn.closed && <span>Closed: {inn.end_reason?.replaceAll("_", " ")}</span>}
      </div>
    </div>
  );
}

function Cards({ inn }: { inn: InningsView }) {
  const strike = inn.striker?.player_id;
  return (
    <div className="grid gap-4 lg:grid-cols-2">
      <table className="w-full text-sm tabular-nums">
        <thead className="text-left text-xs text-muted">
          <tr><th>Batter</th><th className="text-right">R</th><th className="text-right">B</th><th className="text-right">4s</th><th className="text-right">6s</th><th className="text-right">SR</th></tr>
        </thead>
        <tbody>
          {inn.batting.map((b) => (
            <tr key={b.player.player_id} className="border-t border-white/5 align-top">
              <td>
                {b.player.name}{b.player.player_id === strike ? " *" : ""}
                <span className="block text-xs text-muted">
                  {b.dismissal ? b.dismissal.text : b.status === "retired_not_out" ? "retired not out" : "not out"} · in at {b.entry.team_runs}/{b.entry.team_wickets} ({b.entry.overs})
                </span>
              </td>
              <td className="text-right">{b.runs}</td><td className="text-right">{b.balls}</td>
              <td className="text-right">{b.fours}</td><td className="text-right">{b.sixes}</td>
              <td className="text-right">{fmt(b.strike_rate, 1)}</td>
            </tr>
          ))}
        </tbody>
      </table>
      <table className="w-full text-sm tabular-nums">
        <thead className="text-left text-xs text-muted">
          <tr><th>Bowler</th><th className="text-right">O</th><th className="text-right">R</th><th className="text-right">W</th><th className="text-right">Econ</th><th className="text-right">Dots</th><th className="text-right">Left</th></tr>
        </thead>
        <tbody>
          {inn.bowling.map((w) => (
            <tr key={w.player.player_id} className={`border-t border-white/5 ${w.player.player_id === inn.bowler?.player_id ? "text-accent" : ""}`}>
              <td>{w.player.name}</td><td className="text-right">{w.overs}</td><td className="text-right">{w.runs}</td>
              <td className="text-right">{w.wickets}</td><td className="text-right">{fmt(w.economy)}</td>
              <td className="text-right">{w.dots}</td>
              <td className="text-right" title="Standard quota, legal balls remaining">{w.quota_remaining_legal_balls}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

function Controls({ r, playing, setPlaying, speed, setSpeed }: {
  r: ReturnType<typeof useReplay>; playing: boolean; setPlaying: (p: boolean) => void; speed: number; setSpeed: (s: number) => void;
}) {
  const [inn, setInn] = useState(1);
  const [over, setOver] = useState(1);
  const s = r.state;
  const atStart = !s || s.position === 0;
  const atEnd = !s || s.is_final;
  return (
    <div className="flex flex-wrap items-center gap-2">
      <button className="btn" onClick={() => { setPlaying(false); r.goto(0); }} disabled={atStart}>Restart</button>
      <button className="btn" onClick={() => r.step("over", "back")} disabled={atStart}>« Over</button>
      <button className="btn" onClick={() => r.step("delivery", "back")} disabled={atStart}>‹ Ball</button>
      <button className="btn" onClick={() => r.step("event", "back")} disabled={atStart}>‹ Event</button>
      <button className={`btn ${playing ? "btn-on" : ""}`} onClick={() => setPlaying(!playing)} disabled={atEnd}>{playing ? "Pause" : "Play"}</button>
      <button className="btn" onClick={() => r.step("event")} disabled={atEnd}>Event ›</button>
      <button className="btn" onClick={() => r.step("delivery")} disabled={atEnd}>Ball ›</button>
      <button className="btn" onClick={() => r.step("over")} disabled={atEnd}>Over »</button>
      <button className="btn" onClick={() => r.step("innings")} disabled={atEnd}>Innings »</button>
      <select className="input" value={speed} onChange={(e) => setSpeed(Number(e.target.value))} aria-label="Playback speed">
        {SPEEDS.map((sp) => <option key={sp.ms} value={sp.ms}>{sp.label}</option>)}
      </select>
      <span className="ml-auto flex items-center gap-1 text-sm text-muted">
        Seek innings
        <select className="input" value={inn} onChange={(e) => setInn(Number(e.target.value))} aria-label="Seek innings">
          <option value={1}>1</option><option value={2}>2</option>
        </select>
        over
        <input className="input w-16" type="number" min={1} max={r.meta?.format_config.overs ?? 50} value={over}
          onChange={(e) => setOver(Number(e.target.value))} aria-label="Seek over" />
        <button className="btn" onClick={() => r.seek(inn, over)}>Go</button>
      </span>
    </div>
  );
}

export default function ReplayPanel({ matchId, onClose }: { matchId: string; onClose: () => void }) {
  const r = useReplay(matchId);
  const [playing, setPlaying] = useState(false);
  const [speed, setSpeed] = useState(1000);
  const s = r.state;
  const running = playing && !!s && !s.is_final && !r.error;
  const { step } = r;

  // One timer per received state: the next step is scheduled only after the previous response has arrived.
  useEffect(() => {
    if (!running) return;
    const t = setTimeout(() => step("event"), speed);
    return () => clearTimeout(t);
  }, [running, s?.position, speed, step]);

  const cur = s?.innings.at(-1) ?? null;
  const prev = s && s.innings.length > 1 ? s.innings.slice(0, -1) : [];
  return (
    <section className="space-y-4 rounded-xl border border-white/10 bg-panel p-4">
      <div className="flex items-start justify-between gap-2">
        <div>
          <h2 className="text-lg font-semibold">
            {r.meta ? `${r.meta.match.team1.name} v ${r.meta.match.team2.name}` : "Replay"}
          </h2>
          {r.meta && (
            <p className="text-xs text-muted">
              {r.meta.match.competition_id.toUpperCase()} · {r.meta.match.start_date} · {r.meta.match.venue_name} · {r.meta.match.event_name}
              {s?.toss.team ? ` · Toss: ${s.toss.team.name} chose to ${s.toss.decision}` : ""}
            </p>
          )}
        </div>
        <button className="btn" onClick={onClose}>Close replay</button>
      </div>

      <Controls r={r} playing={running} setPlaying={setPlaying} speed={speed} setSpeed={setSpeed} />
      {r.error && <p className="text-sm text-red-400">{r.error}</p>}
      {!s && !r.error && <p className="text-sm text-muted">Loading…</p>}

      {s && (
        <>
          <p className="text-xs text-muted tabular-nums">
            Position {s.position} · event {s.event.id} · {s.status.replaceAll("_", " ")}
          </p>
          {s.result && <div className="rounded-lg border border-accent/50 bg-accent/10 p-3 font-medium text-accent">Result: {s.result.text}{s.result.player_of_match.length ? ` · Player of the match: ${s.result.player_of_match.map((p) => p.name).join(", ")}` : ""}</div>}
          {prev.map((i) => <Scoreboard key={i.number} inn={i} active={false} />)}
          {cur && <Scoreboard inn={cur} active={!cur.closed} />}
          {s.status === "pre_match" && <p className="text-sm text-muted">Pre-match. Press Play or step forward to begin.</p>}

          {s.notes.length > 0 && (
            <ul className="space-y-1 text-sm">{s.notes.map((n, k) => <li key={k} className={n.type === "wicket" ? "text-red-300" : n.type === "delivery" ? "" : "text-accent"}>{n.text}</li>)}</ul>
          )}

          {cur && !cur.closed && (
            <div className="grid gap-2 text-sm md:grid-cols-3">
              {cur.striker ? (
                <>
                  <div><span className="text-muted">On strike: </span>{cur.striker.name}</div>
                  <div><span className="text-muted">Non-striker: </span>{cur.non_striker?.name}</div>
                </>
              ) : (
                <div className="md:col-span-2">
                  <span className="text-muted">At the crease: </span>{cur.crease.length ? cur.crease.map((p) => p.name).join(", ") : "—"}
                  <span className="text-xs text-muted"> (striker confirmed when the next ball is staged)</span>
                </div>
              )}
              <div><span className="text-muted">Bowler: </span>{cur.bowler?.name ?? <span className="text-muted">to be confirmed</span>}{cur.previous_over_bowler ? <span className="text-xs text-muted"> (prev over: {cur.previous_over_bowler.name})</span> : null}</div>
              {cur.partnership && <div className="md:col-span-3 text-muted">Partnership for wicket {cur.partnership.for_wicket}: <span className="text-fg tabular-nums">{cur.partnership.runs} ({cur.partnership.legal_balls} balls)</span></div>}
            </div>
          )}

          {cur && cur.recent.length > 0 && (
            <div className="flex flex-wrap gap-1 text-xs tabular-nums">
              {cur.recent.map((d) => (
                <span key={`${d.over}.${d.ball_in_over}`} title={d.label}
                  className={`rounded px-1.5 py-0.5 ${d.wickets.some((w) => w.is_batter_dismissal) ? "bg-red-500/30" : d.boundary ? "bg-accent/25" : "bg-white/5"}`}>
                  {d.over - 1}.{d.ball_in_over}: {d.wickets.some((w) => w.is_batter_dismissal) ? "W" : d.runs_total}{d.extras.wides ? "wd" : d.extras.noballs ? "nb" : ""}
                </span>
              ))}
            </div>
          )}

          {cur && <Cards inn={cur} />}
          <FeedPanel matchId={matchId} position={s.position} />
          <IntelligencePanel matchId={matchId} position={s.position} />
          <EvidenceExplorer matchId={matchId} position={s.position} />

          {cur && (cur.fall_of_wickets.length > 0 || cur.phases.length > 0) && (
            <div className="grid gap-2 text-xs text-muted md:grid-cols-2">
              <p>FoW: {cur.fall_of_wickets.map((f) => `${f.runs}/${f.wicket} (${f.player.name}, ${f.overs})`).join(" · ") || "—"}</p>
              <p>Phases: {cur.phases.map((p) => `${p.label}: ${p.runs}/${p.wickets} RR ${fmt(p.run_rate)}`).join(" · ")}</p>
            </div>
          )}

          {s.substitutions.length > 0 && <p className="text-xs text-muted">Substitutions: {s.substitutions.map((x) => x.text).join(" · ")}</p>}

          <details className="text-xs text-muted">
            <summary className="cursor-pointer">Squads (inferred) and limitations</summary>
            <div className="mt-2 grid gap-2 md:grid-cols-2">
              {s.squads.map((sq) => (
                <p key={sq.team.team_id}><span className="text-fg">{sq.team.name}:</span> {sq.players.map((p) => `${p.player.name}${p.substitute ? " (sub)" : ""}${p.replaced ? " (replaced)" : ""}`).join(", ")}</p>
              ))}
            </div>
            <ul className="mt-2 list-disc pl-4">{s.limitations.map((l) => <li key={l}>{l}</li>)}</ul>
          </details>
        </>
      )}
    </section>
  );
}
