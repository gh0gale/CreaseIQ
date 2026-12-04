"use client";

// F5 personalised feed (M5). Each persona column requests POST /api/replay/{id}/feed with its own preferences and
// history (personas.ts); the backend ranks the shared intelligence candidates for that persona and returns overview,
// primary, supporting, background, events, notifications and catch-up. Two columns compare personas on the same
// facts. Requests use the non-starving latest-wins hook, so fast playback keeps updating.

import { useEffect, useState } from "react";
import { api, apiPost, type FeedCard, type FeedResponse, type PresetPersona } from "@/lib/api";
import { useLatest } from "@/shared/use-latest";
import { Sources, TierBadge } from "@/shared/evidence-explorer";
import NotificationTray from "@/features/f2_events/notifications";
import PreferencesEditor from "@/features/f1_tracking/preferences-editor";
import { historyKey, requestBody, usePersonas } from "@/features/f1_tracking/personas";

const LEVEL: Record<FeedCard["level"], string> = {
  critical: "border-red-500/50", highly_relevant: "border-accent/50", supporting: "border-white/15", background: "border-white/10",
};
const text = (s: string) => s.replaceAll("_", " ");

function Card({ c, primary }: { c: FeedCard; primary?: boolean }) {
  return (
    <article className={`space-y-1 rounded-lg border p-2 ${LEVEL[c.level]} ${primary ? "bg-white/5" : ""}`}>
      <p className="text-[11px] uppercase text-muted">{text(c.level)} · {text(c.category)} · {c.subject}</p>
      <p className={primary ? "font-semibold" : "font-medium"}>{c.headline}</p>
      {c.takeaway && !c.explanation && <p>{c.takeaway}</p>}
      {c.explanation && <p className="text-muted">{c.explanation}</p>}
      {c.facts.length > 0 && (
        <ul className="flex flex-wrap gap-x-3 text-muted tabular-nums">
          {c.facts.map((f) => <li key={f.label}>{f.label}: <span className="text-fg">{f.value ?? "—"}</span> <span className="text-[10px]">({f.kind})</span></li>)}
        </ul>
      )}
      {c.limitations.length > 0 && <p className="text-amber-300">{c.limitations.join(" ")}</p>}
      <details>
        <summary className="cursor-pointer text-muted">Why am I seeing this? · evidence ({c.quality})</summary>
        <div className="mt-1 space-y-1">
          <p className="tabular-nums text-muted">S {c.score.S.toFixed(2)} = relevance {c.score.U.toFixed(2)}, significance {c.score.M.toFixed(2)}, freshness {c.score.C.toFixed(2)}, evidence {c.score.E.toFixed(2)}, novelty {c.score.N.toFixed(2)}</p>
          <ul className="list-disc pl-4">{c.reasons.map((r) => <li key={r}>{r}</li>)}</ul>
          {c.scope && <p className="text-muted">Scope: {c.scope}</p>}
          {c.evidence.map((e) => (
            <div key={e.evidence_id} className="rounded border border-white/10 p-1">
              <p><TierBadge tier={e.tier} /> {e.selected_label ?? e.analysis} · {e.observations} {e.observation_unit ?? ""} · {e.distinct_matches} matches</p>
              <p className="text-muted">{e.scope}</p>
              {e.values && <p className="tabular-nums text-muted">{Object.entries(e.values).map(([k, v]) => `${text(k)} ${v ?? "—"}`).join(" · ")}</p>}
              {e.uncertainty && <p className="text-muted">{e.uncertainty.note}</p>}
              {e.observations > 0 && <Sources ev={{ id: e.evidence_id, recovery: e.recovery }} />}
            </div>
          ))}
          {c.related.length > 0 && <p className="text-muted">Grouped with: {c.related.map((r) => r.headline).join(" · ")}</p>}
          <p className="text-[10px] text-muted">Trigger {text(c.trigger.type)} at {c.trigger.position} · revision {c.lifecycle.revision}{c.deterministic_text ? " · deterministic text" : ""}</p>
        </div>
      </details>
    </article>
  );
}

