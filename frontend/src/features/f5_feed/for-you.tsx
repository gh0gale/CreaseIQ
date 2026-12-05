"use client";

// F5 For You (M5 feed, M6 AI, M7–M8 product view, attention-aware M7–M8-R). Entry points:
//   useFeed(personaId)  POST /api/replay/{id}/feed for one persona at the shared cursor, with that persona's own history
//                       (personas.ts). Mounted by the app shell so notifications keep arriving on every tab. Each
//                       response also feeds the notification banner (F2) and the insight memory below.
//   ForYou              the fan's home screen, in three layers:
//                         1. live score, catch-up when returning, ONE top insight with a short takeaway
//                         2. a few key figures and the essential qualification on that card; "More for you" as a list
//                         3. a detail screen per insight: every figure, the full AI explanation, why it was chosen,
//                            evidence and source matches, all limitations
// Attention rules (insight memory, not persisted, bounded):
//   - The score updates on every ball; the top insight does not. A pinned insight stays while its group is still
//     active in the feed (a newer revision of the same insight replaces it in place, same subject and context).
//   - A materially different top insight is offered with a "New insight" control instead of replacing the one shown.
//   - When the pinned insight's context ends, the current top insight takes its place and the old one moves to
//     "Earlier insights" (at most five), labelled with the moment it was last current.
//   - A detail screen is a snapshot: it never changes while open, states the moment it describes and offers a way
//     back to the latest. Rewind or restart drops memory from later positions.
// AI: only the pinned card is explained automatically; others on demand. Requests are keyed by card revision, depth and
// preferences (not by position), so routine replay updates reuse the same explanation. Fact tiles always come from the
// analytical output, never from AI text.

import { useState } from "react";
import { ChevronDown, ChevronRight, CircleHelp, Database, History, Sparkles } from "lucide-react";
import { create } from "zustand";
import { apiPost, type Explanation, type ExplanationsResponse, type FeedCard, type FeedResponse, type Preferences } from "@/lib/api";
import { teamStyle } from "@/shared/brand";
import { useLatest } from "@/shared/use-latest";
import { EvidenceDetail, TierBadge } from "@/shared/evidence-explorer";
import { SourceBadge } from "@/shared/source-badge";
import { human } from "@/shared/cricket";
import { Empty, ErrorNote, Kind, Sheet, Skeleton } from "@/shared/ui";
import { historyKey, requestBody, usePersonas } from "@/features/f1_tracking/personas";
import { clearBanner, pushBanner } from "@/features/f2_events/notifications";
import { PostMatchReport, SummaryCard } from "@/features/f6_summaries/summaries";
import { MatchOverview } from "@/features/f3_match/match-overview";
import { useWorkspace } from "@/showcase/store";

const MAX_EARLIER = 5;
const group = (c: FeedCard) => c.dedupe_key.split("#")[0];

// ---- insight memory --------------------------------------------------------------------------------------------
type Seen = { card: FeedCard; position: number; score: string | null };
type Memory = { position: number; pinned: Seen | null; earlier: Seen[] };
const useInsights = create<{ m: Record<string, Memory> }>()(() => ({ m: {} }));

function scoreAt(f: FeedResponse): string | null {
  const i = f.overview.innings.at(-1);
  return i ? `${teamStyle(i.batting_team).abbr} ${i.runs}/${i.wickets} (${i.overs} ov)` : null;
}

function remember(personaId: string, f: FeedResponse) {
  const k = historyKey(personaId, f.match_id);
  useInsights.setState((s) => {
    const prev = s.m[k] ?? { position: -1, pinned: null, earlier: [] };
    const back = f.position < prev.position;
    let earlier = back ? prev.earlier.filter((e) => e.position <= f.position) : prev.earlier;
    const cards = [f.primary, ...f.supporting].filter((c): c is FeedCard => c !== null);
    const score = scoreAt(f);
    const same = prev.pinned ? cards.find((c) => group(c) === group(prev.pinned!.card)) : undefined;
    let pinned: Seen | null;
    if (same) pinned = { card: same, position: f.position, score };
    else {
      if (prev.pinned && !back) earlier = [prev.pinned, ...earlier.filter((e) => group(e.card) !== group(prev.pinned!.card))].slice(0, MAX_EARLIER);
      pinned = f.primary ? { card: f.primary, position: f.position, score } : null;
    }
    if (pinned) earlier = earlier.filter((e) => group(e.card) !== group(pinned!.card));
    return { m: { ...s.m, [k]: { position: f.position, pinned, earlier } } };
  });
}

