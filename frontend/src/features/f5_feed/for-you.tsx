"use client";

// F5 For You (M5 feed, M6 AI, M7–M8 product view). Entry points:
//   useFeed(personaId)  POST /api/replay/{id}/feed for one persona at the shared cursor, with that persona's own history
//                       (personas.ts). Mounted by the companion shell so notifications keep arriving on every tab.
//   ForYou              the ranked feed: match overview, catch-up / match so far, one prominent primary insight, up to
//                       three supporting insights, background context, recent events and the post-match report.
// AI: only the primary card is enriched automatically; a supporting card is explained on demand. Requests are keyed by
// card revision, depth and preferences (not by position), so routine replay updates reuse the same explanation and the
// deterministic card renders at once. Fact tiles always come from the analytical output, never from AI text. An
// explanation anchored to an earlier situation says so ("explains the situation at …").

import { useState } from "react";
import { ChevronDown, CircleHelp, Database, Sparkles } from "lucide-react";
import { apiPost, type Explanation, type ExplanationsResponse, type FeedCard, type FeedResponse, type Preferences } from "@/lib/api";
import { useLatest } from "@/shared/use-latest";
import { EvidenceDetail, TierBadge } from "@/shared/evidence-explorer";
import { SourceBadge } from "@/shared/source-badge";
import { human } from "@/shared/cricket";
import { Empty, ErrorNote, Kind, Skeleton } from "@/shared/ui";
import { historyKey, requestBody, usePersonas } from "@/features/f1_tracking/personas";
import { PostMatchReport, SummaryCard } from "@/features/f6_summaries/summaries";
import { MatchOverview } from "@/features/f3_match/match-overview";
import { useWorkspace } from "@/showcase/store";

export function useFeed(personaId: string, matchId: string, position: number) {
  const prefs = usePersonas((s) => s.personas[personaId]);
  const returning = usePersonas((s) => s.history[historyKey(personaId, matchId)]?.returning ?? false);
  // "returning" is part of the key so coming back requests the catch-up at the current position.
  const key = prefs ? `${personaId}|${matchId}|${position}|${returning}|${JSON.stringify(prefs)}` : null;
  const r = useLatest<FeedResponse>(key, async () => {
    const s = usePersonas.getState();
    const body = requestBody(s.history[historyKey(personaId, matchId)], s.personas[personaId], position);
    const f = await apiPost<FeedResponse>(`/api/replay/${encodeURIComponent(matchId)}/feed`, body);
    s.applyFeed(personaId, f);
    useWorkspace.getState().setFeed(personaId, f);
    return f;
  });
  const feed = r.data?.match_id === matchId && r.data.persona_id === personaId ? r.data : null;
  return { feed, busy: r.busy, error: r.error, stale: feed !== null && feed.position !== position };
}

const group = (c: FeedCard) => c.dedupe_key.split("#")[0];

function asAt(x: Explanation, feedPosition: number): string | null {
  const a = x.as_of;
  if (!a?.score || !a.overs || a.position === feedPosition) return null;
  return `explains the situation at ${String(a.score)} (${String(a.overs)} ov)`;
}

function AiBlock({ x, busy, error, onExplain, position }: {
  x?: Explanation; busy: boolean; error: string | null; onExplain?: () => void; position: number;
}) {
  if (!x) {
    if (onExplain) return <button className="btn btn-sm" onClick={onExplain}><Sparkles size={13} aria-hidden />Explain with AI</button>;
    if (error) return <SourceBadge source="fallback" reason="AI unavailable right now; the verified facts above stand" />;
    return busy ? <div className="rounded-lg border border-accent/15 p-2.5" aria-busy><p className="mb-1.5 flex items-center gap-1 text-[10px] text-accent"><Sparkles size={11} aria-hidden />Writing a personal explanation…</p><Skeleton lines={2} /></div> : null;
  }
  if (x.source === "fallback" || x.source === "none") return <SourceBadge source={x.source} reason={x.reason} />;
  return (
    <div className="arrive space-y-1.5 rounded-lg border border-accent/20 bg-accent/[0.04] p-2.5">
      <SourceBadge source={x.source} reason={asAt(x, position)} />
      <p className="text-sm leading-relaxed">{x.explanation}</p>
      {x.observations.length > 0 && <ul className="list-disc space-y-0.5 pl-4 text-xs text-fg/90">{x.observations.map((o) => <li key={o.text}>{o.text}</li>)}</ul>}
      {x.focus && <p className="text-xs text-accent">For you: {x.focus}</p>}
    </div>
  );
}

function FactTiles({ c }: { c: FeedCard }) {
  if (!c.facts.length) return null;
  return (
    <dl className="grid grid-cols-2 gap-1.5 sm:grid-cols-3">
      {c.facts.map((f) => (
        <div key={f.label} className="rounded-lg bg-white/[0.03] px-2 py-1.5">
          <dt className="flex items-center justify-between gap-1 text-[10px] text-muted"><span className="truncate">{f.label}</span><Kind kind={f.kind} /></dt>
          <dd className="text-sm font-medium">{f.value ?? "—"}</dd>
        </div>
      ))}
    </dl>
  );
}

