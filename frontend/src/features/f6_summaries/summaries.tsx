"use client";

// F6 summaries (M6, product view M7–M8, concise by default M7–M8-R). The deterministic catch-up / match-so-far card
// comes with the feed response and renders at once; AI narration is requested separately (POST
// /api/replay/{id}/summary) so a slow or failed provider never delays the facts. A return from absence narrates
// automatically (the key moment); match-so-far and post-match narration are requested on demand, so keeping a summary
// current never triggers repeated model calls. Each card states the moment it summarises; an older match-so-far card
// says so and offers an explicit refresh.
// Default view: how the score changed, the most important moment, the chase need and the AI headline plus "what
// matters now". "Full catch-up" opens every narrative section, followed players' figures and the full timeline.

import { useState } from "react";
import { ChevronDown, RefreshCw, Sparkles, X } from "lucide-react";
import { apiPost, type CatchUp, type MatchEvent, type Preferences, type SummaryResponse } from "@/lib/api";
import { useLatest } from "@/shared/use-latest";
import { SourceBadge } from "@/shared/source-badge";
import { fixed, overs } from "@/shared/cricket";
import { ErrorNote, Skeleton } from "@/shared/ui";

const TITLE: Record<CatchUp["kind"], string> = { catch_up: "While you were away", match_so_far: "Match so far", post_match: "Your match report" };
const FULL_ORDER = ["what_happened", "what_mattered_to_you", "situation_change", "what_matters_now"];
const RANK: Record<string, number> = { critical: 0, important: 1, notable: 2, routine: 3 };

/** Interval figures read as cricket: "11 off 7" (batting) or "0/4 from 5 balls" (bowling). */
function interval(kind: "batting" | "bowling", x: Record<string, number | boolean>): string {
  if (kind === "batting") return `${x.runs ?? 0} off ${x.balls ?? 0}`;
  return `${x.wickets ?? 0}/${x.runs ?? 0} from ${x.legal_balls ?? 0} balls`;
}
function total(kind: "batting" | "bowling", x: Record<string, number | boolean>): string {
  if (kind === "batting") return `${x.runs} (${x.balls})${x.out ? ", out" : ", not out"}`;
  return `${x.wickets}/${x.runs} (${overs(Number(x.legal_balls))} ov)`;
}

/** The single most important missed moment: an actual event (not a running chase summary) of the highest
 * significance, the fan's own players first, latest on ties. */
function keyMoment(f: CatchUp): MatchEvent | null {
  const every = Object.values(f.events_by_innings).flat();
  const events = every.filter((e) => e.type !== "situation");
  const all = events.length ? events : every;
  if (!all.length) return null;
  return [...all].sort((a, b) => (RANK[a.significance] ?? 4) - (RANK[b.significance] ?? 4)
    || Number(b.relevance === "direct") - Number(a.relevance === "direct") || b.position - a.position)[0];
}

/** The chase while away, in plain words: what was needed then, what is needed now, and whether the asking rate rose
 * or fell (a difference of the two reported rates, nothing more). */
function ChaseChange({ f }: { f: CatchUp }) {
  const then = f.required_rate_then, now = f.required_rate_now;
  const diff = then !== null && now !== null ? now - then : null;
  return (
    <div className="rounded-lg bg-sunk px-2.5 py-1.5">
      <p>Needed <b>{f.required_then}</b>{then !== null ? ` at ${fixed(then)} an over` : ""}; now <b>{f.required_now}</b>{now !== null ? ` at ${fixed(now)} an over` : ""}.</p>
      {diff !== null && Math.abs(diff) >= 0.01 && <p className={diff > 0 ? "text-warn" : "text-success"}>The asking rate {diff > 0 ? "rose" : "fell"} by {fixed(Math.abs(diff))} an over while you were away.</p>}
    </div>
  );
}

function Narration({ matchId, prefs, kind, position, lastSeen, full }: {
  matchId: string; prefs: Preferences; kind: CatchUp["kind"]; position: number; lastSeen: number | null; full: boolean;
}) {
  const key = `${matchId}|${kind}|${lastSeen}|${position}|${JSON.stringify(prefs)}`;
  const r = useLatest<SummaryResponse>(key, () => apiPost<SummaryResponse>(`/api/replay/${encodeURIComponent(matchId)}/summary`,
    { preferences: prefs, position, kind, last_seen: kind === "catch_up" ? lastSeen : null, narrate: true }));
  const n = r.data?.narration;
  if (r.error) return <SourceBadge source="fallback" reason="AI summary unavailable right now; the facts here are complete" />;
  if (!n) return <div aria-busy className="space-y-1.5"><p className="flex items-center gap-1 text-[10px] font-medium text-accent"><Sparkles size={11} aria-hidden />Writing your summary…</p><Skeleton lines={2} /></div>;
  if (!n.narrative) return <SourceBadge source={n.source} reason={n.reason} />;
  const sections = full ? FULL_ORDER : ["what_matters_now"];
  return (
    <div className="arrive space-y-1.5 rounded-lg bg-sunk p-2.5">
      <SourceBadge source={n.source} reason={n.reason} />
      {n.narrative.headline && <p className="text-[13px] font-semibold leading-snug">{n.narrative.headline}</p>}
      {sections.filter((k) => n.narrative?.[k]).map((k) => <p key={k} className="text-xs leading-relaxed">{n.narrative![k]}</p>)}
    </div>
  );
}

