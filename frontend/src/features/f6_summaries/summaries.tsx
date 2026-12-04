"use client";

// F6 summaries (M6, product view M7–M8). The deterministic catch-up / match-so-far card comes with the feed response
// and renders at once; AI narration is requested separately (POST /api/replay/{id}/summary) so a slow or failed
// provider never delays the facts. A return from absence narrates automatically (the key moment); a match-so-far or
// post-match narration is requested on demand, so keeping a summary current never triggers repeated model calls.
// Each card states the moment it summarises; an older match-so-far card says so and offers an explicit refresh.

import { useState } from "react";
import { ChevronDown, RefreshCw, Sparkles, X } from "lucide-react";
import { apiPost, type CatchUp, type Preferences, type SummaryResponse } from "@/lib/api";
import { useLatest } from "@/shared/use-latest";
import { SourceBadge } from "@/shared/source-badge";
import { fixed, overs } from "@/shared/cricket";
import { ErrorNote, Skeleton } from "@/shared/ui";

const TITLE: Record<CatchUp["kind"], string> = { catch_up: "While you were away", match_so_far: "Match so far", post_match: "Your match report" };
const NARRATIVE_ORDER = ["headline", "what_happened", "what_mattered_to_you", "situation_change", "what_matters_now"];

/** Interval figures read as cricket: "11 off 7" (batting) or "0/4 from 5 balls" (bowling). */
function interval(kind: "batting" | "bowling", x: Record<string, number | boolean>): string {
  if (kind === "batting") return `${x.runs ?? 0} off ${x.balls ?? 0}`;
  return `${x.wickets ?? 0}/${x.runs ?? 0} from ${x.legal_balls ?? 0} balls`;
}
function total(kind: "batting" | "bowling", x: Record<string, number | boolean>): string {
  if (kind === "batting") return `${x.runs} (${x.balls})${x.out ? ", out" : ", not out"}`;
  return `${x.wickets}/${x.runs} (${overs(Number(x.legal_balls))} ov)`;
}

function Narration({ matchId, prefs, kind, position, lastSeen }: {
  matchId: string; prefs: Preferences; kind: CatchUp["kind"]; position: number; lastSeen: number | null;
}) {
  const key = `${matchId}|${kind}|${lastSeen}|${position}|${JSON.stringify(prefs)}`;
  const r = useLatest<SummaryResponse>(key, () => apiPost<SummaryResponse>(`/api/replay/${encodeURIComponent(matchId)}/summary`,
    { preferences: prefs, position, kind, last_seen: kind === "catch_up" ? lastSeen : null, narrate: true }));
  const n = r.data?.narration;
  if (r.error) return <SourceBadge source="fallback" reason="AI summary unavailable right now; the facts above are complete" />;
  if (!n) return <div aria-busy className="space-y-1.5"><p className="flex items-center gap-1 text-[10px] text-accent"><Sparkles size={11} aria-hidden />Writing your summary…</p><Skeleton lines={3} /></div>;
  if (!n.narrative) return <SourceBadge source={n.source} reason={n.reason} />;
  return (
    <div className="arrive space-y-1.5 rounded-lg border border-accent/20 bg-accent/[0.04] p-2.5">
      <SourceBadge source={n.source} reason={n.reason} />
      {NARRATIVE_ORDER.filter((k) => n.narrative?.[k]).map((k) => (
        <p key={k} className={k === "headline" ? "text-sm font-medium" : "text-xs leading-relaxed"}>{n.narrative![k]}</p>))}
    </div>
  );
}

