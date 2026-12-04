"use client";

// Behind the Intelligence (M7–M8): the actual runtime flow at the shared cursor, for evaluators. Nothing here is
// narrated or reconstructed: every value is read from existing APIs (dataset, replay state, /intelligence, the active
// persona's /feed and /explanations responses, /ai/status, /analysis). Diagnostics stay out of the fan companion.
// Flow: F0 data -> replay engine -> statistics -> historical matching -> reliability -> F3/F4 intelligence -> F1/F2 user
// and event context -> F5 ranking -> F6 summaries -> grounded AI.

import { useEffect, useState } from "react";
import { api, type AIStatus, type DatasetInfo, type IntelCandidate, type IntelligenceResponse } from "@/lib/api";
import { useLatest } from "@/shared/use-latest";
import EvidenceExplorer, { TierBadge } from "@/shared/evidence-explorer";
import { eventText, human } from "@/shared/cricket";
import { ErrorNote, Skeleton } from "@/shared/ui";
import { usePersonas } from "@/features/f1_tracking/personas";
import { useWorkspace } from "./store";

function Stage({ n, title, owner, children }: { n: number; title: string; owner: string; children: React.ReactNode }) {
  return (
    <li className="relative flex gap-3 pb-4 last:pb-0">
      <span className="z-10 flex h-6 w-6 shrink-0 items-center justify-center rounded-full border border-accent/40 bg-bg text-[10px] font-semibold text-accent">{n}</span>
      <div className="min-w-0 flex-1 space-y-0.5">
        <p className="text-sm font-medium">{title} <span className="text-[10px] font-normal text-muted">· {owner}</span></p>
        <div className="text-xs text-muted">{children}</div>
      </div>
    </li>
  );
}

function Candidate({ c }: { c: IntelCandidate }) {
  const [open, setOpen] = useState(false);
  return (
    <li className="rounded-lg border border-line p-2 text-xs">
      <button className="w-full text-left" aria-expanded={open} onClick={() => setOpen(!open)}>
        <span className="flex flex-wrap items-center gap-1.5 text-[10px] text-muted">{c.quality !== "factual" ? <TierBadge tier={c.quality} short /> : <span>factual</span>}
          <span>{c.category}</span><span>· {c.lifecycle.status} rev {c.lifecycle.revision}</span><span>· trigger {human(c.trigger.type)} at {c.trigger.position}</span><span>· significance {c.significance.level}</span></span>
        <span className="mt-0.5 block text-fg">{c.headline}</span>
      </button>
      {open && (
        <div className="mt-1.5 space-y-1 text-muted">
          {c.evidence.map((e) => <p key={`${e.role}${e.evidence_id}`}><TierBadge tier={e.tier} short /> {e.role}: {e.analysis} · {e.selected_label ?? "no usable comparison (values withheld)"} · {e.observations} {e.observation_unit} · {e.candidates_considered} comparisons considered{e.relaxed.length ? ` · broadened: ${e.relaxed.join(", ")}` : ""}</p>)}
          <p>Valid while: {c.validity.conditions.join("; ")}</p>
          <p>Deterministic text (not AI) · id {c.id}</p>
        </div>
      )}
    </li>
  );
}

