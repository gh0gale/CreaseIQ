"use client";

// Replay catalogue (M7–M8), shared by onboarding, the workspace match picker and the companion's Matches tab.
//   Featured        the four curated replays (metadata from GET /api/matches/{id}; outcomes stay hidden)
//   Recommended     F1 recommendations for a persona's follows (POST /api/personas/recommendations), with partial
//                   coverage explained; nothing is hardcoded
//   Browse          searchable catalogue with IPL / T20I / ODI filters and replay availability

import { useEffect, useState } from "react";
import { CalendarDays, MapPin, Play } from "lucide-react";
import { api, apiPost, type CompetitionId, type MatchDetail, type MatchSummary, type Page, type Preferences, type Recommendations } from "@/lib/api";
import { Empty, ErrorNote, Skeleton, TeamBadge, errorText } from "@/shared/ui";
import { usePersonas } from "@/features/f1_tracking/personas";
import { FEATURED } from "./store";

const FEATURE_NOTE: Record<string, string> = {
  "1473458": "Guided demo · Kohli, Bumrah and two very different fans",
  "1473489": "Jadeja-focused intelligence",
  "1512772": "T20I with eligible IPL + T20I evidence",
  "1466426": "ODI-specific match and player intelligence",
};
const COMPS: { id: CompetitionId; label: string }[] = [{ id: "ipl", label: "IPL" }, { id: "t20i", label: "T20I" }, { id: "odi", label: "ODI" }];

function MatchRow({ m, note, current, onPick }: { m: MatchSummary; note?: string; current?: boolean; onPick: (id: string) => void }) {
  return (
    <button disabled={!m.replay_available} onClick={() => onPick(m.match_id)}
      className={`group flex w-full items-center gap-3 rounded-xl border p-2.5 text-left transition-colors ${current ? "border-accent/50 bg-accent/5" : "border-line bg-panel hover:border-white/20"} disabled:opacity-50`}>
      <span className="flex flex-col gap-1"><TeamBadge id={m.team1.team_id} name={m.team1.name} /><TeamBadge id={m.team2.team_id} name={m.team2.name} /></span>
      <span className="min-w-0 flex-1">
        <span className="block truncate text-sm font-medium">{m.team1.name} v {m.team2.name}</span>
        <span className="flex flex-wrap items-center gap-x-2 text-[11px] text-muted">
          <span className="font-medium text-fg/80">{m.competition_id.toUpperCase()}</span>
          <span className="inline-flex items-center gap-0.5"><CalendarDays size={10} aria-hidden />{m.start_date}</span>
          {m.venue_name && <span className="inline-flex min-w-0 items-center gap-0.5 truncate"><MapPin size={10} aria-hidden />{m.venue_name}</span>}
        </span>
        {note && <span className="block text-[11px] text-accent">{note}</span>}
      </span>
      <span className="text-[10px] text-muted">{current ? "Now playing" : m.replay_available ? <Play size={14} className="text-accent" aria-label="Replay" /> : "No replay"}</span>
    </button>
  );
}

