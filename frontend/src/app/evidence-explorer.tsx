"use client";

// M3 development evidence explorer. Shows what the historical engine computed for the current replay position:
// adaptive candidates (most specific first), tiers, counts, uncertainty, scope, broadening and paginated sources.
// Developer tool, not the final UI. Every number comes from the backend; nothing is computed or rounded here.

import { useState } from "react";
import { api, apiPost, ApiError, type Analysis, type AnalysisResponse, type Evidence, type EvidenceBlock, type RecoveryQuery, type SourcesPage, type Tier } from "@/lib/api";

const TIER_STYLE: Record<Tier, string> = {
  stronger: "bg-emerald-500/20 text-emerald-300",
  standard: "bg-sky-500/20 text-sky-300",
  limited: "bg-amber-500/20 text-amber-300",
  insufficient: "bg-white/5 text-muted",
  invalid: "bg-red-500/20 text-red-300",
};

const label = (k: string) => k.replaceAll("_", " ");
const show = (v: unknown) => (v === null || v === undefined ? "—" : String(v));

export function TierBadge({ tier }: { tier: Tier }) {
  return <span className={`rounded px-1.5 py-0.5 text-xs ${TIER_STYLE[tier]}`}>{tier}</span>;
}

function Block({ b }: { b: EvidenceBlock }) {
  const unc = b.uncertainty;
  return (
    <div className="space-y-1">
      <p className="tabular-nums">
        <TierBadge tier={b.tier} /> {b.observations} {b.observation_unit} · {b.distinct_matches} matches
        {b.date_range ? ` · ${b.date_range[0]} to ${b.date_range[1]}` : ""}
      </p>
      {b.values ? (
        <p className="tabular-nums">{Object.entries(b.values).map(([k, v]) => `${label(k)} ${show(v)}`).join(" · ")}</p>
      ) : (
        <p className="text-muted">Insufficient sample: values withheld.</p>
      )}
      {b.numerator !== undefined && b.numerator !== null && (
        <p className="tabular-nums text-muted">numerator {b.numerator} / denominator {b.denominator}</p>
      )}
      {unc && unc.lower_pct != null && (
        <p className="tabular-nums">95% interval {unc.lower_pct}%–{unc.upper_pct}% <span className="text-muted">({unc.method}; {unc.note})</span></p>
      )}
      {unc && unc.lower_pct == null && <p className="text-muted">{unc.note}</p>}
      {unc?.denominator && <p className="text-muted">Outcome: {unc.outcome}; denominator: {unc.denominator}</p>}
      {b.matched_ranges && (
        <p className="tabular-nums text-muted">Matched ranges: {Object.entries(b.matched_ranges).map(([k, [lo, hi]]) => `${label(k)} ${show(lo)}–${show(hi)}`).join(" · ")}</p>
      )}
      {b.distribution && (
        <p className="tabular-nums">
          {Object.entries(b.distribution.percentiles).map(([k, v]) => `${k} ${v}`).join(" · ")} · min {b.distribution.min} · max {b.distribution.max}
          <span className="text-muted"> ({b.distribution.note})</span>
        </p>
      )}
    </div>
  );
}

/** GET an evidence-scoped resource; if the evidence was evicted (404), recompute it from its typed recovery query
 *  (same deterministic id) and retry once. */
export async function withRecovery<T>(get: () => Promise<T>, recovery?: RecoveryQuery | null): Promise<T> {
  try {
    return await get();
  } catch (e) {
    if (!(e instanceof ApiError) || e.status !== 404 || !recovery) throw e;
    await apiPost<Evidence>("/api/history/query", recovery);
    return get();
  }
}

export function Sources({ ev }: { ev: { id: string; recovery?: RecoveryQuery | null } }) {
  const [page, setPage] = useState<SourcesPage | null>(null);
  const [error, setError] = useState<string | null>(null);
  const load = (n: number) =>
    withRecovery(() => api<SourcesPage>(`/api/history/evidence/${ev.id}/sources`, { page: n, page_size: 10 }), ev.recovery)
      .then((p) => { setPage(p); setError(null); })
      .catch((e: unknown) => setError(e instanceof Error ? e.message : "Could not load sources"));
  if (!page) return <span>{error && <span className="mr-2 text-red-400">{error}</span>}<button className="btn text-xs" onClick={() => load(1)}>Show source matches</button></span>;
  const pages = Math.max(1, Math.ceil(page.total / page.page_size));
  return (
    <div className="space-y-1">
      {error && <p className="text-red-400">{error}</p>}
      <ul className="tabular-nums">
        {page.items.map((m) => (
          <li key={m.match_id}>{m.start_date} · {m.competition_id.toUpperCase()} · {m.team1} v {m.team2} · {m.venue ?? "venue unknown"} · {m.observations} obs · #{m.match_id}</li>
        ))}
      </ul>
      <div className="flex items-center gap-2">
        <button className="btn text-xs" disabled={page.page <= 1} onClick={() => load(page.page - 1)}>Prev</button>
        <span>Page {page.page} of {pages} ({page.total} matches)</span>
        <button className="btn text-xs" disabled={page.page >= pages} onClick={() => load(page.page + 1)}>Next</button>
      </div>
    </div>
  );
}

