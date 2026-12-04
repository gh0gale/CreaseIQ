"use client";

// F5 personalised feed (M5). Each persona column requests POST /api/replay/{id}/feed with its own preferences and
// history (personas.ts); the backend ranks the shared intelligence candidates for that persona and returns overview,
// primary, supporting, background, events, notifications and catch-up. Two columns compare personas on the same
// facts. Requests use the non-starving latest-wins hook, so fast playback keeps updating.
// M6: AI explanations are requested separately (keyed by card revision, depth and preferences, not by position), so
// the deterministic card renders at once and the AI text follows; fact tiles always come from the analytical output,
// never from AI text. M6-V: only the primary card is enriched automatically; a supporting card is explained on demand
// ("Explain with AI", remembered for that card's group while it stays visible).

import { useEffect, useState } from "react";
import { api, apiPost, type AIStatus, type Explanation, type ExplanationsResponse, type FeedCard, type FeedResponse,
  type Participation, type PresetPersona } from "@/lib/api";
import { useLatest } from "@/shared/use-latest";
import { Sources, TierBadge } from "@/shared/evidence-explorer";
import NotificationTray from "@/features/f2_events/notifications";
import PreferencesEditor from "@/features/f1_tracking/preferences-editor";
import { historyKey, requestBody, usePersonas } from "@/features/f1_tracking/personas";
import { PostMatchReport, SummaryCard } from "@/features/f6_summaries/summaries";
import { SourceBadge } from "@/shared/source-badge";

const LEVEL: Record<FeedCard["level"], string> = {
  critical: "border-red-500/50", highly_relevant: "border-accent/50", supporting: "border-white/15", background: "border-white/10",
};
const text = (s: string) => s.replaceAll("_", " ");
const PARTICIPATION: Record<Participation, string> = {
  awaiting_xi: "playing XI not yet revealed", unconfirmed: "not in the revealed XI (could still appear as a substitute)",
  did_not_play: "did not play in this match", not_in_match: "not in this match",
};

const group = (c: FeedCard) => c.dedupe_key.split("#")[0];

function asAt(x: Explanation): string | null {
  const a = x.as_of;
  return a?.score && a.overs ? `explains the situation at ${String(a.score)} (${String(a.overs)} ov)` : null;
}

function AiText({ x, onExplain }: { x: Explanation | undefined; onExplain?: () => void }) {
  if (!x) return onExplain ? <button className="btn" onClick={onExplain}>Explain with AI</button> : null;
  if (x.source === "fallback") return <SourceBadge source="fallback" reason={x.reason} />;
  return (
    <div className="space-y-0.5 rounded border border-accent/20 p-1.5">
      <SourceBadge source={x.source} reason={asAt(x)} />
      <p className="font-medium">{x.headline}</p>
      <p>{x.explanation}</p>
      {x.observations.length > 0 && <ul className="list-disc pl-4">{x.observations.map((o) => <li key={o.text}>{o.text}</li>)}</ul>}
      {x.focus && <p className="text-muted">For you: {x.focus}</p>}
    </div>
  );
}

