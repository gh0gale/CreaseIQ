"use client";

// Historical evidence presentation (M3 explorer, layered fan view in M7–M8). Every number comes from the backend;
// nothing is computed or rounded here. Exports:
//   TierBadge      evidence quality as text plus colour
//   EvidenceDetail full evidence record for one reference: definition, values, numerator/denominator, sample, dates,
//                  cutoff, competitions, filters, matched ranges, broadening, uncertainty, limitations, sources
//   Sources        paginated source matches (evicted evidence is recovered from its typed query)
//   EvidenceExplorer (default) every adaptive candidate at a position, for Behind the Intelligence

import { useEffect, useState } from "react";
import { api, apiPost, ApiError, type Analysis, type AnalysisResponse, type Evidence, type EvidenceBlock, type RecoveryQuery,
  type SourcesPage, type Tier } from "@/lib/api";
import { ErrorNote, Skeleton } from "./ui";

const TIER: Record<Tier, [string, string]> = {
  stronger: ["Stronger evidence", "bg-accent/15 text-accent"],
  standard: ["Standard evidence", "bg-info/15 text-info"],
  limited: ["Limited sample", "bg-warn/15 text-warn"],
  insufficient: ["Insufficient: values withheld", "bg-white/5 text-muted"],
  invalid: ["Invalid", "bg-danger/15 text-danger"],
};

const label = (k: string) => k.replaceAll("_", " ");
const show = (v: unknown) => (v === null || v === undefined ? "—" : String(v));

export function TierBadge({ tier, short = false }: { tier: Tier; short?: boolean }) {
  const [text, tone] = TIER[tier] ?? TIER.insufficient;
  return <span className={`inline-flex rounded px-1.5 py-0.5 text-[10px] font-medium ${tone}`}>{short ? tier : text}</span>;
}

/** Median and middle-half band of a historical distribution (not an interval, not a forecast). */
function RangeBar({ p }: { p: { percentiles: Record<string, number>; min: number; max: number } }) {
  const lo = p.min, hi = p.max, span = hi - lo || 1;
  const at = (v: number) => `${((v - lo) / span) * 100}%`;
  const q1 = p.percentiles.p25, med = p.percentiles.p50 ?? p.percentiles.median, q3 = p.percentiles.p75;
  if (q1 === undefined || q3 === undefined || med === undefined) return null;
  return (
    <figure className="space-y-1" aria-label={`Historical spread: middle half ${q1} to ${q3}, median ${med}`}>
      <div className="relative h-2 rounded bg-white/5">
        <div className="absolute inset-y-0 rounded bg-info/30" style={{ left: at(q1), width: `calc(${at(q3)} - ${at(q1)})` }} />
        <div className="absolute inset-y-[-3px] w-0.5 bg-info" style={{ left: at(med) }} />
      </div>
      <figcaption className="flex justify-between text-[10px] text-muted"><span>min {lo}</span><span>middle half {q1}–{q3} · median {med}</span><span>max {hi}</span></figcaption>
    </figure>
  );
}