export default function Behind() {
  const matchId = useWorkspace((s) => s.matchId);
  const position = useWorkspace((s) => s.position);
  const replay = useWorkspace((s) => s.replay);
  const active = useWorkspace((s) => s.active);
  const feed = useWorkspace((s) => s.feeds[active]);
  const expl = useWorkspace((s) => s.explanations[active]);
  const prefs = usePersonas((s) => s.personas[active]);
  const [ds, setDs] = useState<DatasetInfo | null>(null);
  const [ai, setAi] = useState<AIStatus | null>(null);
  const intel = useLatest<IntelligenceResponse>(`${matchId}:${position}`, () =>
    api<IntelligenceResponse>(`/api/replay/${encodeURIComponent(matchId)}/intelligence`, { position }));
  useEffect(() => { api<DatasetInfo>("/api/dataset").then(setDs).catch(() => setDs(null)); }, []);
  useEffect(() => { api<AIStatus>("/api/ai/status").then(setAi).catch(() => setAi(null)); }, [position]);
  const i = intel.data?.match_id === matchId ? intel.data : null;
  const f = feed?.match_id === matchId ? feed : null;
  const tiers = i ? i.candidates.reduce<Record<string, number>>((a, c) => ({ ...a, [c.quality]: (a[c.quality] ?? 0) + 1 }), {}) : {};
  const primaryAi = f?.primary ? expl?.items.find((x) => x.id === f.primary?.id) : undefined;
  const ranked = f ? [f.primary, ...f.supporting].filter((c) => c !== null) : [];
  return (
    <div className="space-y-5">
      <section className="card p-4">
        <h2 className="mb-1 text-base font-semibold">How this answer was produced</h2>
        <p className="mb-4 text-xs text-muted">Live values at the current replay moment, read from the running system. Calculations come from the replay engine and DuckDB queries over the pinned Cricsheet archive; the language model only words explanations from those verified facts, and is checked before anything is shown.</p>
        <ol className="relative before:absolute before:bottom-3 before:left-3 before:top-3 before:w-px before:bg-line">
          <Stage n={1} title="Historical data" owner="F0">{ds ? <>Build {ds.build_version} · {Object.entries(ds.counts).slice(0, 3).map(([k, v]) => `${v.toLocaleString()} ${human(k)}`).join(" · ")}</> : "Loading…"}</Stage>
          <Stage n={2} title="Replay engine" owner="shared cricket rules">{replay?.match_id === matchId ? <>Event {replay.position}: {eventText(replay)}. Facts revealed only up to this event.</> : "Loading…"}</Stage>
          <Stage n={3} title="Statistics and historical matching" owner="shared history">{i ? <>{i.stats.evidence_queries} evidence queries · cutoff: matches before {i.cutoff} · {i.cached ? "reused (cached)" : `${i.stats.generation_ms} ms`}</> : "Loading…"}</Stage>
          <Stage n={4} title="Reliability" owner="shared history">{i ? Object.entries(tiers).map(([k, v]) => `${v} ${k}`).join(" · ") || "No candidates" : "…"}. Insufficient samples are withheld, never shown as values.</Stage>
          <Stage n={5} title="Match and player intelligence" owner="F3 / F4">{i ? <>{i.candidates.length} active insights ({i.candidates.filter((c) => c.category.startsWith("match.")).length} match, {i.candidates.filter((c) => c.category === "player.matchup").length} matchups, {i.candidates.filter((c) => c.category.startsWith("player.") && c.category !== "player.matchup").length} player)</> : "…"}</Stage>
          <Stage n={6} title="Fan and event context" owner="F1 / F2">{f && prefs ? <>{prefs.label}: {prefs.players.length} players, {prefs.teams.length} teams followed · interests {prefs.interests.map(human).join(", ") || "none"} · {f.events.length} recent events · alerts {prefs.alerts}</> : "Waiting for the companion's feed…"}</Stage>
          <Stage n={7} title="Personal ranking" owner="F5">{f ? <>{f.stats.candidates} candidates in {f.stats.groups} groups → 1 top, {f.supporting.length} supporting, {f.background.length} background, {f.hidden} hidden · policy {f.feed_policy_version}</> : "…"}</Stage>
          <Stage n={8} title="Summaries" owner="F6">Catch-up and match summaries are built from the same events and figures; AI narration is optional and labelled.</Stage>
          <Stage n={9} title="Grounded AI" owner="shared AI">
            {ai ? <>{!ai.enabled ? "Disabled" : ai.mock ? "Mock transport (tests only)" : ai.configured ? `${ai.provider} ${ai.model}` : "Not configured: verified factual text only"} · {ai.calls} calls, {ai.cache_hits} reused, {ai.failures} fallbacks{Object.keys(ai.failure_kinds).length ? ` (${Object.entries(ai.failure_kinds).map(([k, v]) => `${human(k)} ${v}`).join(", ")})` : ""}</> : "…"}
            {primaryAi && <span className="block">Top card: {primaryAi.source === "fallback" ? `fallback (${primaryAi.reason})` : `${primaryAi.source}${primaryAi.as_of ? `, anchored at ${String(primaryAi.as_of.score ?? "")} (event ${primaryAi.as_of.position})` : ""}`} · prompt {expl?.prompt_version}{primaryAi.meta.trimmed ? " · trimmed to whole sentences" : ""}</span>}
          </Stage>
        </ol>
      </section>

      <section className="card space-y-2 p-4" aria-label="Ranking">
        <h3 className="text-sm font-semibold">Ranking for {prefs?.label ?? "this fan"}</h3>
        {!f ? <Skeleton lines={3} /> : (
          <div className="overflow-x-auto">
            <table className="w-full min-w-[520px] text-left text-[11px]">
              <thead className="text-muted"><tr><th className="py-1">Insight</th><th>Place</th><th title="Relevance to this fan">U</th><th title="Match significance">M</th><th title="Context">C</th><th title="Evidence quality">E</th><th title="Novelty">N</th><th>Score S</th></tr></thead>
              <tbody>
                {ranked.map((c, k) => (
                  <tr key={c.id} className="border-t border-line">
                    <td className="max-w-[260px] truncate py-1" title={c.headline}>{c.headline}</td><td>{k === 0 ? "top" : "supporting"}</td>
                    {(["U", "M", "C", "E", "N", "S"] as const).map((x) => <td key={x} className={x === "S" ? "font-medium text-fg" : "text-muted"}>{c.score[x].toFixed(2)}</td>)}
                  </tr>
                ))}
                {f.background.map((b) => <tr key={b.id} className="border-t border-line text-muted"><td className="max-w-[260px] truncate py-1" title={b.headline}>{b.headline}</td><td>background</td><td colSpan={5} /><td>{b.score.toFixed(2)}</td></tr>)}
              </tbody>
            </table>
          </div>
        )}
        <p className="text-[10px] text-muted">Weights: {f ? Object.entries(f.weights).map(([k, v]) => `${k} ${v}`).join(" · ") : "…"}. Similar insights are grouped and only the best of each group competes.</p>
      </section>

      <section className="card space-y-2 p-4" aria-label="Active insights">
        <h3 className="text-sm font-semibold">Every active insight at this moment (before personalisation)</h3>
        {intel.error && <ErrorNote message={intel.error} />}
        {!i ? <Skeleton lines={4} /> : <ul className="space-y-1.5">{i.candidates.map((c) => <Candidate key={c.id} c={c} />)}</ul>}
      </section>

      <section className="card space-y-2 p-4" aria-label="Comparison populations">
        <h3 className="text-sm font-semibold">Comparison populations</h3>
        <p className="text-xs text-muted">Each question is tried from the most specific comparison to broader ones; the first with enough data is used, and broadening is disclosed.</p>
        <EvidenceExplorer matchId={matchId} position={position} />
      </section>
    </div>
  );
}