function Card({ c, primary, ai, onExplain }: { c: FeedCard; primary?: boolean; ai?: Explanation; onExplain?: () => void }) {
  return (
    <article className={`space-y-1 rounded-lg border p-2 ${LEVEL[c.level]} ${primary ? "bg-white/5" : ""}`}>
      <p className="text-[11px] uppercase text-muted">{text(c.level)} · {text(c.category)} · {c.subject}</p>
      <p className={primary ? "font-semibold" : "font-medium"}>{c.headline}</p>
      {c.takeaway && !c.explanation && <p>{c.takeaway}</p>}
      {c.explanation && <p className="text-muted">{c.explanation}</p>}
      <AiText x={ai} onExplain={onExplain} />
      {c.facts.length > 0 && (
        <ul className="flex flex-wrap gap-x-3 text-muted tabular-nums">
          {c.facts.map((f) => <li key={f.label}>{f.label}: <span className="text-fg">{f.value ?? "—"}</span> <span className="text-[10px]">({f.kind})</span></li>)}
        </ul>
      )}
      {c.limitations.length > 0 && <p className="text-amber-300">{c.limitations.join(" ")}</p>}
      <details>
        <summary className="cursor-pointer text-muted">Why am I seeing this? · evidence ({c.quality})</summary>
        <div className="mt-1 space-y-1">
          <p className="tabular-nums text-muted">S {c.score.S.toFixed(2)} = relevance {c.score.U.toFixed(2)}, significance {c.score.M.toFixed(2)}, context {c.score.C.toFixed(2)}, evidence {c.score.E.toFixed(2)}, novelty {c.score.N.toFixed(2)}</p>
          <ul className="list-disc pl-4">{c.reasons.map((r) => <li key={r}>{r}</li>)}</ul>
          {c.scope && <p className="text-muted">Scope: {c.scope}</p>}
          {c.evidence.map((e) => (
            <div key={e.evidence_id} className="rounded border border-white/10 p-1">
              <p><TierBadge tier={e.tier} /> {e.selected_label ?? e.analysis} · {e.observations} {e.observation_unit ?? ""} · {e.distinct_matches} matches</p>
              <p className="text-muted">{e.scope}</p>
              {e.values && <p className="tabular-nums text-muted">{Object.entries(e.values).map(([k, v]) => `${text(k)} ${v ?? "—"}`).join(" · ")}</p>}
              {e.uncertainty && <p className="text-muted">{e.uncertainty.note}</p>}
              {e.observations > 0 && <Sources ev={{ id: e.evidence_id, recovery: e.recovery }} />}
            </div>
          ))}
          {c.related.length > 0 && <p className="text-muted">Grouped with: {c.related.map((r) => r.headline).join(" · ")}</p>}
          <p className="text-[10px] text-muted">Trigger {text(c.trigger.type)} at {c.trigger.position} · revision {c.lifecycle.revision}{c.deterministic_text ? " · deterministic text" : ""}</p>
        </div>
      </details>
    </article>
  );
}

