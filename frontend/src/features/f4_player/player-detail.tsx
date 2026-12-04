"use client";

// F4 player detail (M7–M8): one player's situational intelligence at the shared cursor. Figures come from the replay
// state; intelligence from GET /api/replay/{id}/intelligence (the same shared candidates every persona ranks), filtered
// to cards about this player: roles, batting entry / phase / current contribution, bowling spell / phase / pressure and
// direct matchups. Evidence opens the full historical record.

import { useState } from "react";
import { api, type IntelCandidate, type IntelligenceResponse } from "@/lib/api";
import { useLatest } from "@/shared/use-latest";
import { EvidenceDetail, TierBadge } from "@/shared/evidence-explorer";
import { human, fixed } from "@/shared/cricket";
import { Empty, ErrorNote, Kind, Skeleton } from "@/shared/ui";
import { useWorkspace } from "@/showcase/store";

function Card({ c }: { c: IntelCandidate }) {
  const [ev, setEv] = useState<string | null>(null);
  return (
    <article className="space-y-1.5 rounded-xl border border-line bg-panel p-3 text-xs">
      <p className="flex flex-wrap items-center gap-1.5 text-[10px] text-muted">{human(c.category.replace(/^player\./, ""))}{c.quality !== "factual" && <TierBadge tier={c.quality} />}</p>
      <p className="text-sm leading-snug">{c.headline}</p>
      {c.facts.length > 0 && <p className="text-muted">{c.facts.map((f) => `${f.label}: ${f.value ?? "—"}`).join(" · ")}</p>}
      {c.limitations.length > 0 && <p className="text-warn">{c.limitations[0]}</p>}
      {c.evidence.filter((e) => e.observations > 0).map((e) => (
        <div key={e.evidence_id}>
          {ev === e.evidence_id ? <EvidenceDetail id={e.evidence_id} recovery={e.recovery} />
            : <button className="text-accent" onClick={() => setEv(e.evidence_id)}>Evidence: {e.selected_label ?? e.analysis} ({e.observations} {e.observation_unit})</button>}
        </div>
      ))}
    </article>
  );
}

export default function PlayerDetail({ matchId, position, playerId }: { matchId: string; position: number; playerId: string }) {
  const replay = useWorkspace((s) => s.replay);
  const r = useLatest<IntelligenceResponse>(`${matchId}:${position}`, () =>
    api<IntelligenceResponse>(`/api/replay/${encodeURIComponent(matchId)}/intelligence`, { position }));
  const cards = (r.data?.match_id === matchId ? r.data.candidates : [])
    .filter((c) => c.category.startsWith("player.") && (c.subject.player_ids.includes(playerId) || c.related.player_ids.includes(playerId)));
  const lines = (replay?.match_id === matchId ? replay.innings : []).flatMap((i) => [
    ...i.batting.filter((b) => b.player.player_id === playerId).map((b) => `Batting (innings ${i.number}): ${b.runs}${b.status === "out" ? "" : "*"} off ${b.balls}, SR ${fixed(b.strike_rate, 1)}${b.dismissal ? ` · ${b.dismissal.text}` : ""}`),
    ...i.bowling.filter((w) => w.player.player_id === playerId).map((w) => `Bowling (innings ${i.number}): ${w.wickets}/${w.runs} from ${w.overs} overs, economy ${fixed(w.economy)}`),
  ]);
  return (
    <div className="space-y-3">
      <div className="space-y-1"><p className="label flex items-center gap-1">This match <Kind kind="live" /></p>
        {lines.length ? <ul className="space-y-0.5 text-sm">{lines.map((l) => <li key={l}>{l}</li>)}</ul> : <p className="text-xs text-muted">Not involved yet at this point of the replay.</p>}
      </div>
      <p className="label flex items-center gap-1">In context <Kind kind="historical" /></p>
      {r.error && <ErrorNote message={r.error} />}
      {!r.data && !r.error && <Skeleton lines={4} />}
      {r.data && !cards.length && <Empty>No situational intelligence about this player at this moment.</Empty>}
      {cards.map((c) => <Card key={c.id} c={c} />)}
    </div>
  );
}