/** Why this card (personal relevance) and what supports it (historical evidence): two different explanations. */
function Behind({ c }: { c: FeedCard }) {
  const [open, setOpen] = useState<"why" | "evidence" | null>(null);
  const [ev, setEv] = useState<string | null>(null);
  const usable = c.evidence.filter((e) => e.observations > 0);
  return (
    <div className="space-y-2 text-xs">
      <div className="flex flex-wrap gap-1.5">
        <button className={`btn btn-sm ${open === "why" ? "btn-on" : ""}`} aria-expanded={open === "why"} onClick={() => setOpen(open === "why" ? null : "why")}><CircleHelp size={13} aria-hidden />Why am I seeing this?</button>
        {c.evidence.length > 0 && <button className={`btn btn-sm ${open === "evidence" ? "btn-on" : ""}`} aria-expanded={open === "evidence"} onClick={() => setOpen(open === "evidence" ? null : "evidence")}><Database size={13} aria-hidden />Evidence</button>}
      </div>
      {open === "why" && (
        <div className="arrive space-y-1 rounded-lg bg-white/[0.03] p-2.5">
          <ul className="list-disc space-y-0.5 pl-4">{c.reasons.map((r) => <li key={r}>{r}</li>)}</ul>
          <p className="text-muted">Ranked for you from relevance {c.score.U.toFixed(2)}, match significance {c.score.M.toFixed(2)}, context {c.score.C.toFixed(2)}, evidence quality {c.score.E.toFixed(2)} and novelty {c.score.N.toFixed(2)} (score {c.score.S.toFixed(2)}).</p>
          {c.related.length > 0 && <p className="text-muted">Grouped with: {c.related.map((r) => r.headline).join(" · ")}</p>}
        </div>
      )}
      {open === "evidence" && (
        <div className="arrive space-y-2 rounded-lg bg-white/[0.03] p-2.5">
          {c.evidence.map((e) => (
            <div key={e.evidence_id} className="space-y-1">
              <p className="flex flex-wrap items-center gap-1.5"><TierBadge tier={e.tier} /><span>{e.selected_label ?? e.analysis}</span>
                <span className="text-muted">{e.observations > 0 ? `${e.observations} ${e.observation_unit ?? ""} · ${e.distinct_matches} matches` : "values withheld"}</span></p>
              <p className="text-muted">{e.scope}</p>
              {e.values && <p>{Object.entries(e.values).map(([k, v]) => `${human(k)} ${v ?? "—"}`).join(" · ")}</p>}
              {e.observations > 0 && (ev === e.evidence_id
                ? <EvidenceDetail id={e.evidence_id} recovery={e.recovery} />
                : <button className="text-accent" onClick={() => setEv(e.evidence_id)}>Full record and source matches</button>)}
            </div>
          ))}
          {!usable.length && <p className="text-muted">No comparison reached the reliability minimum, so no historical values are shown.</p>}
        </div>
      )}
    </div>
  );
}

function InsightCard({ c, primary, ai, aiBusy, aiError, onExplain, position }: {
  c: FeedCard; primary?: boolean; ai?: Explanation; aiBusy: boolean; aiError: string | null; onExplain?: () => void; position: number;
}) {
  const critical = c.level === "critical";
  return (
    <article className={`space-y-2.5 rounded-xl border p-3 ${primary ? `bg-raised ${critical ? "border-danger/40" : "border-accent/30"}` : "border-line bg-panel"}`}
      aria-label={primary ? "Top insight for you" : "Supporting insight"}>
      <div className="flex flex-wrap items-center gap-1.5 text-[10px] text-muted">
        {primary && <span className="rounded bg-accent/15 px-1.5 py-0.5 font-semibold uppercase tracking-wider text-accent">Top for you</span>}
        {critical && <span className="rounded bg-danger/15 px-1.5 py-0.5 font-medium text-danger">Key moment</span>}
        <span>{human(c.category.replace(/^(match|player)\./, ""))}</span>
        <span>· {c.subject}</span>
        {c.quality !== "factual" && <TierBadge tier={c.quality} />}
      </div>
      <h3 className={primary ? "text-base font-semibold leading-snug" : "text-sm font-medium leading-snug"}>{c.headline}</h3>
      {primary && <FactTiles c={c} />}
      {!primary && c.facts.length > 0 && <p className="text-xs text-muted">{c.facts.map((f) => `${f.label}: ${f.value ?? "—"}`).join(" · ")}</p>}
      <AiBlock x={ai} busy={aiBusy} error={aiError} onExplain={onExplain} position={position} />
      {(!ai || ai.source === "fallback") && c.takeaway && <p className="text-xs text-muted">{c.takeaway}</p>}
      {c.limitations.length > 0 && <p className="text-xs text-warn">{c.limitations.join(" ")}</p>}
      <Behind c={c} />
    </article>
  );
}

