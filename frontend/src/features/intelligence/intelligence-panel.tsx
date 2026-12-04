"use client";

// M4 development intelligence panel ("Behind the intelligence"). Follows the replay position automatically with the
// shared non-starving latest-wins hook; a response for an older position is labelled as such. The factual replay
// keeps playing while analysis loads. Every number comes from the backend.

import { useState } from "react";
import { api, type IntelCandidate, type IntelEvidenceRef, type IntelligenceResponse } from "@/lib/api";
import { Sources, TierBadge } from "@/shared/evidence-explorer";
import { useLatest } from "@/shared/use-latest";

const QUALITY_STYLE: Record<IntelCandidate["quality"], string> = {
  stronger: "bg-emerald-500/20 text-emerald-300",
  standard: "bg-sky-500/20 text-sky-300",
  limited: "bg-amber-500/20 text-amber-300",
  insufficient: "bg-white/5 text-muted",
  factual: "bg-white/10 text-fg",
};
const SECTIONS: { title: string; match: (c: IntelCandidate) => boolean }[] = [
  { title: "Match", match: (c) => c.category.startsWith("match.") },
  { title: "Matchups", match: (c) => c.category === "player.matchup" },
  { title: "Players", match: (c) => c.category.startsWith("player.") && c.category !== "player.matchup" },
];
const show = (v: unknown) => (v === null || v === undefined ? "—" : String(v));

function EvidenceRef({ e }: { e: IntelEvidenceRef }) {
  const [open, setOpen] = useState(false);
  const u = e.uncertainty;
  return (
    <li className="space-y-1">
      <p>
        <TierBadge tier={e.tier} /> <span className="text-muted">{e.role}:</span> {e.analysis}
        {e.selected_label ? <span className="text-muted"> · {e.selected_label}</span> : <span className="text-amber-300"> · no usable candidate (values withheld)</span>}
        <span className="tabular-nums text-muted"> · {e.observations} {e.observation_unit} · {e.distinct_matches} matches</span>
        <button className="ml-2 text-accent" onClick={() => setOpen(!open)}>{open ? "hide" : "inspect"}</button>
      </p>
      {open && (
        <div className="space-y-1 border-l border-white/10 pl-3 text-muted">
          <p>Subject: {e.subject}</p>
          <p>Scope: {e.scope}{e.relaxed.length ? ` · relaxed: ${e.relaxed.join(", ")}` : ""} · {e.candidates_considered} candidates considered</p>
          {e.date_range && <p className="tabular-nums">Dates: {e.date_range[0]} to {e.date_range[1]}</p>}
          {Object.keys(e.by_competition).length > 0 && (
            <p className="tabular-nums">By competition: {Object.entries(e.by_competition).map(([k, b]) => `${k.toUpperCase()} ${b.observations} (${b.tier})`).join(" · ")}</p>
          )}
          {e.values && <p className="tabular-nums text-fg">{Object.entries(e.values).map(([k, v]) => `${k.replaceAll("_", " ")} ${show(v)}`).join(" · ")}</p>}
          {e.distribution && <p className="tabular-nums">Spread (not an interval): {Object.entries(e.distribution).map(([k, v]) => `${k} ${show(v)}`).join(" · ")}</p>}
          {u?.lower_pct != null && <p className="tabular-nums">95% Wilson interval {u.lower_pct}–{u.upper_pct}% · {u.denominator}</p>}
          {e.matched_ranges && <p className="tabular-nums">Matched: {Object.entries(e.matched_ranges).map(([k, [a, b]]) => `${k} ${show(a)}–${show(b)}`).join(" · ")}</p>}
          <p>Evidence {e.evidence_id} · {e.metric_id}</p>
          {e.observations > 0 && <Sources ev={{ id: e.evidence_id, recovery: e.recovery }} />}
        </div>
      )}
    </li>
  );
}

