"use client";

// F1 preferences editor (development UI): follows, temporary watchlist, interests, depth, alert mode and explicit
// event alerts for one persona, plus replay recommendations by actual participants. Changes apply to the next feed
// request: current intelligence is re-ranked and only future alerts follow the new settings (no replayed alerts).
// M6: permanent follows use global player search; the temporary watchlist lists only this match's participants as
// known at the replay position (never future substitutes). A natural-language statement is interpreted on the
// backend into a proposal that changes nothing until the user confirms it.

import { useState } from "react";
import { api, apiPost, EVENT_TYPES, INTERESTS, type AlertMode, type Depth, type InterpretResponse, type Page,
  type Participant, type PlayerResult, type Preferences, type Recommendations, type TeamResult } from "@/lib/api";
import { SourceBadge } from "@/shared/source-badge";
import { usePersonas } from "./personas";

const label = (s: string) => s.replaceAll("_", " ");

function Search<T extends { name: string }>({ placeholder, path, idOf, onPick }: {
  placeholder: string; path: string; idOf: (x: T) => string; onPick: (id: string, name: string) => void;
}) {
  const [q, setQ] = useState("");
  const [hits, setHits] = useState<T[]>([]);
  const [error, setError] = useState<string | null>(null);
  const find = () => {
    if (q.trim().length < 2) return;
    api<Page<T>>(path, { q: q.trim(), page_size: 8 })
      .then((r) => { setHits(r.items); setError(null); })
      .catch((e: unknown) => setError(e instanceof Error ? e.message : "Search failed"));
  };
  return (
    <div className="space-y-1">
      <span className="flex gap-1">
        <input className="input flex-1" value={q} placeholder={placeholder} onChange={(e) => setQ(e.target.value)}
          onKeyDown={(e) => { if (e.key === "Enter") find(); }} aria-label={placeholder} />
        <button className="btn" onClick={find}>Find</button>
      </span>
      {error && <p className="text-red-400">{error}</p>}
      {hits.length > 0 && (
        <ul className="flex flex-wrap gap-1">
          {hits.map((h) => (
            <li key={idOf(h)}><button className="rounded bg-white/5 px-1.5 py-0.5" onClick={() => { onPick(idOf(h), h.name); setHits([]); setQ(""); }}>+ {h.name}</button></li>
          ))}
        </ul>
      )}
    </div>
  );
}

function Chips({ ids, names, onRemove }: { ids: string[]; names: Record<string, string>; onRemove: (id: string) => void }) {
  if (!ids.length) return <p className="text-muted">None</p>;
  return (
    <ul className="flex flex-wrap gap-1">
      {ids.map((id) => <li key={id}><button className="rounded bg-accent/15 px-1.5 py-0.5" onClick={() => onRemove(id)} title="Remove">{names[id] ?? id} ×</button></li>)}
    </ul>
  );
}

