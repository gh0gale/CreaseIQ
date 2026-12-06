"use client";

// F6 summaries (M6, product view M7–M8, concise by default M7–M8-R). The deterministic catch-up / match-so-far card
// comes with the feed response and renders at once; AI narration is requested separately (POST
// /api/replay/{id}/summary) so a slow or failed provider never delays the facts. A return from absence narrates
// automatically (the key moment); match-so-far and post-match narration are requested on demand, so keeping a summary
// current never triggers repeated model calls. Each card states the moment it summarises; an older match-so-far card
// says so and offers an explicit refresh.
// Default catch-up view, readable in a few seconds: balls missed, before and now, runs and wickets while away, the one
// moment the fan missed, the chase now (with how the asking rate moved) and ONE takeaway (the AI's "what matters now",
// or nothing extra when AI is unavailable: the facts above are complete). Balanced and advanced detail add the fan's
// players while away; every figure is the same at every depth. "Full catch-up" opens every narrative section,
// followed players' figures and the full timeline.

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
function ChaseChange({ f, ballsLeft }: { f: CatchUp; ballsLeft: number | null }) {
  const then = f.required_rate_then, now = f.required_rate_now;
  const diff = then !== null && now !== null ? now - then : null;
  const team = f.score_changes.at(-1)?.batting_team ?? "The chasing side";
  return (
    <div className="rounded-lg bg-sunk px-2.5 py-1.5 text-xs">
      <p><b>{team}</b> now need <b>{f.required_now}</b>{ballsLeft !== null ? <> from <b>{ballsLeft}</b> balls</> : null}.</p>
      {diff !== null && Math.abs(diff) >= 0.01
        ? <p className={diff > 0 ? "text-warn" : "text-success"}>Required rate {diff > 0 ? "up" : "down"} from {fixed(then!)} to {fixed(now!)}.</p>
        : now !== null && <p className="text-muted">Required rate {fixed(now)} an over.</p>}
    </div>
  );
}

function Narration({ matchId, prefs, kind, position, lastSeen, full, shown }: {
  matchId: string; prefs: Preferences; kind: CatchUp["kind"]; position: number; lastSeen: number | null; full: boolean;
  shown: [number, number] | null;   // runs needed and balls left, when the chase box above already says them
}) {
  const key = `${matchId}|${kind}|${lastSeen}|${position}|${JSON.stringify(prefs)}`;
  const r = useLatest<SummaryResponse>(key, () => apiPost<SummaryResponse>(`/api/replay/${encodeURIComponent(matchId)}/summary`,
    { preferences: prefs, position, kind, last_seen: kind === "catch_up" ? lastSeen : null, narrate: true }));
  const n = r.data?.narration;
  if (r.error) return <SourceBadge source="fallback" reason="AI summary unavailable right now; the facts here are complete" />;
  if (!n) return <div aria-busy className="space-y-1.5"><p className="flex items-center gap-1 text-[10px] font-medium text-accent"><Sparkles size={11} aria-hidden />Writing your summary…</p><Skeleton lines={2} /></div>;
  if (!n.narrative) return <SourceBadge source={n.source} reason={n.reason} />;
  if (!full) {
    // One takeaway, not a second summary: the AI's "what matters now" (its headline repeats the figures above).
    // When it only restates the chase figures shown just above, it waits in Full catch-up (text never edited).
    const line = n.narrative.what_matters_now ?? n.narrative.headline;
    if (line && shown && shown.every((v) => new RegExp(`(^|\\D)${v}(\\D|$)`).test(line))) return <div className="space-y-0.5"><p className="text-xs text-muted">What matters now, in the AI summary: open Full catch-up.</p><SourceBadge source={n.source} reason={n.reason} /></div>;
    return (
      <div className="arrive space-y-1">
        <p className="text-[10px] font-semibold uppercase tracking-wide text-accent">What matters now</p>
        <p className="text-[13px] font-medium leading-snug">{line}</p>
        <SourceBadge source={n.source} reason={n.reason} />
      </div>
    );
  }
  return (
    <div className="arrive space-y-1.5 rounded-lg bg-sunk p-2.5">
      <SourceBadge source={n.source} reason={n.reason} />
      {n.narrative.headline && <p className="text-[13px] font-semibold leading-snug">{n.narrative.headline}</p>}
      {FULL_ORDER.filter((k) => n.narrative?.[k]).map((k) => <p key={k} className="text-xs leading-relaxed">{n.narrative![k]}</p>)}
    </div>
  );
}