function CandidateDetail({ ev }: { ev: Evidence }) {
  const parts = Object.entries(ev.by_competition);
  return (
    <div className="space-y-2 border-l border-white/10 pl-3">
      <p><span className="text-muted">Subject: </span>{ev.subject}</p>
      <p><span className="text-muted">Scope: </span>{ev.scope_text}</p>
      {ev.binary_label && <p><span className="text-muted">Outcome counted: </span>{ev.binary_label}</p>}
      {ev.invalid_reason && <p className="text-red-300">{ev.invalid_reason}</p>}
      {ev.combined && <div><p className="text-muted">{parts.length > 1 ? "Combined" : "Result"}</p><Block b={ev.combined} /></div>}
      {parts.length > 1 && parts.map(([c, b]) => (
        <div key={c}><p className="text-muted">{c.toUpperCase()} contribution</p><Block b={b} /></div>
      ))}
      {ev.histogram && (
        <p className="tabular-nums">Distribution: {ev.histogram.map((h) => `${h.category}: ${h.count} (${show(h.pct)}%)`).join(" · ")}</p>
      )}
      <p className="text-muted">
        Relaxed: {ev.relaxed.length ? ev.relaxed.join(", ") : "nothing (most specific)"} · Exclusions: {ev.exclusions.rule}{" "}
        Replay match {show(ev.exclusions.replay_match)} excluded; {show(ev.exclusions.matches_excluded_for_data_quality)} matches excluded for data quality
        {ev.exclusions.data_quality_reasons?.length ? ` (${ev.exclusions.data_quality_reasons.join(", ")})` : ""}.
      </p>
      {ev.limitations.length > 0 && <ul className="list-disc pl-4 text-muted">{ev.limitations.map((l) => <li key={l}>{l}</li>)}</ul>}
      <p className="text-muted">Evidence {ev.id} · metric {ev.metric_id} v{ev.metric_version} · policy {ev.policy_version} · dataset {ev.dataset_version}</p>
      {ev.combined && ev.combined.distinct_matches > 0 && <Sources ev={ev} />}
    </div>
  );
}

function AnalysisCard({ a }: { a: Analysis }) {
  const [open, setOpen] = useState<number | null>(null);
  return (
    <div className="space-y-1 rounded-lg border border-white/10 p-3">
      <p className="font-medium">
        {a.title} <span className="text-xs text-muted">({a.metric_id})</span>
        {a.status === "insufficient" && <span className="ml-2 text-xs text-amber-300">No candidate has enough data. Nothing is shown to fans.</span>}
      </p>
      <table className="w-full text-left text-xs tabular-nums">
        <thead className="text-muted">
          <tr><th className="py-1">Candidate (most specific first)</th><th>Tier</th><th>Obs</th><th>Matches</th><th>Headline</th><th /></tr>
        </thead>
        <tbody>
          {a.candidates.map((c, i) => {
            const b = c.evidence.combined;
            const head = b?.values ? Object.entries(b.values).slice(0, 3).map(([k, v]) => `${label(k)} ${show(v)}`).join(" · ") : "—";
            return (
              <tr key={c.evidence.id} className={i === a.selected ? "bg-accent/10" : ""}>
                <td className="py-1">{i === a.selected ? "▶ " : ""}{c.label}</td>
                <td><TierBadge tier={c.evidence.tier} /></td>
                <td>{b ? b.observations : "—"}</td>
                <td>{b ? b.distinct_matches : "—"}</td>
                <td>{head}</td>
                <td><button className="text-accent" onClick={() => setOpen(open === i ? null : i)}>{open === i ? "hide" : "details"}</button></td>
              </tr>
            );
          })}
        </tbody>
      </table>
      {open !== null && <CandidateDetail ev={{ ...a.candidates[open].evidence, relaxed: a.candidates[open].relaxed }} />}
    </div>
  );
}

export default function EvidenceExplorer({ matchId, position }: { matchId: string; position: number }) {
  const [data, setData] = useState<AnalysisResponse | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);
  const [hidden, setHidden] = useState<Set<string>>(new Set());

  const analyse = () => {
    setLoading(true);
    api<AnalysisResponse>(`/api/replay/${encodeURIComponent(matchId)}/analysis`, { position })
      .then((d) => { setData(d); setError(null); })
      .catch((e: unknown) => setError(e instanceof Error ? e.message : "Analysis failed"))
      .finally(() => setLoading(false));
  };
  const toggle = (k: string) => setHidden((h) => { const n = new Set(h); if (n.has(k)) n.delete(k); else n.add(k); return n; });
  const stale = data !== null && data.position !== position;

  return (
    <details className="rounded-lg border border-white/10 p-3 text-sm">
      <summary className="cursor-pointer font-medium">Historical evidence explorer (development)</summary>
      <div className="mt-2 space-y-3">
        <div className="flex flex-wrap items-center gap-2">
          <button className="btn" onClick={analyse} disabled={loading}>{loading ? "Analysing…" : `Analyse position ${position}`}</button>
          {stale && <span className="text-xs text-amber-300">Showing position {data.position}; the replay has moved.</span>}
          {error && <span className="text-xs text-red-400">{error}</span>}
        </div>
        {data && (
          <>
            <p className="text-xs text-muted">
              Context (from the backend): {Object.entries(data.context).filter(([, v]) => v !== null).map(([k, v]) => `${label(k)} ${String(v)}`).join(" · ")}
            </p>
            <p className="text-xs text-muted">{data.selection_rule}</p>
            {data.analyses.length === 0 && <p className="text-muted">No analyses apply at this position (before play starts or between innings).</p>}
            <div className="flex flex-wrap gap-1 text-xs">
              {data.analyses.map((a) => (
                <label key={a.key} className="flex items-center gap-1 rounded bg-white/5 px-2 py-0.5">
                  <input type="checkbox" checked={!hidden.has(a.key)} onChange={() => toggle(a.key)} />{a.title}
                </label>
              ))}
            </div>
            {data.analyses.filter((a) => !hidden.has(a.key)).map((a) => <AnalysisCard key={a.key} a={a} />)}
          </>
        )}
      </div>
    </details>
  );
}