function FeedColumn({ personaId, matchId, position }: { personaId: string; matchId: string; position: number }) {
  const prefs = usePersonas((s) => s.personas[personaId]);
  const hist = usePersonas((s) => s.history[historyKey(personaId, matchId)]);
  const { applyFeed, leave, comeBack, dismissCatchUp, resetHistory } = usePersonas.getState();
  const [editing, setEditing] = useState(false);
  const [asked, setAsked] = useState<string[]>([]);       // supporting-card groups the fan asked to explain
  // "returning" is part of the key so coming back requests the catch-up at the current position.
  const key = prefs ? `${personaId}|${matchId}|${position}|${hist?.returning ?? false}|${JSON.stringify(prefs)}` : null;
  const r = useLatest<FeedResponse>(key, async () => {
    const s = usePersonas.getState();
    const p = s.personas[personaId];
    const body = requestBody(s.history[historyKey(personaId, matchId)], p, position);
    const f = await apiPost<FeedResponse>(`/api/replay/${encodeURIComponent(matchId)}/feed`, body);
    applyFeed(personaId, f);
    return f;
  });
  const f = r.data?.match_id === matchId && r.data.persona_id === personaId ? r.data : null;
  const cards = f ? [f.primary, ...f.supporting.filter((c) => asked.includes(group(c)))]
    .filter((c): c is FeedCard => c !== null).slice(0, 4) : [];
  const aiKey = prefs && cards.length ? `${matchId}|${cards.map((c) => `${c.id}:${c.dedupe_key}`).join(",")}|${JSON.stringify(prefs)}` : null;
  const ai = useLatest<ExplanationsResponse>(aiKey, () => apiPost<ExplanationsResponse>(
    `/api/replay/${encodeURIComponent(matchId)}/explanations`,
    { preferences: usePersonas.getState().personas[personaId], position, card_ids: cards.map((c) => c.id) }));
  const aiById = Object.fromEntries((ai.data?.items ?? []).map((x) => [x.id, x]));
  if (!prefs) return null;
  const away = hist?.awayFrom !== null && hist?.awayFrom !== undefined && !hist.returning;
  return (
    <div className="min-w-0 flex-1 space-y-2 text-xs">
      <div className="flex flex-wrap items-center gap-2">
        <span className="text-sm font-semibold">{prefs.label}</span>
        <span className="text-muted">{prefs.depth} · alerts {prefs.alerts}</span>
        {r.busy && <span className="text-muted">updating…</span>}
        <button className="btn ml-auto" onClick={() => setEditing(!editing)}>{editing ? "Close settings" : "Settings"}</button>
        {away
          ? <button className="btn btn-on" onClick={() => comeBack(personaId, matchId)}>Come back</button>
          : <button className="btn" onClick={() => leave(personaId, matchId, position)} title="Simulate stepping away; returning shows a catch-up">Step away</button>}
      </div>
      {editing && <PreferencesEditor personaId={personaId} matchId={matchId} position={position} />}
      {r.error && <p className="text-red-400">{r.error}</p>}
      {away && <p className="text-amber-300">Away since position {hist?.awayFrom}: notifications still collect; catch-up on return.</p>}
      {f && (
        <>
          <div className="rounded-lg border border-white/10 p-2 tabular-nums">
            <p>{f.overview.innings.map((i) => `${i.batting_team} ${i.runs}/${i.wickets} (${i.overs})${i.target ? ` target ${i.target}` : ""}`).join(" · ") || text(f.overview.status)}</p>
            {f.overview.live && <p className="text-muted">{f.overview.live.phase ?? ""}{f.overview.live.runs_required !== null ? ` · need ${f.overview.live.runs_required} from ${f.overview.live.balls_remaining}` : ""}{f.overview.live.bowler ? ` · bowler ${f.overview.live.bowler}` : ""}</p>}
            {f.overview.result && <p className="font-medium text-accent">{f.overview.result}</p>}
          </div>
          {(f.tracked.length > 0 || f.teams.length > 0) && (
            <ul className="flex flex-wrap gap-1">
              {f.tracked.map((t) => <li key={t.player_id} className="rounded bg-accent/15 px-1.5 py-0.5" title={t.figures.map((x) => Object.entries(x).map(([k, v]) => `${k} ${v}`).join(", ")).join(" | ")}>{t.name}: {text(t.status)}{t.source === "watchlist" ? " (watchlist)" : ""}</li>)}
              {f.teams.map((t) => <li key={t} className="rounded bg-white/10 px-1.5 py-0.5">{f.team_labels[t] ?? usePersonas.getState().names[t] ?? t}</li>)}
            </ul>
          )}
          {(f.unmatched.players.length > 0 || f.unmatched.teams.length > 0) && (
            <ul className="text-muted">{[...f.unmatched.players, ...f.unmatched.teams].map((x) => (
              <li key={x}>{f.team_labels[x] ?? usePersonas.getState().names[x] ?? x}: {PARTICIPATION[f.participation[x] ?? "not_in_match"]}</li>))}</ul>
          )}
          {f.watchlist_expired && <p className="text-muted">Watchlist expired with the result.</p>}
          {hist?.catchUp && <SummaryCard f={hist.catchUp} matchId={matchId} prefs={prefs} onDismiss={() => dismissCatchUp(personaId, matchId)} />}
          {f.overview.status === "complete" && <PostMatchReport matchId={matchId} prefs={prefs} position={position} depth={prefs.depth} />}
          {ai.busy && cards.length > 0 && <p className="text-[10px] text-muted">Preparing AI explanations…</p>}
          {f.primary ? <Card c={f.primary} primary ai={aiById[f.primary.id]} /> : <p className="text-muted">No intelligence yet at this position.</p>}
          {f.supporting.map((c) => <Card key={c.id} c={c} ai={aiById[c.id]}
            onExplain={asked.includes(group(c)) ? undefined : () => setAsked([...asked, group(c)])} />)}
          {f.background.length > 0 && (
            <details><summary className="cursor-pointer text-muted">Background ({f.background.length}{f.hidden ? `, ${f.hidden} hidden` : ""})</summary>
              <ul className="list-disc pl-4">{f.background.map((b) => <li key={b.id}>{b.headline} <span className="text-muted">({text(b.category)}, S {b.score.toFixed(2)})</span></li>)}</ul>
            </details>
          )}
          {f.events.length > 0 && (
            <div><p className="font-medium">Recent events</p>
              <ul className="space-y-0.5">{f.events.map((e) => <li key={e.id} className={e.significance === "critical" || e.significance === "important" ? "text-fg" : "text-muted"}>{e.title ?? e.text}{e.relevance === "direct" ? " ★" : ""}</li>)}</ul>
            </div>
          )}
          <NotificationTray items={hist?.tray ?? []} onClear={() => resetHistory(personaId, matchId)} />
          <p className="text-[10px] text-muted">Feed policy {f.feed_policy_version} · {f.stats.candidates} candidates in {f.stats.groups} groups · {f.stats.generation_ms} ms{f.stats.shared_candidates_cached ? " (shared candidates cached)" : ""}</p>
        </>
      )}
    </div>
  );
}