export function SummaryCard({ f, matchId, prefs, position, onDismiss, onRefresh, initiallyOpen = true, ballsLeft = null }: {
  f: CatchUp; matchId: string; prefs: Preferences; position: number; onDismiss?: () => void; onRefresh?: (c: CatchUp) => void;
  initiallyOpen?: boolean; ballsLeft?: number | null;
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
  const away = f.kind === "catch_up";
  const subtitle = away ? `${f.legal_balls} ${f.legal_balls === 1 ? "ball" : "balls"} (${overs(f.legal_balls)} overs)` : `As at ${last?.to ?? "the start"}${older ? " · the match has moved on" : ""}`;
  const mine = away && prefs.depth !== "simple" ? f.players.filter((p) => Number(p.kind === "batting" ? p.interval.balls : p.interval.legal_balls) > 0) : [];
  return (
    <section data-tour="summary" className={`arrive overflow-hidden rounded-2xl ${f.kind === "catch_up" ? "bg-accent/10" : "bg-panel"}`} aria-label={TITLE[f.kind]}>
      <div className="flex items-start gap-2 px-3 pt-3">
        <button className="min-w-0 flex-1 text-left" aria-expanded={open} onClick={() => setOpen(!open)}>
          <h3 className="flex items-center gap-1 text-sm font-semibold">{TITLE[f.kind]}{!initiallyOpen && <ChevronDown size={14} className={`text-muted ${open ? "rotate-180" : ""}`} aria-hidden />}</h3>
          <p className="text-[11px] text-muted">{subtitle}</p>
        </button>
        {older && open && onRefresh && <button className="btn btn-sm" onClick={refresh} disabled={busy} aria-label="Refresh match so far"><RefreshCw size={12} aria-hidden />{busy ? "…" : "Update"}</button>}
        {onDismiss && <button className="btn btn-sm btn-ghost max-sm:h-10 max-sm:w-10 max-sm:px-0" onClick={onDismiss} aria-label="Dismiss summary"><X size={14} /></button>}
      </div>
      {open && (
        <div className="space-y-2.5 p-3 pt-2">
          {error && <ErrorNote message={error} />}
          {f.result && <p className="text-sm font-semibold text-accent">{f.result}</p>}
          <ul className="space-y-2 text-xs">
            {f.score_changes.map((s) => (
              <li key={s.innings} className="space-y-1">
                <p><span className="font-semibold">{s.batting_team}</span>{s.closed ? <span className="text-muted"> · innings closed</span> : null}</p>
                {away ? (
                  <div className="grid grid-cols-[1fr_auto_1fr] items-end gap-2">
                    <p><span className="block text-[10px] uppercase tracking-wide text-muted">Before</span><span className="text-[15px] font-bold leading-tight">{s.from ?? "Not started"}</span></p>
                    <span className="pb-0.5 text-muted" aria-hidden>→</span>
                    <p><span className="block text-[10px] uppercase tracking-wide text-muted">Now</span><span className="text-[15px] font-bold leading-tight">{s.to}</span></p>
                  </div>
                ) : <p className="text-[15px] font-bold leading-snug">{s.to}</p>}
                {away && s.interval_legal_balls > 0 && (
                  <p className="font-medium">{s.interval_runs} {s.interval_runs === 1 ? "run" : "runs"} scored · {s.interval_wickets} {s.interval_wickets === 1 ? "wicket" : "wickets"} lost</p>
                )}
              </li>
            ))}
          </ul>
          {moment && away && (
            <p className="rounded-lg border-l-[3px] border-accent bg-accent/5 px-2.5 py-1.5 text-xs"><span className="block text-[10px] font-semibold text-accent">You missed</span>{moment.title ?? moment.text}{moment.score && !(moment.title ?? moment.text).includes(moment.score.split(" ")[0]) ? <span className="text-muted"> ({moment.score})</span> : null}</p>
          )}
          {f.required_now !== null && (away && f.required_then !== null
            ? <ChaseChange f={f} ballsLeft={ballsLeft} />
            : <p className="text-xs">Needs {f.required_now} more runs{f.required_rate_now !== null ? `, ${fixed(f.required_rate_now)} an over` : ""}</p>)}
          {mine.length > 0 && (
            <p className="text-xs"><span className="text-muted">Your players while away: </span>{mine.map((p) => `${p.name} ${interval(p.kind, p.interval)}`).join(" · ")}</p>
          )}
          {narrate
            ? <Narration matchId={matchId} prefs={prefs} kind={f.kind} position={f.to_position} lastSeen={f.kind === "catch_up" ? f.from_position : null} full={full}
                shown={away && f.required_then !== null && f.required_now !== null && ballsLeft !== null ? [f.required_now, ballsLeft] : null} />
            : <button className="btn btn-sm" onClick={() => setNarrate(true)}><Sparkles size={12} aria-hidden />Summarise with AI</button>}
          <div className="flex items-center gap-2 border-t border-line pt-2">
            <button className="flex flex-1 items-center gap-1 text-left text-xs font-semibold text-muted hover:text-fg" aria-expanded={full} onClick={() => setFull(!full)}>
              {away ? "Full catch-up" : "Full summary: players and every moment"}<ChevronDown size={14} className={full ? "rotate-180" : ""} aria-hidden />
            </button>
            {away && onDismiss && <button className="btn btn-sm btn-primary" onClick={onDismiss}>Back to the match</button>}
          </div>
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