export function SummaryCard({ f, matchId, prefs, position, onDismiss, onRefresh }: {
  f: CatchUp; matchId: string; prefs: Preferences; position: number; onDismiss?: () => void; onRefresh?: (c: CatchUp) => void;
}) {
  const [narrate, setNarrate] = useState(f.kind === "catch_up");
  const [timeline, setTimeline] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const last = f.score_changes.at(-1);
  const older = f.kind === "match_so_far" && f.to_position < position;
  const events = Object.entries(f.events_by_innings);
  const refresh = () => {
    setBusy(true);
    apiPost<SummaryResponse>(`/api/replay/${encodeURIComponent(matchId)}/summary`, { preferences: prefs, position, kind: "match_so_far", narrate: false })
      .then((r) => { if (r.summary) onRefresh?.(r.summary); setError(null); setNarrate(false); })
      .catch((e: unknown) => setError(e instanceof Error ? e.message : "Refresh failed"))
      .finally(() => setBusy(false));
  };
  return (
    <section className="arrive space-y-2.5 rounded-xl border border-accent/30 bg-panel p-3" aria-label={TITLE[f.kind]}>
      <div className="flex items-start justify-between gap-2">
        <div>
          <h3 className="text-sm font-semibold">{TITLE[f.kind]}</h3>
          <p className="text-[10px] text-muted">
            {f.kind === "catch_up" ? `${f.legal_balls} legal balls and ${f.missed_events} events since you left` : `As at ${last?.to ?? "the start"}`}
            {older ? " · the match has moved on since" : ""}
          </p>
        </div>
        <span className="flex gap-1">
          {older && onRefresh && <button className="btn btn-sm" onClick={refresh} disabled={busy} aria-label="Refresh match so far"><RefreshCw size={12} aria-hidden />{busy ? "…" : "Refresh"}</button>}
          {onDismiss && <button className="btn btn-sm btn-ghost" onClick={onDismiss} aria-label="Dismiss summary"><X size={14} /></button>}
        </span>
      </div>
      {error && <ErrorNote message={error} />}
      {f.result && <p className="text-sm font-medium text-accent">{f.result}</p>}
      <ul className="space-y-1 text-xs">
        {f.score_changes.map((s) => (
          <li key={s.innings}>
            <span className="font-medium">{s.batting_team}</span>: {f.kind === "catch_up" ? `${s.from ?? "not started"} → ${s.to}` : s.to}{s.closed ? " (innings closed)" : ""}
            {f.kind === "catch_up" && s.interval_legal_balls > 0 && (
              <span className="block text-muted">While away: {s.interval_runs}/{s.interval_wickets} in {s.interval_legal_balls} balls{s.interval_run_rate !== null ? ` (run rate ${s.interval_run_rate})` : ""}</span>
            )}
          </li>
        ))}
        {f.required_now !== null && (f.kind === "catch_up" && f.required_then !== null
          ? <li>Required: {f.required_then} → {f.required_now}{f.required_rate_now !== null ? ` (rate ${fixed(f.required_rate_then)} → ${fixed(f.required_rate_now)})` : ""}</li>
          : <li>Required: {f.required_now} runs{f.required_rate_now !== null ? ` (rate ${fixed(f.required_rate_now)})` : ""}</li>)}
      </ul>
      {f.players.length > 0 && (
        <div className="space-y-1">
          <p className="label">Your players</p>
          <ul className="space-y-0.5 text-xs">
            {f.players.map((p) => (
              <li key={`${p.player_id}:${p.innings}:${p.kind}`}>
                <span className="font-medium">{p.name}</span> <span className="text-muted">({p.kind})</span>
                {f.kind === "catch_up" ? <> · while away {interval(p.kind, p.interval)} · match {total(p.kind, p.total)}</> : <> · {total(p.kind, p.total)}</>}
              </li>
            ))}
          </ul>
        </div>
      )}
      {events.length > 0 && (
        <div>
          <button className="flex w-full items-center justify-between text-left" aria-expanded={timeline} onClick={() => setTimeline(!timeline)}>
            <span className="label">{f.kind === "catch_up" ? "What you missed" : "Key moments"} ({events.reduce((n, [, e]) => n + e.length, 0)})</span>
            <ChevronDown size={14} className={timeline ? "rotate-180" : ""} aria-hidden />
          </button>
          {timeline && events.map(([inn, evs]) => (
            <div key={inn} className="mt-1"><p className="text-[10px] text-muted">{inn}</p>
              <ol className="space-y-0.5 text-xs">{evs.map((e) => <li key={e.id} className="flex gap-2"><span className="w-16 shrink-0 text-muted">{e.score ?? ""}</span><span>{e.title ?? e.text}</span></li>)}</ol>
            </div>
          ))}
        </div>
      )}
      {narrate
        ? <Narration matchId={matchId} prefs={prefs} kind={f.kind} position={f.to_position} lastSeen={f.kind === "catch_up" ? f.from_position : null} />
        : <button className="btn btn-sm" onClick={() => setNarrate(true)}><Sparkles size={12} aria-hidden />Summarise with AI</button>}
      <p className="text-[10px] text-muted">{f.note}</p>
    </section>
  );
}

/** Post-match report on demand; the backend refuses it before the completion event. */
export function PostMatchReport({ matchId, prefs, position }: { matchId: string; prefs: Preferences; position: number }) {
  const [report, setReport] = useState<SummaryResponse | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const load = () => {
    setBusy(true);
    apiPost<SummaryResponse>(`/api/replay/${encodeURIComponent(matchId)}/summary`, { preferences: prefs, position, kind: "post_match", narrate: false })
      .then((r) => { setReport(r); setError(null); })
      .catch((e: unknown) => setError(e instanceof Error ? e.message : "Report failed"))
      .finally(() => setBusy(false));
  };
  if (report?.summary && report.position === position) {
    return <SummaryCard f={report.summary} matchId={matchId} prefs={prefs} position={position} onDismiss={() => setReport(null)} />;
  }
  return (
    <div className="flex flex-wrap items-center gap-2">
      <button className="btn btn-primary" onClick={load} disabled={busy}>{busy ? "Preparing…" : "Open your match report"}</button>
      {report && !report.summary && <span className="text-xs text-muted">{report.reason}</span>}
      {error && <ErrorNote message={error} />}
    </div>
  );
}