function Card({ c }: { c: IntelCandidate }) {
  const [open, setOpen] = useState(false);
  return (
    <div className={`space-y-1 rounded-lg border p-2 ${c.significance.level === "high" ? "border-accent/50" : "border-white/10"}`}>
      <p className="flex flex-wrap items-center gap-1 text-xs text-muted">
        <span className={`rounded px-1.5 py-0.5 ${QUALITY_STYLE[c.quality]}`}>{c.quality}</span>
        <span>{c.category}</span>
        <span>· {c.lifecycle.status}{c.lifecycle.revision > 1 ? ` (rev ${c.lifecycle.revision})` : ""}</span>
        <span>· trigger: {c.trigger.type} @ {c.trigger.event_id}</span>
        {c.significance.signals.length > 0 && <span>· {c.significance.signals.join(", ")}</span>}
      </p>
      <p>{c.headline}</p>
      <button className="text-xs text-accent" onClick={() => setOpen(!open)}>{open ? "less" : "details and evidence"}</button>
      {open && (
        <div className="space-y-1 text-xs">
          {c.explanation && <p>{c.explanation}</p>}
          {c.facts.length > 0 && <p className="tabular-nums text-muted">Live facts: {c.facts.map((f) => `${f.label} ${show(f.value)}`).join(" · ")}</p>}
          {c.subject.roles && c.subject.roles.length > 0 && <p className="text-muted">Roles: {c.subject.roles.map((r) => `${r.role} (${r.basis})`).join("; ")}</p>}
          {c.evidence.length > 0 && <ul className="space-y-1">{c.evidence.map((e) => <EvidenceRef key={`${e.role}-${e.evidence_id}`} e={e} />)}</ul>}
          {c.limitations.length > 0 && <ul className="list-disc pl-4 text-muted">{c.limitations.map((l) => <li key={l}>{l}</li>)}</ul>}
          <p className="text-muted">Valid: {c.validity.conditions.join("; ")} · id {c.id} · deterministic text (not AI-generated)</p>
        </div>
      )}
    </div>
  );
}

export default function IntelligencePanel({ matchId, position }: { matchId: string; position: number }) {
  // Non-starving latest-wins loading (M5): fast playback updates at backend pace instead of waiting for a pause.
  const latest = useLatest<IntelligenceResponse>(`${matchId}:${position}`, (key) => {
    const [mid, pos] = key.split(":");
    return api<IntelligenceResponse>(`/api/replay/${encodeURIComponent(mid)}/intelligence`, { position: Number(pos) });
  });
  const { data, error, busy: loading } = latest;
  const current = data && data.match_id === matchId ? data : null;
  const stale = current !== null && current.position !== position;
  return (
    <details open className="rounded-lg border border-white/10 p-3 text-sm">
      <summary className="cursor-pointer font-medium">Contextual intelligence (development, updates automatically)</summary>
      <div className="mt-2 space-y-3">
        <p className="text-xs text-muted tabular-nums">
          {loading ? "Updating… " : ""}
          {current ? `Position ${current.position} · ${current.candidates.length} active · cutoff ${current.cutoff} · ${current.cached ? "cached" : `${current.stats.generation_ms} ms, ${current.stats.evidence_queries} evidence queries`}` : "No intelligence yet."}
          {stale && <span className="ml-2 text-amber-300">Showing position {current.position}; the replay has moved.</span>}
        </p>
        {error && <p className="text-xs text-red-400">{error}</p>}
        {current && current.candidates.length === 0 && <p className="text-muted">No intelligence applies at this position.</p>}
        {current && SECTIONS.map((sec) => {
          const cs = current.candidates.filter(sec.match);
          if (!cs.length) return null;
          return (
            <div key={sec.title} className="space-y-2">
              <p className="text-xs font-medium uppercase tracking-wide text-muted">{sec.title}</p>
              {cs.map((c) => <Card key={c.id} c={c} />)}
            </div>
          );
        })}
        {current && current.lifecycle.length > 0 && (
          <details className="text-xs text-muted">
            <summary className="cursor-pointer">Earlier intelligence ({current.lifecycle.length} most recent)</summary>
            <ul className="mt-1 tabular-nums">
              {current.lifecycle.map((l) => <li key={`${l.group_key}-${l.revision}-${l.status}`}>{l.status} · {l.category} · {l.group_key} · rev {l.revision} · positions {l.from_position}–{l.to_position}</li>)}
            </ul>
          </details>
        )}
      </div>
    </details>
  );
}