function useExplanations(personaId: string, matchId: string, position: number, cards: FeedCard[], prefs: Preferences | undefined, enabled: boolean) {
  const key = enabled && prefs && cards.length ? `${matchId}|${cards.map((c) => `${c.id}:${c.dedupe_key}`).join(",")}|${JSON.stringify(prefs)}` : null;
  const r = useLatest<ExplanationsResponse>(key, async () => {
    const x = await apiPost<ExplanationsResponse>(`/api/replay/${encodeURIComponent(matchId)}/explanations`,
      { preferences: usePersonas.getState().personas[personaId], position, card_ids: cards.map((c) => c.id) });
    useWorkspace.getState().setExplanations(personaId, x);
    return x;
  });
  const byId: Record<string, Explanation> = r.data?.match_id === matchId ? Object.fromEntries(r.data.items.map((x) => [x.id, x])) : {};
  return { byId, busy: r.busy, error: r.error };
}

export function ForYou({ personaId, matchId, position, feed, compact = false }: {
  personaId: string; matchId: string; position: number; feed: FeedResponse | null; compact?: boolean;
}) {
  const prefs = usePersonas((s) => s.personas[personaId]);
  const hist = usePersonas((s) => s.history[historyKey(personaId, matchId)]);
  const [asked, setAsked] = useState<string[]>([]);
  const [more, setMore] = useState(false);
  const away = hist?.awayFrom !== null && hist?.awayFrom !== undefined && !hist.returning;
  const f = feed;
  const cards = f ? [f.primary, ...f.supporting.filter((c) => asked.includes(group(c)))].filter((c): c is FeedCard => c !== null).slice(0, 4) : [];
  const ai = useExplanations(personaId, matchId, position, cards, prefs, !away);
  if (!prefs) return null;
  if (!f) return <div className="space-y-3 p-1"><Skeleton lines={3} /><Skeleton lines={4} /></div>;
  return (
    <div className="@container">
    <div className="space-y-3 @3xl:grid @3xl:grid-cols-[minmax(0,1fr)_minmax(0,1.25fr)] @3xl:items-start @3xl:gap-4 @3xl:space-y-0">
      <div className="space-y-3 @3xl:col-start-1 @3xl:row-start-1">
      <MatchOverview feed={f} compact={compact} />
      {hist?.catchUp && !(hist.catchUp.kind === "match_so_far" && hist.catchUp.legal_balls === 0) && <SummaryCard key={`${hist.catchUp.kind}:${hist.catchUp.from_position}:${hist.catchUp.to_position}`} f={hist.catchUp} matchId={matchId} prefs={prefs} position={position}
        onDismiss={() => usePersonas.getState().dismissCatchUp(personaId, matchId)}
        onRefresh={(c) => usePersonas.getState().setCatchUp(personaId, matchId, c)} />}
      {f.overview.status === "complete" && <PostMatchReport matchId={matchId} prefs={prefs} position={position} />}
      </div>
      <div className="space-y-3 @3xl:col-start-2 @3xl:row-span-2 @3xl:row-start-1">
      {f.primary
        ? <InsightCard c={f.primary} primary ai={ai.byId[f.primary.id]} aiBusy={ai.busy} aiError={ai.error} position={f.position} />
        : <Empty>Nothing stands out for you yet. Insights appear as the replay reaches relevant moments.</Empty>}
      {f.supporting.length > 0 && (
        <section className="space-y-2" aria-label="More for you">
          <p className="label">Also relevant</p>
          {f.supporting.map((c) => <InsightCard key={c.id} c={c} ai={ai.byId[c.id]} aiBusy={ai.busy} aiError={ai.error} position={f.position}
            onExplain={asked.includes(group(c)) ? undefined : () => setAsked([...asked, group(c)])} />)}
        </section>
      )}
      {f.background.length > 0 && (
        <section>
          <button className="flex w-full items-center justify-between py-1 text-left" aria-expanded={more} onClick={() => setMore(!more)}>
            <span className="label">Background context ({f.background.length})</span><ChevronDown size={14} className={more ? "rotate-180" : ""} aria-hidden />
          </button>
          {more && <ul className="space-y-1 text-xs">{f.background.map((b) => <li key={b.id} className="rounded-lg bg-white/[0.03] px-2 py-1.5">{b.headline}</li>)}</ul>}
        </section>
      )}
      </div>
      {f.events.length > 0 && !compact && (
        <section aria-label="Recent events" className="@3xl:col-start-1 @3xl:row-start-2">
          <p className="label mb-1">Recent</p>
          <ol className="space-y-1 text-xs">
            {f.events.slice(0, 8).map((e) => (
              <li key={e.id} className={`flex gap-2 ${e.significance === "critical" || e.significance === "important" ? "" : "text-muted"}`}>
                {e.score && <span className="w-16 shrink-0 text-muted">{e.score}</span>}<span>{e.title ?? e.text}{e.relevance === "direct" ? " · yours" : ""}</span>
              </li>
            ))}
          </ol>
        </section>
      )}
      {ai.error && !Object.keys(ai.byId).length && <ErrorNote message="AI explanations are unavailable right now; every insight above uses verified facts." />}
    </div>
    </div>
  );
}