function Block({ b }: { b: EvidenceBlock }) {
  const unc = b.uncertainty;
  return (
    <div className="space-y-1.5">
      <p className="text-muted">{b.observations} {b.observation_unit} · {b.distinct_matches} matches{b.date_range ? ` · ${b.date_range[0]} to ${b.date_range[1]}` : ""}</p>
      {b.values ? (
        <dl className="grid grid-cols-2 gap-x-3 gap-y-0.5 sm:grid-cols-3">
          {Object.entries(b.values).map(([k, v]) => <div key={k} className="flex justify-between gap-2"><dt className="text-muted">{label(k)}</dt><dd>{show(v)}</dd></div>)}
        </dl>
      ) : <p className="text-muted">Sample below the reliability minimum: values withheld.</p>}
      {b.numerator !== undefined && b.numerator !== null && <p>Counted {b.numerator} of {b.denominator}</p>}
      {unc && unc.lower_pct != null && <p>95% interval {unc.lower_pct}%–{unc.upper_pct}% <span className="text-muted">({unc.method}; {unc.note})</span></p>}
      {unc && unc.lower_pct == null && <p className="text-muted">{unc.note}</p>}
      {unc?.denominator && <p className="text-muted">Outcome: {unc.outcome}; out of: {unc.denominator}</p>}
      {b.matched_ranges && <p className="text-muted">Matched situations: {Object.entries(b.matched_ranges).map(([k, [lo, hi]]) => `${label(k)} ${show(lo)}–${show(hi)}`).join(" · ")}</p>}
      {b.distribution && <RangeBar p={b.distribution} />}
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
    withRecovery(() => api<SourcesPage>(`/api/history/evidence/${ev.id}/sources`, { page: n, page_size: 8 }), ev.recovery)
      .then((p) => { setPage(p); setError(null); })
      .catch((e: unknown) => setError(e instanceof Error ? e.message : "Could not load sources"));
  if (!page) return <span className="flex items-center gap-2">{error && <ErrorNote message={error} />}<button className="btn btn-sm" onClick={() => load(1)}>Show source matches</button></span>;
  const pages = Math.max(1, Math.ceil(page.total / page.page_size));
  return (
    <div className="space-y-1">
      {error && <ErrorNote message={error} />}
      <ul className="divide-y divide-line">
        {page.items.map((m) => (
          <li key={m.match_id} className="flex flex-wrap justify-between gap-x-2 py-1">
            <span>{m.team1} v {m.team2}</span>
            <span className="text-muted">{m.start_date} · {m.competition_id.toUpperCase()} · {m.observations} obs</span>
          </li>
        ))}
      </ul>
      <div className="flex items-center gap-2">
        <button className="btn btn-sm" disabled={page.page <= 1} onClick={() => load(page.page - 1)}>Previous</button>
        <span className="text-muted">Page {page.page} of {pages} · {page.total} matches</span>
        <button className="btn btn-sm" disabled={page.page >= pages} onClick={() => load(page.page + 1)}>Next</button>
      </div>
    </div>
  );
}

type MetricDef = { metric_id: string; label: string; thresholds: number[]; threshold_unit: string };
let METRICS: Promise<Record<string, MetricDef>> | null = null;
const metricInfo = (): Promise<Record<string, MetricDef>> => (METRICS ??= api<MetricDef[]>("/api/history/metrics")
  .then((ms) => Object.fromEntries(ms.map((m) => [m.metric_id, m])))
  .catch((): Record<string, MetricDef> => { METRICS = null; return {}; }));

function EvidenceRecord({ ev }: { ev: Evidence }) {
  const [def, setDef] = useState<{ label: string; thresholds: number[]; threshold_unit: string } | null>(null);
  useEffect(() => { metricInfo().then((m) => setDef(m[ev.metric_id] ?? null)); }, [ev.metric_id]);
  const parts = Object.entries(ev.by_competition);
  const filters = Object.entries(ev.filters).filter(([k, v]) => v !== null && !["exclude_match_id", "exclude_reasons", "cutoff", "competitions", "format"].includes(k)
    && !(Array.isArray(v) && v.length === 0));
  return (
    <div className="space-y-2 text-xs">
      <div className="flex flex-wrap items-center gap-2"><TierBadge tier={ev.tier} /><span className="font-medium">{ev.metric_label}</span><span className="text-muted">· {ev.subject}</span></div>
      {def && <p className="text-muted">Reliability tiers for this metric start at {def.thresholds.join(" / ")} {def.threshold_unit} (limited / standard / stronger).</p>}
      <p><span className="text-muted">Scope: </span>{ev.scope_text}</p>
      <p className="text-muted">Historical cutoff: only matches completed before {show(ev.cutoff)}; this replay match is excluded. Competitions: {ev.competitions.map((c) => c.toUpperCase()).join(" + ")}{parts.length > 1 ? " (combined, disclosed)" : ""}.</p>
      {filters.length > 0 && <p className="text-muted">Filters: {filters.map(([k, v]) => `${label(k)} ${Array.isArray(v) ? v.join(", ") : String(v)}`).join(" · ")}</p>}
      <p className="text-muted">Broadened: {ev.relaxed.length ? ev.relaxed.map(label).join(", ") : "nothing (most specific comparison)"}</p>
      {ev.binary_label && <p><span className="text-muted">Outcome counted: </span>{ev.binary_label}</p>}
      {ev.combined && <Block b={ev.combined} />}
      {parts.length > 1 && parts.map(([c, b]) => <div key={c} className="border-l border-line pl-2"><p className="label">{c.toUpperCase()} contribution</p><Block b={b} /></div>)}
      {ev.histogram && <p>Distribution: {ev.histogram.map((h) => `${h.category}: ${h.count} (${show(h.pct)}%)`).join(" · ")}</p>}
      {ev.limitations.length > 0 && <ul className="list-disc space-y-0.5 pl-4 text-warn">{ev.limitations.map((l) => <li key={l}>{l}</li>)}</ul>}
      <p className="text-[10px] text-muted">{show(ev.exclusions.matches_excluded_for_data_quality)} matches excluded for data quality · metric {ev.metric_id} v{ev.metric_version} · policy {ev.policy_version} · {ev.dataset_version}</p>
      {ev.combined && ev.combined.distinct_matches > 0 && <Sources ev={ev} />}
    </div>
  );
}

/** Full evidence record for one reference, loaded on demand (with recovery if evicted). */
export function EvidenceDetail({ id, recovery }: { id: string; recovery: RecoveryQuery | null }) {
  const [ev, setEv] = useState<Evidence | null>(null);
  const [error, setError] = useState<string | null>(null);
  useEffect(() => {
    let alive = true;
    withRecovery(() => api<Evidence>(`/api/history/evidence/${id}`), recovery)
      .then((e) => { if (alive) setEv(e); })
      .catch((e: unknown) => { if (alive) setError(e instanceof Error ? e.message : "Evidence unavailable"); });
    return () => { alive = false; };
  }, [id, recovery]);
  if (error) return <ErrorNote message={error} />;
  if (!ev) return <Skeleton lines={3} />;
  return <EvidenceRecord ev={ev} />;
}

function AnalysisCard({ a }: { a: Analysis }) {
  const [open, setOpen] = useState<number | null>(null);
  return (
    <div className="space-y-1 rounded-lg border border-line p-3">
      <p className="font-medium">{a.title} <span className="text-[10px] text-muted">({a.metric_id})</span>
        {a.status === "insufficient" && <span className="ml-2 text-[10px] text-warn">No candidate has enough data: nothing is shown to fans.</span>}</p>
      <div className="overflow-x-auto">
        <table className="w-full min-w-[480px] text-left text-[11px]">
          <thead className="text-muted"><tr><th className="py-1">Comparison (most specific first)</th><th>Tier</th><th>Obs</th><th>Matches</th><th>Headline values</th><th /></tr></thead>
          <tbody>
            {a.candidates.map((c, i) => {
              const b = c.evidence.combined;
              const head = b?.values ? Object.entries(b.values).slice(0, 3).map(([k, v]) => `${label(k)} ${show(v)}`).join(" · ") : "withheld";
              return (
                <tr key={c.evidence.id} className={`border-t border-line ${i === a.selected ? "bg-accent/10" : ""}`}>
                  <td className="py-1">{i === a.selected ? "Selected: " : ""}{c.label}</td>
                  <td><TierBadge tier={c.evidence.tier} short /></td>
                  <td>{b ? b.observations : "—"}</td><td>{b ? b.distinct_matches : "—"}</td><td>{head}</td>
                  <td><button className="text-accent" onClick={() => setOpen(open === i ? null : i)}>{open === i ? "hide" : "inspect"}</button></td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
      {open !== null && <EvidenceRecord ev={{ ...a.candidates[open].evidence, relaxed: a.candidates[open].relaxed }} />}
    </div>
  );
}

/** Every adaptive comparison the historical engine evaluated at a position (Behind the Intelligence). */
export default function EvidenceExplorer({ matchId, position }: { matchId: string; position: number }) {
  const [data, setData] = useState<AnalysisResponse | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);
  const analyse = () => {
    setLoading(true);
    api<AnalysisResponse>(`/api/replay/${encodeURIComponent(matchId)}/analysis`, { position })
      .then((d) => { setData(d); setError(null); })
      .catch((e: unknown) => setError(e instanceof Error ? e.message : "Analysis failed"))
      .finally(() => setLoading(false));
  };
  const stale = data !== null && data.position !== position;
  return (
    <div className="space-y-3 text-xs">
      <div className="flex flex-wrap items-center gap-2">
        <button className="btn btn-sm" onClick={analyse} disabled={loading}>{loading ? "Analysing…" : "Evaluate all comparison populations here"}</button>
        {stale && <span className="text-warn">Showing an earlier replay moment; the replay has moved.</span>}
        {error && <ErrorNote message={error} />}
      </div>
      {data && (
        <>
          <p className="text-muted">{data.selection_rule}</p>
          {data.analyses.length === 0 && <p className="text-muted">No analyses apply here (before play starts or between innings).</p>}
          {data.analyses.map((a) => <AnalysisCard key={a.key} a={a} />)}
        </>
      )}
    </div>
  );
}