export function SummaryCard({ f, matchId, prefs, position, onDismiss, onRefresh, initiallyOpen = true }: {
  f: CatchUp; matchId: string; prefs: Preferences; position: number; onDismiss?: () => void; onRefresh?: (c: CatchUp) => void;
  initiallyOpen?: boolean;
}) {
  const [open, setOpen] = useState(initiallyOpen);
  const [narrate, setNarrate] = useState(f.kind === "catch_up");
  const [full, setFull] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const last = f.score_changes.at(-1);
  const older = f.kind === "match_so_far" && f.to_position < position;
  const events = Object.entries(f.events_by_innings);
  const moment = keyMoment(f);
  const refresh = () => {
    setBusy(true);
    apiPost<SummaryResponse>(`/api/replay/${encodeURIComponent(matchId)}/summary`, { preferences: prefs, position, kind: "match_so_far", narrate: false })
      .then((r) => { if (r.summary) onRefresh?.(r.summary); setError(null); setNarrate(false); })
      .catch((e: unknown) => setError(e instanceof Error ? e.message : "Refresh failed"))
      .finally(() => setBusy(false));
  };
  // Fan-facing progress in cricket terms (overs and balls), never internal event counts.
  const subtitle = f.kind === "catch_up" ? `You missed ${overs(f.legal_balls)} overs (${f.legal_balls} balls)` : `As at ${last?.to ?? "the start"}${older ? " · the match has moved on" : ""}`;
  return (
    <section data-tour="summary" className={`arrive overflow-hidden rounded-2xl ${f.kind === "catch_up" ? "bg-accent/10" : "bg-panel"}`} aria-label={TITLE[f.kind]}>
      <div className="flex items-start gap-2 px-3 pt-3">
        <button className="min-w-0 flex-1 text-left" aria-expanded={open} onClick={() => setOpen(!open)}>
          <h3 className="flex items-center gap-1 text-sm font-semibold">{TITLE[f.kind]}{!initiallyOpen && <ChevronDown size={14} className={`text-muted ${open ? "rotate-180" : ""}`} aria-hidden />}</h3>
          <p className="text-[11px] text-muted">{subtitle}</p>
        </button>
        {older && open && onRefresh && <button className="btn btn-sm" onClick={refresh} disabled={busy} aria-label="Refresh match so far"><RefreshCw size={12} aria-hidden />{busy ? "…" : "Update"}</button>}
        {onDismiss && <button className="btn btn-sm btn-ghost" onClick={onDismiss} aria-label="Dismiss summary"><X size={14} /></button>}
      </div>
      {open && (
        <div className="space-y-2.5 p-3 pt-2">
          {error && <ErrorNote message={error} />}
          {f.result && <p className="text-sm font-semibold text-accent">{f.result}</p>}
          <ul className="space-y-1.5 text-xs">
            {f.score_changes.map((s) => (
              <li key={s.innings}>
                <p><span className="font-semibold">{s.batting_team}</span>{s.closed ? <span className="text-muted"> · innings closed</span> : null}</p>
                {f.kind === "catch_up"
                  ? <p className="text-[15px] font-bold leading-snug">{s.from ?? "Not started"} <span className="text-muted">→</span> {s.to}</p>
                  : <p className="text-[15px] font-bold leading-snug">{s.to}</p>}
                {f.kind === "catch_up" && s.interval_legal_balls > 0 && (
                  <p className="text-muted">{s.interval_runs} runs and {s.interval_wickets} {s.interval_wickets === 1 ? "wicket" : "wickets"} in {overs(s.interval_legal_balls)} overs while you were away</p>
                )}
              </li>
            ))}
            {f.required_now !== null && (f.kind === "catch_up" && f.required_then !== null
              ? <li><ChaseChange f={f} /></li>
              : <li>Needs {f.required_now} more runs{f.required_rate_now !== null ? `, ${fixed(f.required_rate_now)} an over` : ""}</li>)}
          </ul>
          {moment && f.kind === "catch_up" && (
            <p className="rounded-lg border-l-[3px] border-accent bg-accent/5 px-2.5 py-1.5 text-xs"><span className="block text-[10px] font-semibold text-accent">Biggest moment</span>{moment.title ?? moment.text}{moment.score ? <span className="text-muted"> ({moment.score})</span> : null}</p>
          )}
          {narrate
            ? <Narration matchId={matchId} prefs={prefs} kind={f.kind} position={f.to_position} lastSeen={f.kind === "catch_up" ? f.from_position : null} full={full} />
            : <button className="btn btn-sm" onClick={() => setNarrate(true)}><Sparkles size={12} aria-hidden />Summarise with AI</button>}
          <button className="flex w-full items-center justify-between border-t border-line pt-2 text-left text-xs font-medium text-muted hover:text-fg" aria-expanded={full} onClick={() => setFull(!full)}>
            {f.kind === "catch_up" ? `Full catch-up: your players and all ${f.missed_events} moments` : "Full summary: players and every moment"}<ChevronDown size={14} className={full ? "rotate-180" : ""} aria-hidden />
          </button>
          {full && (
            <div className="arrive space-y-2.5">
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
              {events.map(([inn, evs]) => (
                <div key={inn}><p className="label">{inn}</p>
                  <ol className="space-y-0.5 text-xs">{evs.map((e) => <li key={e.id} className="flex gap-2"><span className="w-16 shrink-0 text-muted">{e.score ?? ""}</span><span>{e.title ?? e.text}</span></li>)}</ol>
                </div>
              ))}
              <p className="text-[10px] text-muted">{f.note}</p>
            </div>
          )}
          {f.kind === "catch_up" && onDismiss && <button className="btn btn-sm btn-dark w-full" onClick={onDismiss}>Back to the match</button>}
        </div>
      )}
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
      <button className="btn btn-primary w-full" data-tour="report" onClick={load} disabled={busy}>{busy ? "Preparing…" : "Open your match report"}</button>
      {report && !report.summary && <span className="text-xs text-muted">{report.reason}</span>}
      {error && <ErrorNote message={error} />}
    </div>
  );
}
