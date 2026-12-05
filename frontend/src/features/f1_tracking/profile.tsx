"use client";

// F1 preferences (M5 editor, product view M7–M8). Building blocks shared by the Profile tab and onboarding:
//   SearchPicker      global player or team search (permanent follows)
//   MatchPlayers      this match's revealed participants only (temporary watchlist; never future substitutes)
//   NaturalLanguage   the fan's own statement -> structured proposal; nothing changes until confirmed; ambiguous
//                     names are resolved by choosing; manual editing keeps working when AI is unavailable
//   InterestPicker, DepthPicker, Chips
//   Profile (default) the Profile tab: follows, interests, depth, alerts, explicit event alerts, reset preset
// Preferences apply to the next feed request: current intelligence is re-ranked; only future alerts follow new settings.

import { useEffect, useState } from "react";
import { RotateCcw, Search, Sparkles, X } from "lucide-react";
import { api, apiPost, type AIStatus, EVENT_TYPES, INTERESTS, type Depth, type Interest, type InterpretResponse, type Page, type Participant,
  type PlayerResult, type Preferences, type TeamResult } from "@/lib/api";
import { SourceBadge } from "@/shared/source-badge";
import { ErrorNote, Segmented, TeamBadge } from "@/shared/ui";
import { human } from "@/shared/cricket";
import { ALERT_MODES } from "@/features/f2_events/notifications";
import { usePersonas } from "./personas";

export const INTEREST_LABEL: Record<Interest, string> = {
  batting: "Batting", bowling: "Bowling", matchups: "Batter v bowler", pressure: "Pressure moments",
  team_performance: "Team position", historical_records: "History and records", player_performance: "Player form",
};
export const DEPTHS: { value: Depth; label: string; hint: string }[] = [
  { value: "simple", label: "Simple", hint: "Plain words, one takeaway" },
  { value: "balanced", label: "Balanced", hint: "The key statistic and why it matters" },
  { value: "advanced", label: "Advanced", hint: "Scope, sample, uncertainty and method" },
];

type Hit = { id: string; name: string; detail: string };