/** The fan chose the newer top insight: the pinned one moves to Earlier insights. */
function promote(personaId: string, f: FeedResponse) {
  const k = historyKey(personaId, f.match_id);
  useInsights.setState((s) => {
    const prev = s.m[k];
    if (!prev || !f.primary) return {};
    const earlier = prev.pinned ? [prev.pinned, ...prev.earlier.filter((e) => group(e.card) !== group(prev.pinned!.card))] : prev.earlier;
    return { m: { ...s.m, [k]: { ...prev, pinned: { card: f.primary, position: f.position, score: scoreAt(f) },
      earlier: earlier.filter((e) => group(e.card) !== group(f.primary!)).slice(0, MAX_EARLIER) } } };
  });
}

/** The fan's "New insight · Show" control, for callers outside the phone (the walkthrough): promotes the newer top
 * insight of the latest feed, exactly as the button does. Returns false when no newer insight is on offer. */
export function showNewInsight(personaId: string, matchId: string): boolean {
  const f = useWorkspace.getState().feeds[personaId];
  const pinned = useInsights.getState().m[historyKey(personaId, matchId)]?.pinned;
  if (!f || f.match_id !== matchId || !f.primary || !pinned || group(f.primary) === group(pinned.card)) return false;
  promote(personaId, f);
  return true;
}

// ---- feed --------------------------------------------------------------------------------------------------------
export function useFeed(personaId: string, matchId: string, position: number) {
  const prefs = usePersonas((s) => s.personas[personaId]);
  const returning = usePersonas((s) => s.history[historyKey(personaId, matchId)]?.returning ?? false);
  // "returning" is part of the key so coming back requests the catch-up at the current position.
  const key = prefs ? `${personaId}|${matchId}|${position}|${returning}|${JSON.stringify(prefs)}` : null;
  const r = useLatest<FeedResponse>(key, async () => {
    const s = usePersonas.getState();
    const hk = historyKey(personaId, matchId);
    const asked = s.history[hk]?.returning ?? false;
    const body = requestBody(s.history[hk], s.personas[personaId], position);
    const f = await apiPost<FeedResponse>(`/api/replay/${encodeURIComponent(matchId)}/feed`, body);
    const before = new Set((usePersonas.getState().history[hk]?.tray ?? []).map((n) => n.id));
    usePersonas.getState().applyFeed(personaId, f, asked);
    const tray = usePersonas.getState().history[hk]?.tray ?? [];
    clearBanner(personaId, matchId, f.position);
    pushBanner(personaId, matchId, tray.filter((n) => !before.has(n.id) && n.position <= f.position));
    remember(personaId, f);
    useWorkspace.getState().setFeed(personaId, f);
    return f;
  });
  const feed = r.data?.match_id === matchId && r.data.persona_id === personaId ? r.data : null;
  return { feed, busy: r.busy, error: r.error, retry: r.retry, stale: feed !== null && feed.position !== position };
}

function useExplanations(personaId: string, matchId: string, position: number, cards: FeedCard[], prefs: Preferences | undefined,
  enabled: boolean, publish = true) {
  const key = enabled && prefs && cards.length ? `${matchId}|${cards.map((c) => `${c.id}:${c.dedupe_key}`).join(",")}|${JSON.stringify(prefs)}` : null;
  const r = useLatest<ExplanationsResponse>(key, async () => {
    const x = await apiPost<ExplanationsResponse>(`/api/replay/${encodeURIComponent(matchId)}/explanations`,
      { preferences: usePersonas.getState().personas[personaId], position, card_ids: cards.map((c) => c.id) });
    if (publish) useWorkspace.getState().setExplanations(personaId, x);
    return x;
  });
  const byId: Record<string, Explanation> = r.data?.match_id === matchId ? Object.fromEntries(r.data.items.map((x) => [x.id, x])) : {};
  return { byId, busy: r.busy, error: r.error };
}

// ---- presentation -----------------------------------------------------------------------------------------------
function asAt(x: Explanation, position: number): string | null {
  const a = x.as_of;
  if (!a?.score || !a.overs || a.position === position) return null;
  return `explains the situation at ${String(a.score)} (${String(a.overs)} ov)`;
}

const topic = (c: FeedCard) => {
  const t = human(c.category.replace(/^(match|player)\./, ""));
  return t.charAt(0).toUpperCase() + t.slice(1);
};

const sentences = (t: string) => t.split(/(?<=[.!?])\s+(?=[A-Z])/).filter(Boolean);
const escape = (t: string) => t.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");