export function Featured({ onPick, current }: { onPick: (id: string) => void; current?: string }) {
  const [items, setItems] = useState<MatchDetail[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  useEffect(() => {
    Promise.all(FEATURED.map((id) => api<MatchDetail>(`/api/matches/${id}`))).then(setItems).catch((e: unknown) => setError(errorText(e)));
  }, []);
  if (error) return <ErrorNote message={error} />;
  if (!items) return <Skeleton lines={4} />;
  return <ul className="space-y-1.5">{items.map((m) => <li key={m.match_id}><MatchRow m={m} note={FEATURE_NOTE[m.match_id]} current={m.match_id === current} onPick={onPick} /></li>)}</ul>;
}

export function Recommended({ prefs, onPick, current }: { prefs: Preferences; onPick: (id: string) => void; current?: string }) {
  const names = usePersonas((s) => s.names);
  const [r, setR] = useState<{ key: string; data: Recommendations | null; error: string | null } | null>(null);
  const key = JSON.stringify([prefs.players, prefs.teams]);
  useEffect(() => {
    let alive = true;
    apiPost<Recommendations>("/api/personas/recommendations", prefs)
      .then((d) => { if (alive) setR({ key, data: d, error: null }); })
      .catch((e: unknown) => { if (alive) setR({ key, data: null, error: errorText(e) }); });
    return () => { alive = false; };
    // the request depends only on follows (the key); other preference edits do not change recommendations
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [key]);
  if (!prefs.players.length && !prefs.teams.length) return <Empty>Follow a player or team to get replay recommendations.</Empty>;
  if (!r || r.key !== key) return <Skeleton lines={3} />;
  if (r.error) return <ErrorNote message={r.error} />;
  const d = r.data!;
  const missing = [...d.unmatched.players, ...d.unmatched.teams];
  return (
    <div className="space-y-1.5">
      <p className="text-[11px] text-muted">{d.note}</p>
      <ul className="space-y-1.5">{d.items.map((m) => <li key={m.match_id}><MatchRow m={m} note={m.reason} current={m.match_id === current} onPick={onPick} /></li>)}</ul>
      {!d.items.length && <Empty>No replay features your follows yet. Try a featured match.</Empty>}
      {missing.length > 0 && <p className="text-[11px] text-warn">Not in any recommended replay: {missing.map((x) => names[x] ?? x).join(", ")}. The closest matches are shown instead.</p>}
    </div>
  );
}

export function Browse({ onPick, current }: { onPick: (id: string) => void; current?: string }) {
  const [comps, setComps] = useState<CompetitionId[]>([]);
  const [q, setQ] = useState("");
  const [page, setPage] = useState(1);
  const [res, setRes] = useState<{ key: string; data: Page<MatchSummary> | null; error: string | null } | null>(null);
  const key = JSON.stringify([comps, q.trim(), page]);
  useEffect(() => {
    const c = new AbortController();
    const t = setTimeout(() => {
      api<Page<MatchSummary>>("/api/matches", { competition: comps, q: q.trim() || undefined, replay_available: true, page, page_size: 8 }, c.signal)
        .then((d) => setRes({ key, data: d, error: null }))
        .catch((e: unknown) => { if ((e as Error).name !== "AbortError") setRes({ key, data: null, error: errorText(e) }); });
    }, 250);
    return () => { clearTimeout(t); c.abort(); };
    // comps, q and page are captured through key
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [key]);
  const d = res?.data;
  const last = d ? Math.max(1, Math.ceil(d.total / d.page_size)) : 1;
  return (
    <div className="space-y-2">
      <div className="flex flex-wrap gap-1.5">
        {COMPS.map((c) => {
          const on = comps.includes(c.id);
          return <button key={c.id} className={`btn btn-sm ${on ? "btn-on" : ""}`} aria-pressed={on}
            onClick={() => { setPage(1); setComps(on ? comps.filter((x) => x !== c.id) : [...comps, c.id]); }}>{c.label}</button>;
        })}
        <input className="input min-w-0 flex-1" placeholder="Team, venue, city or season" value={q} onChange={(e) => { setPage(1); setQ(e.target.value); }} aria-label="Search replays" />
      </div>
      {res?.error && <ErrorNote message={res.error} />}
      {!d && !res?.error && <Skeleton lines={4} />}
      {d && (
        <>
          {d.items.length ? <ul className="space-y-1.5">{d.items.map((m) => <li key={m.match_id}><MatchRow m={m} current={m.match_id === current} onPick={onPick} /></li>)}</ul>
            : <Empty>No replays match. Try fewer words or another competition.</Empty>}
          <div className="flex items-center justify-between text-[11px] text-muted">
            <button className="btn btn-sm" disabled={page <= 1} onClick={() => setPage(page - 1)}>Previous</button>
            <span>Page {page} of {last} · {d.total.toLocaleString()} replays</span>
            <button className="btn btn-sm" disabled={page >= last} onClick={() => setPage(page + 1)}>Next</button>
          </div>
        </>
      )}
      <p className="text-[10px] text-muted">Results stay hidden until a replay reaches them.</p>
    </div>
  );
}
