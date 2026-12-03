"use client";

// M1 development interface: proves backend connectivity, dataset readiness and the real catalogue.
// Not the final showcase (M7/M8). All data comes from the API; nothing is hardcoded.

import { useEffect, useState } from "react";
import {
  api,
  ApiError,
  type CompetitionId,
  type DatasetInfo,
  type MatchDetail,
  type MatchSummary,
  type Page,
  type PlayerResult,
  type Readiness,
  type TeamResult,
} from "@/lib/api";
import ReplayPanel from "./replay";

const COMPETITIONS: { id: CompetitionId; label: string }[] = [
  { id: "ipl", label: "IPL" },
  { id: "t20i", label: "T20I" },
  { id: "odi", label: "ODI" },
];

function message(e: unknown): string {
  return e instanceof ApiError || e instanceof Error ? e.message : "Unexpected error";
}

/** Fetch whenever deps change; cancels stale requests so a slow response never overwrites a newer one. */
function useApi<T>(path: string | null, params: Record<string, string | number | boolean | string[] | undefined>) {
  const key = JSON.stringify([path, params]);
  // Result is tagged with the request key it belongs to; loading is derived, not stored.
  const [state, setState] = useState<{ key: string; data: T | null; error: string | null } | null>(null);
  useEffect(() => {
    if (path === null) return;
    const ctrl = new AbortController();
    api<T>(path, params, ctrl.signal)
      .then((data) => setState({ key, data, error: null }))
      .catch((e: unknown) => {
        if ((e as Error).name !== "AbortError") setState({ key, data: null, error: message(e) });
      });
    return () => ctrl.abort();
    // params is captured through key (its serialisation); listing the object would refetch every render.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [key]);
  const current = state?.key === key;
  return {
    data: current ? state.data : (state?.data ?? null), // keep previous page visible while loading
    error: current ? state.error : null,
    loading: path !== null && !current,
  };
}

function Card({ title, children, right }: { title: string; children: React.ReactNode; right?: React.ReactNode }) {
  return (
    <section className="rounded-xl border border-white/10 bg-panel p-4">
      <div className="mb-3 flex items-center justify-between gap-2">
        <h2 className="text-sm font-semibold uppercase tracking-wide text-muted">{title}</h2>
        {right}
      </div>
      {children}
    </section>
  );
}

function Status({ loading, error }: { loading: boolean; error: string | null }) {
  if (error) return <p className="text-sm text-red-400">{error}</p>;
  if (loading) return <p className="text-sm text-muted">Loading…</p>;
  return null;
}

function Pager({ page, total, size, onPage }: { page: number; total: number; size: number; onPage: (p: number) => void }) {
  const last = Math.max(1, Math.ceil(total / size));
  return (
    <div className="mt-3 flex items-center gap-2 text-sm text-muted">
      <button className="btn" disabled={page <= 1} onClick={() => onPage(page - 1)}>Prev</button>
      <span className="tabular-nums">Page {page} / {last} · {total.toLocaleString()} results</span>
      <button className="btn" disabled={page >= last} onClick={() => onPage(page + 1)}>Next</button>
    </div>
  );
}

function DatasetPanel() {
  const ready = useApi<Readiness>("/api/ready", {});
  const ds = useApi<DatasetInfo>(ready.data?.ready ? "/api/dataset" : null, {});
  const badge = ready.error ? "Backend unreachable" : ready.data?.ready ? "Dataset ready" : ready.loading ? "Checking…" : "Dataset not ready";
  const ok = !!ready.data?.ready;
  return (
    <Card title="Backend & dataset" right={<span className={`rounded-full px-2 py-0.5 text-xs ${ok ? "bg-accent/20 text-accent" : "bg-red-500/20 text-red-300"}`}>{badge}</span>}>
      <Status loading={ready.loading} error={ready.error ?? (ready.data && !ok ? ready.data.detail : null)} />
      {ds.data && (
        <div className="space-y-3 text-sm">
          <p className="text-muted">Build <span className="text-fg">{ds.data.build_version}</span> · built {ds.data.built_at}</p>
          <table className="w-full tabular-nums">
            <thead className="text-left text-muted"><tr><th>Competition</th><th className="text-right">Matches</th><th className="text-right">Replay-ready</th><th className="text-right">Span</th></tr></thead>
            <tbody>
              {ds.data.competitions.map((c) => (
                <tr key={c.competition_id} className="border-t border-white/5">
                  <td>{c.name}</td>
                  <td className="text-right">{c.matches.toLocaleString()}</td>
                  <td className="text-right">{c.replay_available.toLocaleString()}</td>
                  <td className="text-right">{c.first_match.slice(0, 4)}–{c.last_match.slice(0, 4)}</td>
                </tr>
              ))}
            </tbody>
          </table>
          <p className="text-xs text-muted">{ds.data.scope_note}</p>
          <p className="text-xs text-muted">{ds.data.attribution} ({ds.data.licence.name})</p>
        </div>
      )}
    </Card>
  );
}

function MatchDetailPanel({ id, onClose, onReplay }: { id: string; onClose: () => void; onReplay: (id: string) => void }) {
  const m = useApi<MatchDetail>(`/api/matches/${encodeURIComponent(id)}`, {});
  return (
    <Card title="Match metadata" right={<button className="btn" onClick={onClose}>Close</button>}>
      <Status loading={m.loading} error={m.error} />
      {m.data && (
        <dl className="grid grid-cols-[auto_1fr] gap-x-4 gap-y-1 text-sm">
          <dt className="text-muted">Match</dt><dd>{m.data.team1.name} v {m.data.team2.name}</dd>
          <dt className="text-muted">Event</dt><dd>{m.data.event_name ?? "—"} {m.data.event_stage ?? (m.data.event_match_number ? `#${m.data.event_match_number}` : "")}</dd>
          <dt className="text-muted">Date</dt><dd className="tabular-nums">{m.data.start_date}</dd>
          <dt className="text-muted">Venue</dt><dd>{m.data.venue_name ?? "—"}</dd>
          <dt className="text-muted">Format</dt><dd>{m.data.match_type}, {m.data.scheduled_overs ?? "?"} overs, {m.data.balls_per_over} balls/over</dd>
          <dt className="text-muted">Toss</dt><dd>{m.data.toss.team ? `${m.data.toss.team.name} chose to ${m.data.toss.decision}` : "Not recorded"}</dd>
          <dt className="text-muted">Replay</dt>
          <dd>{m.data.replay_available ? <button className="btn btn-on" onClick={() => onReplay(m.data!.match_id)}>Start replay</button> : "Not available"}</dd>
          <dt className="text-muted">Result</dt><dd className="text-muted">Hidden until the replay reaches the end</dd>
          <dt className="text-muted">Source</dt><dd className="text-xs text-muted">{m.data.provenance.source} {m.data.provenance.source_file}, rev {m.data.provenance.source_revision ?? "?"}</dd>
        </dl>
      )}
    </Card>
  );
}

function MatchesPanel({ onSelect }: { onSelect: (id: string) => void }) {
  const [comps, setComps] = useState<CompetitionId[]>([]);
  const [q, setQ] = useState("");
  const [replayOnly, setReplayOnly] = useState(false);
  const [page, setPage] = useState(1);
  const res = useApi<Page<MatchSummary>>("/api/matches", {
    competition: comps, q: q.trim() || undefined, replay_available: replayOnly || undefined, page, page_size: 15,
  });
  const toggle = (id: CompetitionId) => {
    setPage(1);
    setComps((c) => (c.includes(id) ? c.filter((x) => x !== id) : [...c, id]));
  };
  return (
    <Card title="Match catalogue">
      <div className="mb-3 flex flex-wrap items-center gap-2">
        {COMPETITIONS.map((c) => (
          <button key={c.id} className={`btn ${comps.includes(c.id) ? "btn-on" : ""}`} onClick={() => toggle(c.id)} aria-pressed={comps.includes(c.id)}>{c.label}</button>
        ))}
        <label className="flex items-center gap-1 text-sm text-muted">
          <input type="checkbox" checked={replayOnly} onChange={(e) => { setPage(1); setReplayOnly(e.target.checked); }} /> Replay-ready only
        </label>
        <input className="input ml-auto" placeholder="Team, venue, city or event" value={q} onChange={(e) => { setPage(1); setQ(e.target.value); }} aria-label="Search matches" />
      </div>
      <Status loading={res.loading} error={res.error} />
      {res.data && (
        <>
          <ul className="divide-y divide-white/5 text-sm">
            {res.data.items.map((m) => (
              <li key={m.match_id}>
                <button className="flex w-full items-center gap-3 py-2 text-left hover:bg-white/5" onClick={() => onSelect(m.match_id)}>
                  <span className="w-24 shrink-0 tabular-nums text-muted">{m.start_date}</span>
                  <span className="w-12 shrink-0 text-xs uppercase text-accent">{m.competition_id}</span>
                  <span className="flex-1">{m.team1.name} v {m.team2.name}<span className="block text-xs text-muted">{m.event_name}{m.event_stage ? ` · ${m.event_stage}` : ""} · {m.venue_name}</span></span>
                  {m.replay_available && <span className="text-xs text-accent">replay</span>}
                </button>
              </li>
            ))}
          </ul>
          {res.data.items.length === 0 && <p className="text-sm text-muted">No matches.</p>}
          <Pager page={page} total={res.data.total} size={res.data.page_size} onPage={setPage} />
        </>
      )}
    </Card>
  );
}

function SearchPanel<T extends { name: string; matches: { competition_id: string; matches: number }[]; first_match: string | null; last_match: string | null }>(
  { title, path, minLength, idKey, extra }: { title: string; path: string; minLength: number; idKey: keyof T; extra?: (r: T) => string },
) {
  const [q, setQ] = useState("");
  const active = q.trim().length >= minLength;
  const res = useApi<Page<T>>(active ? path : null, { q: q.trim() || undefined, page_size: 10 });
  return (
    <Card title={title}>
      <input className="input mb-3 w-full" placeholder={`Search ${title.toLowerCase()}${minLength ? ` (min ${minLength} chars)` : ""}`} value={q} onChange={(e) => setQ(e.target.value)} aria-label={`Search ${title}`} />
      {active && <Status loading={res.loading} error={res.error} />}
      {active && res.data && (
        <ul className="space-y-1 text-sm">
          {res.data.items.map((r) => (
            <li key={String(r[idKey])} className="flex justify-between gap-2">
              <span>{r.name}{extra?.(r) ? <span className="text-xs text-muted"> · {extra(r)}</span> : null}</span>
              <span className="tabular-nums text-muted">{r.matches.map((c) => `${c.competition_id.toUpperCase()} ${c.matches}`).join(" · ")}</span>
            </li>
          ))}
          {res.data.items.length === 0 && <li className="text-muted">No results.</li>}
          {res.data.total > res.data.items.length && <li className="text-xs text-muted">Showing {res.data.items.length} of {res.data.total}</li>}
        </ul>
      )}
      <p className="mt-2 text-xs text-muted">Match counts in available ball-by-ball data.</p>
    </Card>
  );
}

export default function DevConsole() {
  const [selected, setSelected] = useState<string | null>(null);
  const [replay, setReplay] = useState<string | null>(null);
  return (
    <main className="mx-auto grid w-full max-w-6xl gap-4 p-4 md:grid-cols-[3fr_2fr] md:p-8">
      <header className="md:col-span-2">
        <h1 className="text-xl font-semibold">Cricket Companion · Data foundation</h1>
        <p className="text-sm text-muted">Development interface (M1 catalogue, M2 replay). Real Cricsheet data via the backend API; match results are revealed only at the end of a replay.</p>
      </header>
      {replay && (
        <div className="md:col-span-2">
          <ReplayPanel key={replay} matchId={replay} onClose={() => setReplay(null)} />
        </div>
      )}
      <div className="space-y-4">
        <MatchesPanel onSelect={setSelected} />
      </div>
      <div className="space-y-4">
        <DatasetPanel />
        {selected && <MatchDetailPanel id={selected} onClose={() => setSelected(null)} onReplay={setReplay} />}
        <SearchPanel<PlayerResult> title="Players" path="/api/players" minLength={2} idKey="player_id" />
        <SearchPanel<TeamResult> title="Teams" path="/api/teams" minLength={1} idKey="team_id" extra={(t) => (t.former_names.length ? `formerly ${t.former_names.join(", ")}` : "")} />
      </div>
    </main>
  );
}