/** The default (glanceable) form of one card, built only from its own deterministic output; the text is never
 * reworded. now: the first headline sentence. history: the historical comparison (rest of the headline). stats: up to
 * three figures whose values are not already written in now or history, so no number is shown twice. scope: sample
 * size of the primary evidence and its competition, period and venue scope. Everything else (all figures, the full AI explanation, every limitation and the
 * evidence) stays in Details. */
export function cardSummary(c: FeedCard, maxStats = 3) {
  const [now = c.headline, ...rest] = sentences(c.headline);
  const history = rest.length ? rest.join(" ") : null;
  const text = `${now} ${history ?? ""}`;
  const stats = c.facts.filter((f) => f.value !== null && f.value !== ""
    && !new RegExp(`(^|[^\\d.])${escape(String(f.value))}($|[^\\d])`).test(text)).slice(0, maxStats);
  // The sample and its scope (competition, period, venue) stay on the card: a combined IPL + T20I scope must be visible.
  const ev = c.evidence.find((e) => e.role === "primary" && e.observations > 0) ?? c.evidence.find((e) => e.observations > 0);
  const where = c.scope ?? ev?.scope ?? null;
  const scope = ev ? `Based on ${ev.observations} ${ev.observation_unit ?? "observations"} in ${ev.distinct_matches} matches${where ? ` (${where})` : ""}` : null;
  return { now, history, stats, scope };
}

/** One plain-language line for the card: the first sentence that adds meaning without restating figures (no digits),
 * from the AI focus line, then the AI explanation, then the deterministic takeaway. */
function plainLine(x: Explanation | undefined, c: FeedCard): string | null {
  const pool = [x?.focus ?? "", ...(x ? sentences(x.explanation ?? "") : []), ...sentences(c.takeaway ?? "")];
  return pool.find((t) => t && !/\d/.test(t)) ?? null;
}

function Part({ label, children }: { label: string; children: React.ReactNode }) {
  return <div className="space-y-0.5"><p className="text-[10px] font-semibold uppercase tracking-wide text-muted">{label}</p>{children}</div>;
}

function Takeaway({ x, busy, error, c, position, full = false }: { x?: Explanation; busy: boolean; error: string | null; c: FeedCard; position: number; full?: boolean }) {
  if (!x || x.source === "fallback" || x.source === "none") {
    return (
      <div className="space-y-1">
        {busy && !x && <p className="flex items-center gap-1 text-[10px] font-medium text-accent" aria-busy><Sparkles size={11} aria-hidden />Writing your takeaway…</p>}
        {(full ? c.takeaway : plainLine(undefined, c)) && <p className="text-[12.5px] leading-snug text-fg/90">{full ? c.takeaway : plainLine(undefined, c)}</p>}
        {x && <SourceBadge source={x.source} reason={x.reason} />}
        {!x && error && <SourceBadge source="fallback" reason="AI unavailable right now; the verified facts stand" />}
      </div>
    );
  }
  return (
    <div className="arrive space-y-1.5">
      <p className="text-[12.5px] leading-snug text-fg/90">{full ? x.explanation : plainLine(x, c)}</p>
      {full && x.observations.length > 0 && <ul className="list-disc space-y-0.5 pl-4 text-xs">{x.observations.map((o) => <li key={o.text}>{o.text}</li>)}</ul>}
      {full && x.focus && <p className="text-xs font-medium text-accent">For you: {x.focus}</p>}
      <SourceBadge source={x.source} reason={asAt(x, position)} />
    </div>
  );
}

function FactTiles({ c, facts = c.facts }: { c: FeedCard; facts?: FeedCard["facts"] }) {
  if (!facts.length) return null;
  return (
    <dl className="grid grid-cols-[repeat(auto-fit,minmax(5.5rem,1fr))] gap-1.5">
      {facts.map((f) => (
        <div key={f.label} className="min-w-0 rounded-lg bg-sunk px-2 py-1">
          <dt className="flex items-start justify-between gap-1 text-[10px] leading-tight text-muted"><span>{f.label}</span><Kind kind={f.kind} /></dt>
          <dd className="break-words text-[13px] font-bold leading-tight">{f.value ?? "—"}</dd>
        </div>
      ))}
    </dl>
  );
}