function MatchPlayers({ matchId, position, onPick }: { matchId: string; position: number; onPick: (id: string, name: string) => void }) {
  const [q, setQ] = useState("");
  const [list, setList] = useState<Participant[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  const load = () => api<Participant[]>(`/api/replay/${encodeURIComponent(matchId)}/participants`, { position })
    .then((r) => { setList(r); setError(null); })
    .catch((e: unknown) => setError(e instanceof Error ? e.message : "Could not load match players"));
  const hits = (list ?? []).filter((x) => (x.name ?? x.player_id).toLowerCase().includes(q.trim().toLowerCase())).slice(0, 12);
  return (
    <div className="space-y-1">
      <span className="flex gap-1">
        <input className="input flex-1" value={q} placeholder="Filter this match's players" onChange={(e) => setQ(e.target.value)}
          onFocus={() => { if (!list) load(); }} aria-label="Filter this match's players" />
        <button className="btn" onClick={load}>Load</button>
      </span>
      {error && <p className="text-red-400">{error}</p>}
      {list && (
        <ul className="flex flex-wrap gap-1">
          {hits.map((h) => (
            <li key={h.player_id}><button className="rounded bg-white/5 px-1.5 py-0.5" title={`${h.team ?? h.team_id} · ${label(h.status)}`}
              onClick={() => { onPick(h.player_id, h.name ?? h.player_id); setQ(""); }}>+ {h.name}</button></li>
          ))}
          {!hits.length && <li className="text-muted">No match player found</li>}
        </ul>
      )}
    </div>
  );
}

function NaturalLanguage({ prefs, onApply }: { prefs: Preferences; onApply: (p: Preferences, names: Record<string, string>) => void }) {
  const [text, setText] = useState("");
  const [busy, setBusy] = useState(false);
  const [r, setR] = useState<InterpretResponse | null>(null);
  const [error, setError] = useState<string | null>(null);
  const interpret = () => {
    if (text.trim().length < 3) return;
    setBusy(true);
    apiPost<InterpretResponse>("/api/personas/interpret", { text: text.trim(), current: prefs })
      .then((x) => { setR(x); setError(null); })
      .catch((e: unknown) => setError(e instanceof Error ? e.message : "Interpretation failed"))
      .finally(() => setBusy(false));
  };
  const pickOption = (mention: string, kind: "player" | "team", action: "add" | "remove", id: string, name: string) => {
    if (!r?.proposal) return;
    const key = kind === "player" ? "players" : "teams";
    const cur = r.proposal[key];
    const next = action === "add" ? (cur.includes(id) ? cur : [...cur, id]) : cur.filter((x) => x !== id);
    setR({ ...r, proposal: { ...r.proposal, [key]: next }, names: { ...r.names, [id]: name },
      ambiguous: r.ambiguous.filter((a) => a.mention !== mention),
      changes: [...r.changes, `${action === "add" ? "Follow" : "Unfollow"} ${name}`] });
  };
  return (
    <div className="space-y-1 rounded border border-white/10 p-2">
      <p className="font-medium">Describe what you want to follow</p>
      <textarea className="input w-full" rows={2} maxLength={500} value={text} onChange={(e) => setText(e.target.value)}
        placeholder="e.g. I follow Kohli and RCB, keep it simple and only alert me for big moments" aria-label="Describe your preferences" />
      <button className="btn" onClick={interpret} disabled={busy || text.trim().length < 3}>{busy ? "Interpreting…" : "Interpret"}</button>
      {error && <p className="text-red-400">{error}</p>}
      {r && (
        <div className="space-y-1">
          <SourceBadge source={r.source} reason={r.reason} />
          {r.changes.length > 0 ? <ul className="list-disc pl-4">{r.changes.map((c) => <li key={c}>{c}</li>)}</ul> : <p className="text-muted">No changes proposed.</p>}
          {r.ambiguous.map((a) => (
            <div key={a.mention}><p className="text-amber-300">Which {a.mention}?</p>
              <ul className="flex flex-wrap gap-1">{a.options.map((o) => (
                <li key={o.id}><button className="rounded bg-white/5 px-1.5 py-0.5" onClick={() => pickOption(a.mention, a.kind, a.action, o.id, o.name)}>{o.name}</button></li>))}</ul>
            </div>
          ))}
          {r.unresolved.length > 0 && <p className="text-amber-300">Not found: {r.unresolved.join(", ")}</p>}
          {r.notes.map((n) => <p key={n} className="text-muted">{n}</p>)}
          {r.proposal && r.changes.length > 0 && (
            <span className="flex gap-1">
              <button className="btn btn-on" onClick={() => { onApply(r.proposal!, r.names); setR(null); setText(""); }}>Confirm changes</button>
              <button className="btn" onClick={() => setR(null)}>Discard</button>
            </span>
          )}
        </div>
      )}
    </div>
  );
}

export default function PreferencesEditor({ personaId, matchId, position }: { personaId: string; matchId: string; position: number }) {
  const p = usePersonas((s) => s.personas[personaId]);
  const names = usePersonas((s) => s.names);
  const { save, addNames, remove } = usePersonas.getState();
  const [recs, setRecs] = useState<Recommendations | null>(null);
  const [error, setError] = useState<string | null>(null);
  if (!p) return null;
  const set = (patch: Partial<Preferences>) => save({ ...p, ...patch });
  const toggle = <K extends "interests">(key: K, v: Preferences[K][number]) =>
    set({ [key]: p[key].includes(v) ? p[key].filter((x) => x !== v) : [...p[key], v] } as Partial<Preferences>);
  const recommend = () => apiPost<Recommendations>("/api/personas/recommendations", p)
    .then((r) => { setRecs(r); setError(null); })
    .catch((e: unknown) => setError(e instanceof Error ? e.message : "Recommendation failed"));

  return (
    <div className="space-y-3 rounded-lg border border-white/10 p-3 text-xs">
      <div className="flex flex-wrap items-center gap-2">
        <input className="input" value={p.label} maxLength={40} onChange={(e) => set({ label: e.target.value || "Custom" })} aria-label="Persona name" />
        <select className="input" value={p.depth} onChange={(e) => set({ depth: e.target.value as Depth })} aria-label="Depth">
          {(["simple", "balanced", "advanced"] as const).map((d) => <option key={d} value={d}>Depth: {d}</option>)}
        </select>
        <select className="input" value={p.alerts} onChange={(e) => set({ alerts: e.target.value as AlertMode })} aria-label="Alerts">
          {(["minimal", "balanced", "detailed", "silent"] as const).map((a) => <option key={a} value={a}>Alerts: {a}</option>)}
        </select>
        {p.persona_id.startsWith("custom-") && <button className="btn" onClick={() => remove(p.persona_id)}>Delete persona</button>}
      </div>
      <NaturalLanguage prefs={p} onApply={(next, n) => { addNames(n); save({ ...next, persona_id: p.persona_id, label: p.label }); }} />
      <div className="grid gap-3 md:grid-cols-3">
        <div className="space-y-1">
          <p className="font-medium">Followed players</p>
          <Chips ids={p.players} names={names} onRemove={(id) => set({ players: p.players.filter((x) => x !== id) })} />
          <Search<PlayerResult> placeholder="Search players" path="/api/players" idOf={(x) => x.player_id}
            onPick={(id, n) => { addNames({ [id]: n }); set({ players: [...p.players, id] }); }} />
        </div>
        <div className="space-y-1">
          <p className="font-medium">Followed teams</p>
          <Chips ids={p.teams} names={names} onRemove={(id) => set({ teams: p.teams.filter((x) => x !== id) })} />
          <Search<TeamResult> placeholder="Search teams" path="/api/teams" idOf={(x) => x.team_id}
            onPick={(id, n) => { addNames({ [id]: n }); set({ teams: [...p.teams, id] }); }} />
        </div>
        <div className="space-y-1">
          <p className="font-medium">Temporary watchlist (this match, expires at the result)</p>
          <Chips ids={p.watchlist} names={names} onRemove={(id) => set({ watchlist: p.watchlist.filter((x) => x !== id) })} />
          <MatchPlayers matchId={matchId} position={position}
            onPick={(id, n) => { addNames({ [id]: n }); if (!p.watchlist.includes(id)) set({ watchlist: [...p.watchlist, id] }); }} />
        </div>
      </div>
      <div className="flex flex-wrap gap-2">
        <span className="font-medium">Interests:</span>
        {INTERESTS.map((i) => (
          <label key={i} className="flex items-center gap-1"><input type="checkbox" checked={p.interests.includes(i)} onChange={() => toggle("interests", i)} />{label(i)}</label>
        ))}
      </div>
      <details>
        <summary className="cursor-pointer">Explicit event alerts (override the alert mode, except Silent)</summary>
        <div className="mt-1 flex flex-wrap gap-2">
          {EVENT_TYPES.map((t) => {
            const v = p.event_alerts[t];
            const next = v === undefined ? true : v ? false : undefined;
            return (
              <button key={t} className={`rounded px-1.5 py-0.5 ${v === undefined ? "bg-white/5" : v ? "bg-accent/25" : "bg-red-500/20"}`}
                onClick={() => { const ea = { ...p.event_alerts }; if (next === undefined) delete ea[t]; else ea[t] = next; set({ event_alerts: ea }); }}>
                {label(t)}: {v === undefined ? "mode" : v ? "on" : "off"}
              </button>
            );
          })}
        </div>
      </details>
      <div className="space-y-1">
        <button className="btn" onClick={recommend}>Recommend replays for these follows</button>
        {error && <p className="text-red-400">{error}</p>}
        {recs && (
          <div className="text-muted">
            <p>{recs.note}</p>
            {recs.items.length > 0 && <ul className="list-disc pl-4">{recs.items.map((m) => <li key={m.match_id}>{m.match_id}: {m.team1.name} v {m.team2.name}, {m.start_date} ({m.reason})</li>)}</ul>}
            {(recs.unmatched.players.length > 0 || recs.unmatched.teams.length > 0) && (
              <p className="text-amber-300">Not found in recommended replays: {[...recs.unmatched.players, ...recs.unmatched.teams].map((x) => names[x] ?? x).join(", ")}</p>
            )}
          </div>
        )}
      </div>
    </div>
  );
}