function CatchUpCard({ f, onDismiss }: { f: NonNullable<FeedResponse["catch_up"]>; onDismiss: () => void }) {
  return (
    <div className="space-y-1 rounded-lg border border-accent/40 bg-accent/5 p-2">
      <div className="flex items-center justify-between">
        <span className="font-medium">While you were away (positions {f.from_position}–{f.to_position}, {f.missed_events} events)</span>
        <button className="btn" onClick={onDismiss}>Dismiss</button>
      </div>
      {f.score_changes.map((s) => <p key={s.innings} className="tabular-nums">{s.batting_team}: {s.from ?? "not started"} → {s.to}{s.closed ? " (closed)" : ""}</p>)}
      {f.required_now !== null && <p className="tabular-nums">Required: {f.required_then ?? "—"} → {f.required_now}</p>}
      {f.players.map((p) => (
        <p key={`${p.player_id}:${p.innings}:${p.kind}`} className="tabular-nums">{p.name} ({p.kind}, inns {p.innings}): this interval {Object.entries(p.interval).map(([k, v]) => `${v} ${k}`).join(", ")}; total {Object.entries(p.total).map(([k, v]) => `${v} ${k}`).join(", ")}</p>
      ))}
      {Object.entries(f.events_by_innings).map(([inn, evs]) => (
        <div key={inn}><p className="text-muted">{inn}</p><ul className="list-disc pl-4">{evs.map((e) => <li key={e.id}>{e.text}</li>)}</ul></div>
      ))}
      <p className="text-[10px] text-muted">{f.note}</p>
    </div>
  );
}

function FeedColumn({ personaId, matchId, position }: { personaId: string; matchId: string; position: number }) {
  const prefs = usePersonas((s) => s.personas[personaId]);
  const hist = usePersonas((s) => s.history[historyKey(personaId, matchId)]);
  const { applyFeed, leave, comeBack, dismissCatchUp, resetHistory } = usePersonas.getState();
  const [editing, setEditing] = useState(false);
  // "returning" is part of the key so coming back requests the catch-up at the current position.
  const key = prefs ? `${personaId}|${matchId}|${position}|${hist?.returning ?? false}|${JSON.stringify(prefs)}` : null;
  const r = useLatest<FeedResponse>(key, async () => {
    const s = usePersonas.getState();
    const p = s.personas[personaId];
    const body = requestBody(s.history[historyKey(personaId, matchId)], p, position);
    const f = await apiPost<FeedResponse>(`/api/replay/${encodeURIComponent(matchId)}/feed`, body);
    applyFeed(personaId, f);
    return f;
  });
  if (!prefs) return null;
  const f = r.data?.match_id === matchId && r.data.persona_id === personaId ? r.data : null;
  const away = hist?.awayFrom !== null && hist?.awayFrom !== undefined && !hist.returning;
  return (
    <div className="min-w-0 flex-1 space-y-2 text-xs">
      <div className="flex flex-wrap items-center gap-2">
        <span className="text-sm font-semibold">{prefs.label}</span>
        <span className="text-muted">{prefs.depth} · alerts {prefs.alerts}</span>
        {r.busy && <span className="text-muted">updating…</span>}
        <button className="btn ml-auto" onClick={() => setEditing(!editing)}>{editing ? "Close settings" : "Settings"}</button>
        {away
          ? <button className="btn btn-on" onClick={() => comeBack(personaId, matchId)}>Come back</button>
          : <button className="btn" onClick={() => leave(personaId, matchId, position)} title="Simulate stepping away; returning shows a catch-up">Step away</button>}
      </div>
      {editing && <PreferencesEditor personaId={personaId} />}
      {r.error && <p className="text-red-400">{r.error}</p>}
      {away && <p className="text-amber-300">Away since position {hist?.awayFrom}: notifications still collect; catch-up on return.</p>}
      {f && (
        <>
          <div className="rounded-lg border border-white/10 p-2 tabular-nums">
            <p>{f.overview.innings.map((i) => `${i.batting_team} ${i.runs}/${i.wickets} (${i.overs})${i.target ? ` target ${i.target}` : ""}`).join(" · ") || text(f.overview.status)}</p>
            {f.overview.live && <p className="text-muted">{f.overview.live.phase ?? ""}{f.overview.live.runs_required !== null ? ` · need ${f.overview.live.runs_required} from ${f.overview.live.balls_remaining}` : ""}{f.overview.live.bowler ? ` · bowler ${f.overview.live.bowler}` : ""}</p>}
            {f.overview.result && <p className="font-medium text-accent">{f.overview.result}</p>}
          </div>
          {(f.tracked.length > 0 || f.teams.length > 0) && (
            <ul className="flex flex-wrap gap-1">
              {f.tracked.map((t) => <li key={t.player_id} className="rounded bg-accent/15 px-1.5 py-0.5" title={t.figures.map((x) => Object.entries(x).map(([k, v]) => `${k} ${v}`).join(", ")).join(" | ")}>{t.name}: {text(t.status)}{t.source === "watchlist" ? " (watchlist)" : ""}</li>)}
              {f.teams.map((t) => <li key={t} className="rounded bg-white/10 px-1.5 py-0.5">{usePersonas.getState().names[t] ?? t.replaceAll("-", " ")}</li>)}
            </ul>
          )}
          {(f.unmatched.players.length > 0 || f.unmatched.teams.length > 0) && <p className="text-muted">Not in this match (yet): {[...f.unmatched.players, ...f.unmatched.teams].map((x) => usePersonas.getState().names[x] ?? x).join(", ")}</p>}
          {f.watchlist_expired && <p className="text-muted">Watchlist expired with the result.</p>}
          {hist?.catchUp && <CatchUpCard f={hist.catchUp} onDismiss={() => dismissCatchUp(personaId, matchId)} />}
          {f.primary ? <Card c={f.primary} primary /> : <p className="text-muted">No intelligence yet at this position.</p>}
          {f.supporting.map((c) => <Card key={c.id} c={c} />)}
          {f.background.length > 0 && (
            <details><summary className="cursor-pointer text-muted">Background ({f.background.length}{f.hidden ? `, ${f.hidden} hidden` : ""})</summary>
              <ul className="list-disc pl-4">{f.background.map((b) => <li key={b.id}>{b.headline} <span className="text-muted">({text(b.category)}, S {b.score.toFixed(2)})</span></li>)}</ul>
            </details>
          )}
          {f.events.length > 0 && (
            <div><p className="font-medium">Recent events</p>
              <ul className="space-y-0.5">{f.events.map((e) => <li key={e.id} className={e.significance === "critical" || e.significance === "important" ? "text-fg" : "text-muted"}>{e.text}{e.relevance === "direct" ? " ★" : ""}</li>)}</ul>
            </div>
          )}
          <NotificationTray items={hist?.tray ?? []} onClear={() => resetHistory(personaId, matchId)} />
          <p className="text-[10px] text-muted">Feed policy {f.feed_policy_version} · {f.stats.candidates} candidates in {f.stats.groups} groups · {f.stats.generation_ms} ms{f.stats.shared_candidates_cached ? " (shared candidates cached)" : ""}</p>
        </>
      )}
    </div>
  );
}