function CardTag({ c, label }: { c: FeedCard; label?: string }) {
  return (
    <p className="flex flex-wrap items-center gap-1.5 text-[10px] text-muted">
      {label && <span className={`rounded px-1.5 py-0.5 font-semibold ${c.level === "critical" ? "bg-danger/10 text-danger" : "bg-accent/10 text-accent"}`}>{c.level === "critical" ? "Key moment" : label}</span>}
      <span className="font-medium capitalize">{topic(c)}</span><span>· {c.subject}</span>
      {c.quality !== "factual" && <TierBadge tier={c.quality} />}
    </p>
  );
}

type Snapshot = { card: FeedCard; position: number; score: string | null; ai?: Explanation; earlier?: boolean };

/** Layer 3: everything about one insight, frozen at the moment it was opened. */
function InsightDetail({ snap, personaId, matchId, onClose }: { snap: Snapshot; personaId: string; matchId: string; onClose: () => void }) {
  const position = useWorkspace((s) => s.position);
  const prefs = usePersonas((s) => s.personas[personaId]);
  const [ask, setAsk] = useState(false);
  const [open, setOpen] = useState<"why" | "evidence" | null>(null);
  const [ev, setEv] = useState<string | null>(null);
  const ai = useExplanations(personaId, matchId, snap.position, [snap.card], prefs, ask && !snap.ai, false);
  const c = snap.card;
  const x = snap.ai ?? ai.byId[c.id];
  const usable = c.evidence.filter((e) => e.observations > 0);
  return (
    <div className="space-y-3">
      <p className={`rounded-lg px-2.5 py-1.5 text-[11px] ${snap.earlier || position !== snap.position ? "bg-warn/10 text-warn" : "bg-sunk text-muted"}`}>
        {snap.earlier ? `Earlier insight, last current at ${snap.score ?? "an earlier moment"}. It no longer describes the latest situation.`
          : position !== snap.position ? `Opened at ${snap.score ?? "an earlier moment"}. The match has moved on; this view stays as you opened it.`
            : `As at ${snap.score ?? "this moment"}.`}
        {(snap.earlier || position !== snap.position) && <button className="ml-1 font-semibold underline" onClick={onClose}>Back to latest</button>}
      </p>
      <CardTag c={c} />
      <h3 className="text-base font-bold leading-snug">{c.headline}</h3>
      <FactTiles c={c} />
      {x || ai.busy ? <Takeaway x={x} busy={ai.busy} error={ai.error} c={c} position={snap.position} full />
        : <><p className="text-[13px] leading-relaxed">{c.takeaway ?? c.explanation}</p>
          <button className="btn btn-sm" onClick={() => setAsk(true)}><Sparkles size={13} aria-hidden />Explain with AI</button></>}
      {c.limitations.length > 0 && <ul className="space-y-0.5 text-xs text-warn">{c.limitations.map((l) => <li key={l}>{l}</li>)}</ul>}
      <div className="flex flex-wrap gap-1.5">
        <button className={`btn btn-sm ${open === "why" ? "btn-on" : ""}`} aria-expanded={open === "why"} onClick={() => setOpen(open === "why" ? null : "why")}><CircleHelp size={13} aria-hidden />Why am I seeing this?</button>
        {c.evidence.length > 0 && <button className={`btn btn-sm ${open === "evidence" ? "btn-on" : ""}`} aria-expanded={open === "evidence"} onClick={() => setOpen(open === "evidence" ? null : "evidence")}><Database size={13} aria-hidden />Evidence</button>}
      </div>
      {open === "why" && (
        <div className="arrive space-y-1 rounded-lg bg-sunk p-2.5 text-xs">
          <ul className="list-disc space-y-0.5 pl-4">{c.reasons.map((r) => <li key={r}>{r}</li>)}</ul>
          <p className="text-muted">Ranked for you from relevance {c.score.U.toFixed(2)}, match significance {c.score.M.toFixed(2)}, context {c.score.C.toFixed(2)}, evidence quality {c.score.E.toFixed(2)} and novelty {c.score.N.toFixed(2)} (score {c.score.S.toFixed(2)}).</p>
          {c.related.length > 0 && <p className="text-muted">Grouped with: {c.related.map((r) => r.headline).join(" · ")}</p>}
        </div>
      )}
      {open === "evidence" && (
        <div className="arrive space-y-2 rounded-lg bg-sunk p-2.5 text-xs">
          {c.evidence.map((e) => (
            <div key={e.evidence_id} className="space-y-1">
              <p className="flex flex-wrap items-center gap-1.5"><TierBadge tier={e.tier} /><span className="font-medium">{e.selected_label ?? e.analysis}</span>
                <span className="text-muted">{e.observations > 0 ? `${e.observations} ${e.observation_unit ?? ""} · ${e.distinct_matches} matches` : "values withheld"}</span></p>
              <p className="text-muted">{e.scope}</p>
              {e.values && <p>{Object.entries(e.values).map(([k, v]) => `${human(k)} ${v ?? "—"}`).join(" · ")}</p>}
              {e.observations > 0 && (ev === e.evidence_id
                ? <EvidenceDetail id={e.evidence_id} recovery={e.recovery} />
                : <button className="link" onClick={() => setEv(e.evidence_id)}>Full record and source matches</button>)}
            </div>
          ))}
          {!usable.length && <p className="text-muted">No comparison reached the reliability minimum, so no historical values are shown.</p>}
        </div>
      )}
    </div>
  );
}

