"use client";

// F6 summaries (M6). The deterministic catch-up / match-so-far card comes with the feed response and renders at once;
// the optional AI narration is requested separately (POST /api/replay/{id}/summary) so a slow or failed provider never
// delays the facts. The post-match report is offered only once the replay reaches the completion event.

import { useState } from "react";
import { apiPost, type CatchUp, type Depth, type Preferences, type SummaryResponse } from "@/lib/api";
import { useLatest } from "@/shared/use-latest";
import { SourceBadge } from "@/shared/source-badge";

const TITLE: Record<CatchUp["kind"], string> = {
  catch_up: "While you were away", match_so_far: "Match so far", post_match: "Post-match report",
};
// Player figures arrive as {runs, balls, out, wickets, legal_balls}; show them as cricket text, not raw keys.
const figures = (x: Record<string, unknown>) => Object.entries(x)
  .map(([k, v]) => (k === "out" ? (v ? "out" : "not out") : `${String(v)} ${k.replace("legal_balls", "legal balls")}`)).join(", ");
const NARRATIVE_ORDER = ["headline", "what_happened", "what_mattered_to_you", "situation_change", "what_matters_now"];

function Narration({ matchId, prefs, kind, position, lastSeen }: {
  matchId: string; prefs: Preferences; kind: CatchUp["kind"]; position: number; lastSeen: number | null;
}) {
  const key = `${matchId}|${kind}|${lastSeen}|${position}|${JSON.stringify(prefs)}`;
  const r = useLatest<SummaryResponse>(key, () => apiPost<SummaryResponse>(`/api/replay/${encodeURIComponent(matchId)}/summary`,
    { preferences: prefs, position, kind, last_seen: kind === "catch_up" ? lastSeen : null, narrate: true }));
  const n = r.data?.narration;
  if (r.error) return <p className="text-red-400">Narration unavailable: {r.error}</p>;
  if (!n) return <p className="text-muted">{r.busy ? "Preparing the AI summary…" : null}</p>;
  return (
    <div className="space-y-0.5 rounded border border-white/10 p-1.5">
      <SourceBadge source={n.source} reason={n.reason} />
      {n.narrative
        ? NARRATIVE_ORDER.filter((k) => n.narrative?.[k]).map((k) => (
          <p key={k} className={k === "headline" ? "font-medium" : ""}>{n.narrative![k]}</p>))
        : null}
    </div>
  );
}

export function SummaryCard({ f, matchId, prefs, onDismiss }: {
  f: CatchUp; matchId: string; prefs: Preferences; onDismiss?: () => void;
}) {
  return (
    <div className="space-y-1 rounded-lg border border-accent/40 bg-accent/5 p-2">
      <div className="flex items-center justify-between gap-2">
        <span className="font-medium">
          {TITLE[f.kind]} {f.kind === "catch_up" ? `(positions ${f.from_position}–${f.to_position}, ${f.legal_balls} balls, ${f.missed_events} events)` : ""}
        </span>
        {onDismiss && <button className="btn" onClick={onDismiss}>Dismiss</button>}
      </div>
      {f.result && <p className="font-medium text-accent">{f.result}</p>}
      {f.score_changes.map((s) => (
        <p key={s.innings} className="tabular-nums">
          Inns {s.innings} {s.batting_team}: {s.from ?? "not started"} → {s.to}{s.closed ? " (closed)" : ""}
          {f.kind === "catch_up" && s.interval_legal_balls > 0 && (
            <span className="text-muted"> · this interval {s.interval_runs}/{s.interval_wickets} in {s.interval_legal_balls} balls{s.interval_run_rate !== null ? `, RR ${s.interval_run_rate}` : ""}</span>
          )}
        </p>
      ))}
      {f.required_now !== null && (
        <p className="tabular-nums">Required: {f.required_then ?? "—"} → {f.required_now}
          {f.required_rate_now !== null ? ` (rate ${f.required_rate_then ?? "—"} → ${f.required_rate_now})` : ""}</p>
      )}
      {f.players.map((p) => (
        <p key={`${p.player_id}:${p.innings}:${p.kind}`} className="tabular-nums">
          {p.name} ({p.kind}, inns {p.innings}): this interval {figures(p.interval) || "—"}; match total {figures(p.total)}
        </p>
      ))}
      {Object.entries(f.events_by_innings).map(([inn, evs]) => (
        <div key={inn}><p className="text-muted">{inn}</p><ul className="list-disc pl-4">{evs.map((e) => <li key={e.id}>{e.title ?? e.text}</li>)}</ul></div>
      ))}
      <Narration matchId={matchId} prefs={prefs} kind={f.kind} position={f.to_position}
        lastSeen={f.kind === "catch_up" ? f.from_position : null} />
      <p className="text-[10px] text-muted">{f.note}</p>
    </div>
  );
}

/** Post-match report on demand; the backend refuses it before the completion event. */
export function PostMatchReport({ matchId, prefs, position, depth }: { matchId: string; prefs: Preferences; position: number; depth: Depth }) {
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
    return <SummaryCard f={report.summary} matchId={matchId} prefs={prefs} onDismiss={() => setReport(null)} />;
  }
  return (
    <div className="flex items-center gap-2">
      <button className="btn" onClick={load} disabled={busy}>{busy ? "Preparing…" : `Post-match report (${depth})`}</button>
      {report && !report.summary && <span className="text-muted">{report.reason}</span>}
      {error && <span className="text-red-400">{error}</span>}
    </div>
  );
}