export default function FeedPanel({ matchId, position }: { matchId: string; position: number }) {
  const order = usePersonas((s) => s.order);
  const personas = usePersonas((s) => s.personas);
  const [selected, setSelected] = useState<string[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [aiStatus, setAiStatus] = useState<AIStatus | null>(null);
  useEffect(() => {
    api<AIStatus>("/api/ai/status").then(setAiStatus).catch(() => setAiStatus(null));
    api<PresetPersona[]>("/api/personas/presets")
      .then((p) => usePersonas.getState().seed(p))
      .catch((e: unknown) => setError(e instanceof Error ? e.message : "Could not load personas"));
  }, []);
  const shown = (selected.length ? selected : order.slice(0, 1)).filter((id) => personas[id]);
  const pick = (slot: number, id: string) => {
    const next = [...shown];
    next[slot] = id;
    setSelected([...new Set(next)]);
  };
  return (
    <section className="space-y-2 rounded-lg border border-white/10 p-3">
      <div className="flex flex-wrap items-center gap-2 text-xs">
        <h3 className="text-sm font-semibold">Personalised feed</h3>
        {shown.map((id, slot) => (
          <select key={slot} className="input" value={id} onChange={(e) => pick(slot, e.target.value)} aria-label={`Persona ${slot + 1}`}>
            {order.map((p) => <option key={p} value={p}>{personas[p]?.label ?? p}</option>)}
          </select>
        ))}
        {shown.length === 1 && order.length > 1 && <button className="btn" onClick={() => setSelected([shown[0], order.find((p) => p !== shown[0])!])}>Compare</button>}
        {shown.length === 2 && <button className="btn" onClick={() => setSelected([shown[0]])}>Single</button>}
        <button className="btn" onClick={() => setSelected([usePersonas.getState().addCustom(), ...shown.slice(1)])}>New persona</button>
        {aiStatus && (
          <span className="ml-auto text-muted" title="Provider key stays on the backend">
            AI: {!aiStatus.enabled ? "disabled" : aiStatus.mock ? "mock (test only)" : aiStatus.configured ? `${aiStatus.provider} ${aiStatus.model}` : "not configured, verified facts only"}
          </span>
        )}
      </div>
      {error && <p className="text-xs text-red-400">{error}</p>}
      <div className="flex flex-col gap-4 lg:flex-row">
        {shown.map((id) => <FeedColumn key={id} personaId={id} matchId={matchId} position={position} />)}
      </div>
    </section>
  );
}