function Row({ c, note, onOpen }: { c: FeedCard; note?: string; onOpen: () => void }) {
  return (
    <li>
      <button data-tour={`row-${c.category.split(".").pop()}`} data-ref={`${c.id} ${c.dedupe_key}`} className="flex w-full items-center gap-2 rounded-xl bg-panel px-3 py-2 text-left hover:bg-raised" onClick={onOpen}>
        <span className="min-w-0 flex-1">
          <span className="block text-[10px] font-medium capitalize text-muted">{topic(c)}{note ? ` · ${note}` : ""}</span>
          <span className="block text-[12.5px] font-medium leading-snug">{cardSummary(c).now}</span>
        </span>
        <ChevronRight size={16} className="shrink-0 text-muted" aria-hidden />
      </button>
    </li>
  );
}

export function ForYou({ personaId, matchId, position, feed }: { personaId: string; matchId: string; position: number; feed: FeedResponse | null }) {
  const prefs = usePersonas((s) => s.personas[personaId]);
  const hist = usePersonas((s) => s.history[historyKey(personaId, matchId)]);
  const mem = useInsights((s) => s.m[historyKey(personaId, matchId)]);
  const [detail, setDetail] = useState<Snapshot | null>(null);
  const [moments, setMoments] = useState(false);
  const [bg, setBg] = useState(false);
  const away = hist?.awayFrom !== null && hist?.awayFrom !== undefined && !hist.returning;
  const f = feed;
  const pinned = mem?.pinned ?? null;
  const ai = useExplanations(personaId, matchId, position, pinned ? [pinned.card] : [], prefs, !away);
  if (!prefs) return null;
  if (!f) return <div className="space-y-3 p-1"><Skeleton lines={3} /><Skeleton lines={4} /></div>;
  const pc = pinned?.card ?? null;
  const top = pc ? cardSummary(pc) : { now: "", history: null, stats: [], scope: null };
  const newer = f.primary && pc && group(f.primary) !== group(pc) ? f.primary : null;
  const more = [f.primary, ...f.supporting].filter((c): c is FeedCard => c !== null && (!pc || group(c) !== group(pc)) && c !== newer);
  const open = (c: FeedCard, extra: Partial<Snapshot> = {}) => setDetail({ card: c, position: f.position, score: scoreAt(f), ai: ai.byId[c.id], ...extra });
  const summary = hist?.catchUp && !(hist.catchUp.kind === "match_so_far" && hist.catchUp.legal_balls === 0) ? hist.catchUp : null;
  return (
    <div className="space-y-2.5" data-feed-position={f.position}>
      <MatchOverview feed={f} />
      {summary && <SummaryCard key={`${summary.kind}:${summary.from_position}:${summary.to_position}`} f={summary} matchId={matchId} prefs={prefs} position={position} ballsLeft={f.overview.live?.balls_remaining ?? null}
        initiallyOpen={summary.kind !== "match_so_far"}
        onDismiss={() => usePersonas.getState().dismissCatchUp(personaId, matchId)}
        onRefresh={(c) => usePersonas.getState().setCatchUp(personaId, matchId, c)} />}
      {f.overview.status === "complete" && <PostMatchReport matchId={matchId} prefs={prefs} position={position} />}

      {newer && (
        <button data-tour="new-insight" className={`arrive flex w-full items-center gap-2 rounded-xl px-3 py-2 text-left text-xs ${newer.level === "critical" ? "bg-[#e11d48] text-white" : "bg-fg text-bg"}`}
          onClick={() => promote(personaId, f)}>
          <Sparkles size={14} className="shrink-0 text-accent-2" aria-hidden />
          <span className="min-w-0 flex-1"><span className="block font-semibold">{newer.level === "critical" ? "Key moment" : "New insight"}</span><span className="line-clamp-1 opacity-80">{newer.headline}</span></span>
          <span className="font-semibold">Show</span>
        </button>
      )}

      {pc ? (
        <article className={`space-y-2 rounded-2xl p-3 ${pc.level === "critical" ? "bg-danger/10" : "bg-panel"}`} aria-label="Top insight for you" data-tour="insight" data-ref={`${pc.id} ${pc.dedupe_key}`}>
          <CardTag c={pc} label={`For ${prefs.label}`} />
          <h3 className="text-[14px] font-bold leading-snug">{top.now}</h3>
          <FactTiles c={pc} facts={top.stats} />
          {top.history && <Part label="In history"><p className="text-[12.5px] leading-snug text-fg/90">{top.history}</p></Part>}
          {(ai.busy || plainLine(ai.byId[pc.id], pc)) && <Part label="For you"><Takeaway x={ai.byId[pc.id]} busy={ai.busy} error={ai.error} c={pc} position={f.position} /></Part>}
          {(top.scope || pc.limitations[0]) && (
            <p className="text-[11px] leading-snug text-muted">{top.scope}{top.scope && pc.limitations[0] ? " · " : ""}{pc.limitations[0] && <span className="text-warn">{pc.limitations[0]}</span>}</p>
          )}
          <button data-tour="details" className="flex w-full items-center justify-between pt-0.5 text-xs font-semibold text-accent" onClick={() => open(pc)}>
            Details, evidence and why<ChevronRight size={15} aria-hidden />
          </button>
        </article>
      ) : <Empty>Nothing stands out for you yet. Insights appear as the replay reaches relevant moments.</Empty>}

      {more.length > 0 && (
        <section className="space-y-1.5" aria-label="More for you" data-tour="more">
          <p className="label px-1">More for you</p>
          <ul className="space-y-1">{more.slice(0, 4).map((c) => <Row key={c.id} c={c} onOpen={() => open(c)} />)}</ul>
        </section>
      )}

      {f.events.length > 0 && (
        <section aria-label="Recent moments" data-tour="moments" className="rounded-2xl bg-panel p-3">
          <p className="label mb-1.5">Recent moments</p>
          <ol className="space-y-1 text-xs">
            {f.events.slice(0, moments ? 10 : 3).map((e) => (
              <li key={e.id} className={`flex gap-2 ${e.significance === "critical" || e.significance === "important" ? "font-medium" : "text-muted"}`}>
                <span className="w-[4.5rem] shrink-0 text-muted">{e.score ?? ""}</span><span>{e.title ?? e.text}{e.relevance === "direct" ? <span className="text-accent"> · yours</span> : ""}</span>
              </li>
            ))}
          </ol>
          {f.events.length > 3 && <button className="mt-1.5 text-[11px] font-semibold text-muted hover:text-fg" onClick={() => setMoments(!moments)}>{moments ? "Show fewer" : "Show more"}</button>}
        </section>
      )}

      {mem && mem.earlier.length > 0 && (
        <section className="space-y-1.5" aria-label="Earlier insights">
          <p className="label flex items-center gap-1 px-1"><History size={12} aria-hidden />Earlier insights</p>
          <ul className="space-y-1.5">{mem.earlier.map((e) => <Row key={e.card.id} c={e.card} note={`at ${e.score ?? "earlier"}`}
            onOpen={() => setDetail({ card: e.card, position: e.position, score: e.score, earlier: true })} />)}</ul>
        </section>
      )}

      {f.background.length > 0 && (
        <section>
          <button className="flex w-full items-center justify-between px-1 py-1 text-left" aria-expanded={bg} onClick={() => setBg(!bg)}>
            <span className="label">Background context ({f.background.length})</span><ChevronDown size={14} className={`text-muted ${bg ? "rotate-180" : ""}`} aria-hidden />
          </button>
          {bg && <ul className="space-y-1 text-xs">{f.background.map((b) => <li key={b.id} className="rounded-lg bg-panel px-2.5 py-1.5">{b.headline}</li>)}</ul>}
        </section>
      )}
      {ai.error && !Object.keys(ai.byId).length && <ErrorNote message="AI explanations are unavailable right now; every insight uses verified facts." />}

      <Sheet open={detail !== null} onClose={() => setDetail(null)} title={detail ? `${topic(detail.card)} · ${detail.card.subject}` : "Insight"}>
        {detail && <InsightDetail snap={detail} personaId={personaId} matchId={matchId} onClose={() => setDetail(null)} />}
      </Sheet>
    </div>
  );
}