export default function FeedPanel({ matchId, position }: { matchId: string; position: number }) {
  const order = usePersonas((s) => s.order);
  const personas = usePersonas((s) => s.personas);
  const [selected, setSelected] = useState<string[]>([]);
  const [error, setError] = useState<string | null>(null);
  useEffect(() => {
    api<PresetPersona[]>("/api/personas/presets")
      .then((p) => usePersonas.getState().seed(p))
      .catch((e: unknown) => setError(e instanceof Error ? e.message : "Could not load personas"));
  }, []);
  const shown = (selected.length ? selected : order.slice(0, 1)).filter((id) => personas[id]);
  const pick = (slot: number, id: string) => {
    const next = [...shown];
    next[slot] = id;
    setSelected([...new Set(next)]);
  };
  return (
    <section className="space-y-2 rounded-lg border border-white/10 p-3">
      <div className="flex flex-wrap items-center gap-2 text-xs">
        <h3 className="text-sm font-semibold">Personalised feed</h3>
        {shown.map((id, slot) => (
          <select key={slot} className="input" value={id} onChange={(e) => pick(slot, e.target.value)} aria-label={`Persona ${slot + 1}`}>
            {order.map((p) => <option key={p} value={p}>{personas[p]?.label ?? p}</option>)}
          </select>
        ))}
        {shown.length === 1 && order.length > 1 && <button className="btn" onClick={() => setSelected([shown[0], order.find((p) => p !== shown[0])!])}>Compare</button>}
        {shown.length === 2 && <button className="btn" onClick={() => setSelected([shown[0]])}>Single</button>}
        <button className="btn" onClick={() => setSelected([usePersonas.getState().addCustom(), ...shown.slice(1)])}>New persona</button>
      </div>
      {error && <p className="text-xs text-red-400">{error}</p>}
      <div className="flex flex-col gap-4 lg:flex-row">
        {shown.map((id) => <FeedColumn key={id} personaId={id} matchId={matchId} position={position} />)}
      </div>
    </section>
  );
}