export function SearchPicker({ kind, onPick, exclude = [] }: { kind: "player" | "team"; onPick: (id: string, name: string) => void; exclude?: string[] }) {
  const [q, setQ] = useState("");
  const [hits, setHits] = useState<Hit[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  const find = () => {
    if (q.trim().length < 2) return;
    const req = kind === "player"
      ? api<Page<PlayerResult>>("/api/players", { q: q.trim(), page_size: 8 }).then((r) => r.items.map((x) => ({ id: x.player_id, name: x.name,
        detail: x.matches.map((c) => `${c.competition_id.toUpperCase()} ${c.matches}`).join(" · ") })))
      : api<Page<TeamResult>>("/api/teams", { q: q.trim(), page_size: 8 }).then((r) => r.items.map((x) => ({ id: x.team_id, name: x.name,
        detail: x.matches.map((c) => `${c.competition_id.toUpperCase()} ${c.matches}`).join(" · ") })));
    req.then((h) => { setHits(h); setError(null); }).catch((e: unknown) => setError(e instanceof Error ? e.message : "Search failed"));
  };
  const label = kind === "player" ? "Search players" : "Search teams";
  return (
    <div className="space-y-1.5">
      <form className="flex gap-1.5" onSubmit={(e) => { e.preventDefault(); find(); }}>
        <input className="input min-w-0 flex-1" value={q} placeholder={kind === "player" ? "e.g. Bumrah, Jadeja" : "e.g. Mumbai, India"}
          onChange={(e) => setQ(e.target.value)} aria-label={label} />
        <button className="btn" type="submit" disabled={q.trim().length < 2} aria-label={label}><Search size={14} aria-hidden /></button>
      </form>
      {error && <ErrorNote message={error} onRetry={find} />}
      {hits && (hits.length ? (
        <ul className="divide-y divide-line rounded-lg border border-line">
          {hits.filter((h) => !exclude.includes(h.id)).map((h) => (
            <li key={h.id}>
              <button className="flex w-full items-center gap-2 px-2.5 py-2 text-left text-sm hover:bg-sunk" onClick={() => { onPick(h.id, h.name); setHits(null); setQ(""); }}>
                {kind === "team" && <TeamBadge id={h.id} name={h.name} />}<span className="flex-1">{h.name}</span><span className="text-[10px] text-muted">{h.detail}</span>
              </button>
            </li>
          ))}
        </ul>
      ) : <p className="text-xs text-muted">No {kind === "player" ? "players" : "teams"} found. Try a surname or a shorter word.</p>)}
      <p className="text-[10px] text-muted">Match counts in available ball-by-ball data.</p>
    </div>
  );
}

export function Chips({ ids, names, onRemove, empty }: { ids: string[]; names: Record<string, string>; onRemove: (id: string) => void; empty: string }) {
  if (!ids.length) return <p className="text-xs text-muted">{empty}</p>;
  return (
    <ul className="flex flex-wrap gap-1.5">
      {ids.map((id) => (
        <li key={id}><button className="chip bg-accent/10 py-1 text-fg hover:bg-danger/15" onClick={() => onRemove(id)} aria-label={`Remove ${names[id] ?? id}`}>{names[id] ?? id}<X size={11} aria-hidden /></button></li>
      ))}
    </ul>
  );
}

export function MatchPlayers({ matchId, position, onPick, exclude }: { matchId: string; position: number; onPick: (id: string, name: string) => void; exclude: string[] }) {
  const [q, setQ] = useState("");
  const [list, setList] = useState<Participant[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  const load = () => api<Participant[]>(`/api/replay/${encodeURIComponent(matchId)}/participants`, { position })
    .then((r) => { setList(r); setError(null); })
    .catch((e: unknown) => setError(e instanceof Error ? e.message : "Could not load this match's players"));
  const hits = (list ?? []).filter((x) => !exclude.includes(x.player_id) && (x.name ?? x.player_id).toLowerCase().includes(q.trim().toLowerCase())).slice(0, 14);
  if (!list) return <span className="flex items-center gap-2"><button className="btn btn-sm" onClick={load}>Add a player from this match</button>{error && <ErrorNote message={error} />}</span>;
  return (
    <div className="space-y-1.5">
      <input className="input w-full" value={q} placeholder="Filter this match's players" onChange={(e) => setQ(e.target.value)} aria-label="Filter this match's players" />
      <ul className="flex flex-wrap gap-1.5">
        {hits.map((h) => (
          <li key={h.player_id}><button className="chip py-1 hover:bg-accent/15" onClick={() => { onPick(h.player_id, h.name ?? h.player_id); setQ(""); }}>
            + {h.name}<span className="text-[9px] text-muted">{h.team ? ` · ${h.team}` : ""}</span></button></li>
        ))}
        {!hits.length && <li className="text-xs text-muted">No revealed player matches.</li>}
      </ul>
      <p className="text-[10px] text-muted">Only players revealed so far in this replay are listed.</p>
    </div>
  );
}

export function NaturalLanguage({ prefs, onApply }: { prefs: Preferences; onApply: (p: Preferences, names: Record<string, string>) => void }) {
  const [text, setText] = useState("");
  const [busy, setBusy] = useState(false);
  const [r, setR] = useState<InterpretResponse | null>(null);
  const [error, setError] = useState<string | null>(null);
  // New AI interpretation needs live generation; on the public demo it is off, so say so before the fan types.
  const [live, setLive] = useState<boolean | null>(null);
  useEffect(() => {
    api<AIStatus>("/api/ai/status").then((s) => setLive(s.mock || (s.generation ?? "enabled") === "enabled")).catch(() => setLive(null));
  }, []);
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
      ambiguous: r.ambiguous.filter((a) => a.mention !== mention), changes: [...r.changes, `${action === "add" ? "Follow" : "Unfollow"} ${name}`] });
  };
  return (
    <div className="space-y-2 rounded-xl border border-line bg-panel p-3">
      <p className="flex items-center gap-1.5 text-sm font-medium"><Sparkles size={14} className="text-accent" aria-hidden />Tell us in your own words</p>
      <textarea className="input w-full py-2" rows={2} maxLength={500} value={text} onChange={(e) => setText(e.target.value)}
        placeholder="I follow Jasprit Bumrah and Mumbai Indians. Keep it short and only alert me for big moments." aria-label="Describe your preferences" />
      <button className="btn btn-sm" onClick={interpret} disabled={busy || live === false || text.trim().length < 3}>{busy ? "Reading…" : "Suggest settings"}</button>
      {live === false && <p className="text-xs text-muted">AI setup from your own words is switched off on this public demo. Choose players, teams and alerts manually below.</p>}
      {error && <ErrorNote message={`${error}. You can still set everything manually below.`} />}
      {r && (
        <div className="arrive space-y-1.5 text-xs">
          <SourceBadge source={r.source} reason={r.reason} />
          {r.changes.length > 0 ? <ul className="list-disc space-y-0.5 pl-4">{r.changes.map((c) => <li key={c}>{c}</li>)}</ul> : <p className="text-muted">No changes proposed.</p>}
          {r.ambiguous.map((a) => (
            <div key={a.mention}><p className="text-warn">Which {a.mention} did you mean?</p>
              <ul className="mt-1 flex flex-wrap gap-1.5">{a.options.map((o) => (
                <li key={o.id}><button className="chip py-1 hover:bg-accent/15" onClick={() => pickOption(a.mention, a.kind, a.action, o.id, o.name)}>{o.name}</button></li>))}</ul>
            </div>
          ))}
          {r.unresolved.length > 0 && <p className="text-warn">Not found: {r.unresolved.join(", ")}. Search for them manually.</p>}
          {r.notes.map((n) => <p key={n} className="text-muted">{n}</p>)}
          {r.proposal && r.changes.length > 0 && (
            <span className="flex gap-1.5">
              <button className="btn btn-sm btn-primary" onClick={() => { onApply(r.proposal!, r.names); setR(null); setText(""); }}>Apply these changes</button>
              <button className="btn btn-sm" onClick={() => setR(null)}>Discard</button>
            </span>
          )}
        </div>
      )}
    </div>
  );
}

export function InterestPicker({ value, onChange }: { value: Interest[]; onChange: (v: Interest[]) => void }) {
  return (
    <ul className="flex flex-wrap gap-1.5" aria-label="Interests">
      {INTERESTS.map((i) => {
        const on = value.includes(i);
        return <li key={i}><button className={`btn btn-sm ${on ? "btn-on" : ""}`} aria-pressed={on}
          onClick={() => onChange(on ? value.filter((x) => x !== i) : [...value, i])}>{INTEREST_LABEL[i]}</button></li>;
      })}
    </ul>
  );
}

function Section({ title, children, hint }: { title: string; children: React.ReactNode; hint?: string }) {
  return (
    <section className="space-y-2">
      <div><h3 className="text-sm font-medium">{title}</h3>{hint && <p className="text-[11px] text-muted">{hint}</p>}</div>
      {children}
    </section>
  );
}

export default function Profile({ personaId }: { personaId: string }) {
  const p = usePersonas((s) => s.personas[personaId]);
  const names = usePersonas((s) => s.names);
  const isPreset = usePersonas((s) => !!s.presets[personaId]);
  const { save, addNames, resetPreset, remove } = usePersonas.getState();
  if (!p) return null;
  const set = (patch: Partial<Preferences>) => save({ ...p, ...patch });
  return (
    <div className="space-y-5">
      <div className="flex items-center gap-2">
        <input className="input min-w-0 flex-1 font-medium" value={p.label} maxLength={40} onChange={(e) => set({ label: e.target.value || "Custom" })} aria-label="Profile name" />
        {isPreset && <button className="btn btn-sm" onClick={() => resetPreset(personaId)} title="Restore this preset's original preferences"><RotateCcw size={13} aria-hidden />Reset</button>}
        {!isPreset && <button className="btn btn-sm" onClick={() => remove(personaId)}>Delete</button>}
      </div>
      <NaturalLanguage prefs={p} onApply={(next, n) => { addNames(n); save({ ...next, persona_id: p.persona_id, label: p.label }); }} />
      <Section title="Teams you follow">
        <Chips ids={p.teams} names={names} empty="No teams yet." onRemove={(id) => set({ teams: p.teams.filter((x) => x !== id) })} />
        <SearchPicker kind="team" exclude={p.teams} onPick={(id, n) => { addNames({ [id]: n }); set({ teams: [...p.teams, id] }); }} />
      </Section>
      <Section title="Players you follow" hint="Permanent follows, across every match.">
        <Chips ids={p.players} names={names} empty="No players yet." onRemove={(id) => set({ players: p.players.filter((x) => x !== id) })} />
        <SearchPicker kind="player" exclude={p.players} onPick={(id, n) => { addNames({ [id]: n }); set({ players: [...p.players, id] }); }} />
      </Section>
      <Section title="What interests you"><InterestPicker value={p.interests} onChange={(interests) => set({ interests })} /></Section>
      <Section title="Explanation depth" hint={DEPTHS.find((d) => d.value === p.depth)?.hint}>
        <Segmented label="Explanation depth" value={p.depth} options={DEPTHS} onChange={(depth) => set({ depth })} />
      </Section>
      <Section title="Alerts" hint={ALERT_MODES.find((m) => m.value === p.alerts)?.hint}>
        <Segmented label="Alert mode" value={p.alerts} options={ALERT_MODES} onChange={(alerts) => set({ alerts })} />
        <details className="text-xs">
          <summary className="cursor-pointer text-muted">Fine-tune individual alert types</summary>
          <ul className="mt-2 flex flex-wrap gap-1.5">
            {EVENT_TYPES.map((t) => {
              const v = p.event_alerts[t];
              const next = v === undefined ? true : v ? false : undefined;
              return (
                <li key={t}><button className={`chip py-1 ${v === undefined ? "" : v ? "bg-accent/20 text-accent" : "bg-danger/15 text-danger"}`}
                  onClick={() => { const ea = { ...p.event_alerts }; if (next === undefined) delete ea[t]; else ea[t] = next; set({ event_alerts: ea }); }}>
                  {human(t)}: {v === undefined ? "by mode" : v ? "always" : "never"}</button></li>
              );
            })}
          </ul>
          <p className="mt-1 text-muted">Silent overrides everything.</p>
        </details>
      </Section>
    </div>
  );
}
