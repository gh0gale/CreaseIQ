"use client";

// Behind the Intelligence (M7–M8; simplified after the D-054 polish): one ball followed through the running system, as
// six steps the evaluator clicks through (data, this ball, history, insights, ranking for the fan, AI). Nothing here is
// narrated or reconstructed: every value is read from existing APIs (dataset, replay state, /intelligence, the active
// persona's /feed and /explanations responses, /ai/status, /analysis). The evaluator can step the ball and switch fan
// to watch the values change. The full technical tables stay under "Technical detail".

import { useEffect, useState } from "react";
import { ChevronLeft, ChevronRight } from "lucide-react";
import { api, type AIStatus, type DatasetInfo, type IntelCandidate, type IntelligenceResponse } from "@/lib/api";
import { useLatest } from "@/shared/use-latest";
import EvidenceExplorer, { TierBadge } from "@/shared/evidence-explorer";
import { eventText, human } from "@/shared/cricket";
import { ErrorNote, Skeleton } from "@/shared/ui";
import { usePersonas } from "@/features/f1_tracking/personas";
import { FanAvatar } from "./fans";
import { useWorkspace } from "./store";

const STEPS = ["Data", "This ball", "History", "Insights", "For the fan", "AI"] as const;
type Step = (typeof STEPS)[number];

/** Plain names for the F5 ranking components (score S is their weighted sum). */
const FACTORS: [("U" | "M" | "C" | "E" | "N"), string][] = [
  ["U", "Fits this fan"], ["M", "Matters in the match"], ["C", "Fits this moment"], ["E", "Strength of evidence"], ["N", "New to the fan"],
];

const firstSentence = (t: string) => t.match(/^.*?[.!?](\s|$)/)?.[0].trim() ?? t;
const SOURCE: Record<string, string> = { ai: "Written now by the AI", ai_cached: "AI text, reused (same facts)", fallback: "Verified text (AI not used)", mock: "Test transport", mock_cached: "Test transport", none: "No text" };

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

function Big({ value, label }: { value: React.ReactNode; label: string }) {
  return <div><p className="display text-4xl">{value}</p><p className="tag mt-1 text-muted">{label}</p></div>;
}

export default function Behind() {
  const matchId = useWorkspace((s) => s.matchId);
  const position = useWorkspace((s) => s.position);
  const replay = useWorkspace((s) => s.replay);
  const active = useWorkspace((s) => s.active);
  const feed = useWorkspace((s) => s.feeds[active]);
  const expl = useWorkspace((s) => s.explanations[active]);
  const personas = usePersonas((s) => s.personas);
  const order = usePersonas((s) => s.order);
  const prefs = personas[active];
  const [step, setStep] = useState<Step>(() => (useWorkspace.getState().guide !== null ? "History" : "This ball"));
  const [ds, setDs] = useState<DatasetInfo | null>(null);
  const [ai, setAi] = useState<AIStatus | null>(null);
  const intel = useLatest<IntelligenceResponse>(`${matchId}:${position}`, () =>
    api<IntelligenceResponse>(`/api/replay/${encodeURIComponent(matchId)}/intelligence`, { position }));
  useEffect(() => { api<DatasetInfo>("/api/dataset").then(setDs).catch(() => setDs(null)); }, []);
  useEffect(() => { api<AIStatus>("/api/ai/status").then(setAi).catch(() => setAi(null)); }, [position]);

  const r = replay?.match_id === matchId ? replay : null;
  const i = intel.data?.match_id === matchId ? intel.data : null;
  const f = feed?.match_id === matchId ? feed : null;
  const top = f?.primary ?? null;
  const topAi = top ? expl?.items.find((x) => x.id === top.id) : undefined;
  const inn = r?.innings.at(-1);
  const score = inn ? `${inn.runs}/${inn.wickets}` : "0/0";
  // Evidence behind what this fan is shown comes first (in their ranking order), then the rest.
  const rank = new Map((f ? [f.primary, ...f.supporting].filter((c) => c !== null) : []).map((c, k) => [c.id, k]));
  const evidence = i ? [...i.candidates].sort((a, b) => (rank.get(a.id) ?? 99) - (rank.get(b.id) ?? 99))
    .flatMap((c) => c.evidence.map((e) => ({ c, e }))) : [];
  const usable = evidence.filter(({ e }) => e.status === "selected");
  const fans = order.filter((id) => personas[id]?.label && (personas[id].players.length || personas[id].teams.length || !id.startsWith("custom-")));
  const move = (d: number) => { useWorkspace.getState().setPlaying(false); useWorkspace.getState().setPosition(Math.max(0, position + d)); };
  const pick = (id: string) => useWorkspace.getState().setPersonas(id);
  const done = !!r?.is_final;
  const limits = [...new Set([...(top?.limitations ?? []), ...(i?.candidates.flatMap((c) => c.limitations) ?? [])])].slice(0, 2);

  const summary: Record<Step, string> = {
    Data: ds ? `${ds.counts.matches.toLocaleString()} matches` : "…",
    "This ball": inn ? `${score} · ${inn.overs} ov` : "Pre-match",
    History: i ? `${usable.length} answer${usable.length === 1 ? "" : "s"}` : "…",
    Insights: i ? `${i.candidates.length} found` : "…",
    "For the fan": f ? `1 of ${f.stats.candidates} chosen` : "…",
    AI: !f ? "…" : !top ? "Nothing to explain" : topAi?.source.startsWith("ai") ? "Explained" : "Verified text",
  };

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center gap-x-5 gap-y-3 rounded-2xl bg-panel p-3 pl-4">
        <div className="flex items-center gap-2">
          <button className="btn btn-sm h-9 w-9 p-0" onClick={() => move(-1)} disabled={position <= 0} aria-label="Previous ball"><ChevronLeft size={16} /></button>
          <button className="btn btn-sm h-9 w-9 p-0" onClick={() => move(1)} disabled={!!r?.is_final} aria-label="Next ball"><ChevronRight size={16} /></button>
          <span className="min-w-0 text-sm"><span className="tag mr-2 text-accent">Following</span>{r ? eventText(r) : "Loading…"}</span>
        </div>
        <span className="flex-1" />
        <div className="flex items-center gap-2" role="radiogroup" aria-label="Fan">
          <span className="tag text-muted">Ranked for</span>
          {fans.map((id) => (
            <button key={id} role="radio" aria-checked={id === active} title={personas[id].label} onClick={() => pick(id)}
              className={`rounded-full transition-opacity ${id === active ? "ring-2 ring-accent ring-offset-2 ring-offset-panel" : "opacity-50 hover:opacity-100"}`}>
              <FanAvatar id={id} label={personas[id].label} size="sm" />
            </button>
          ))}
        </div>
      </div>

      <ol className="grid grid-cols-3 gap-px overflow-hidden rounded-2xl bg-white/10 lg:grid-cols-6" role="tablist" aria-label="Pipeline steps">
        {STEPS.map((s, k) => (
          <li key={s} className="flex">
            <button role="tab" aria-selected={s === step} onClick={() => setStep(s)}
              className={`relative w-full p-3 text-left transition-colors ${s === step ? "bg-raised" : "bg-panel hover:bg-raised/60"}`}>
              <span className={`absolute inset-x-0 top-0 h-0.5 ${s === step ? "bg-accent" : "bg-transparent"}`} aria-hidden />
              <span className="tag text-accent">0{k + 1}</span>
              <span className="block font-bold leading-tight">{s === "For the fan" ? `For ${prefs?.label ?? "the fan"}` : s}</span>
              <span className="mt-0.5 block truncate text-xs text-muted">{summary[s]}</span>
            </button>
          </li>
        ))}
      </ol>

      <div className="arrive min-h-[11rem] rounded-2xl bg-panel p-5" key={step} role="tabpanel">
        {step === "Data" && (
          <Panel title="Real cricket history" text="Every recorded ball from Cricsheet, loaded into a local analytics database. Nothing is typed in by hand.">
            {ds ? <div className="flex flex-wrap gap-8">
              <Big value={ds.counts.matches.toLocaleString()} label="Matches" />
              <Big value={`${(ds.counts.deliveries / 1e6).toFixed(1)}M`} label="Balls" />
              <Big value={ds.counts.players.toLocaleString()} label="Players" />
              <p className="basis-full text-xs text-muted">{ds.competitions.map((c) => `${c.name} ${c.first_match.slice(0, 4)}–${c.last_match.slice(0, 4)}`).join(" · ")}</p>
            </div> : <Skeleton lines={2} />}
          </Panel>
        )}
        {step === "This ball" && (
          <Panel title={done ? "The whole match is known" : "Only what has happened so far"}
            text={done ? "The replay has reached the final event, so the result is now available to the system and to the fans' reports. Step back and everything after that ball is hidden again."
              : "The replay reveals the match one ball at a time. The system knows nothing after this ball, not even the result. Step the ball above and every value here changes."}>
            <div className="flex flex-wrap gap-8">
              <Big value={score} label={inn ? `${inn.batting_team.name.split(" ").at(-1)} · ${inn.overs} overs` : "Before the first ball"} />
              <div className="min-w-0 flex-1 space-y-1.5 text-sm">
                <p><span className="tag mr-2 text-success">Known</span>{r ? eventText(r) : "…"}</p>
                <p><span className="tag mr-2 text-muted">Hidden</span>{done ? "Nothing: the match is complete." : "Every ball after this one, and the result."}</p>
              </div>
            </div>
          </Panel>
        )}
        {step === "History" && (
          <Panel title="Questions asked of the past" text={`For this moment the system looks up comparable situations, using only matches played before ${i?.cutoff ?? "this one"}. If the sample is too small, it says nothing.`}>
            {!i ? <Skeleton lines={3} /> : evidence.length === 0 ? <p className="text-sm text-muted">{done ? "No historical questions once the match is over. Step back to a delivery to see them." : "No historical questions at this ball. Step forward to a delivery."}</p> : (
              <ul className="space-y-2">
                {evidence.slice(0, 4).map(({ c, e }) => (
                  <li key={c.id + e.evidence_id} className="flex items-center gap-3 text-sm">
                    <TierBadge tier={e.tier} />
                    <span className="min-w-0 flex-1 truncate">{rank.has(c.id) && <span className="mr-1.5 text-[10px] font-semibold uppercase text-accent">{rank.get(c.id) === 0 ? "Top card" : "Shown"}</span>}{c.subject.label}: {human(e.analysis)}</span>
                    <span className="shrink-0 text-xs text-muted">{e.status === "selected" ? `${e.observations.toLocaleString()} ${e.observation_unit ?? ""} · ${e.distinct_matches} matches` : "withheld: too few"}</span>
                  </li>
                ))}
                {evidence.length > 4 && <li className="text-xs text-muted">and {evidence.length - 4} more under Technical detail</li>}
                {limits.length > 0 && <li className="border-t border-line pt-2 text-xs text-warn">Qualifications: {limits.join(" · ")}</li>}
              </ul>
            )}
          </Panel>
        )}
        {step === "Insights" && (
          <Panel title="Insights, the same for everyone" text="Match and player intelligence turns those answers into insights. At this stage nothing is personal yet.">
            {!i ? <Skeleton lines={3} /> : (
              <ul className="space-y-2">
                {i.candidates.slice(0, 4).map((c) => (
                  <li key={c.id} className="flex items-start gap-3 text-sm"><span className="chip shrink-0 text-[11px] text-muted">{human(c.category.split(".").pop() ?? c.category)}</span><span className="line-clamp-2">{firstSentence(c.headline)}</span></li>
                ))}
                {i.candidates.length > 4 && <li className="text-xs text-muted">and {i.candidates.length - 4} more</li>}
              </ul>
            )}
          </Panel>
        )}
        {step === "For the fan" && (
          <Panel title={`Ranked for ${prefs?.label ?? "this fan"}`} text="Each insight is scored against the fan's preferences: who they follow, what they care about, how much detail they want. The top score becomes their top card. Switch fan above to see it change.">
            {!top ? <p className="text-sm text-muted">{f ? "Nothing worth showing this fan at this ball." : "Waiting for the fan's feed…"}</p> : (
              <div className="grid gap-5 md:grid-cols-2">
                <div className="space-y-2">
                  <p className="tag text-muted">Top card</p>
                  <p className="line-clamp-3 font-semibold leading-snug">{top.headline}</p>
                  {top.reasons.length > 0 && <ul className="space-y-0.5 text-xs text-muted">{top.reasons.slice(0, 3).map((x) => <li key={x}>· {x}</li>)}</ul>}
                </div>
                <div className="space-y-1.5">
                  {FACTORS.map(([k, t]) => (
                    <div key={k} className="grid grid-cols-[9.5rem_1fr_2.5rem] items-center gap-2 text-xs">
                      <span className="text-muted">{t}</span>
                      <span className="h-1.5 overflow-hidden rounded-full bg-sunk"><span className="block h-full rounded-full bg-accent" style={{ width: `${top.score[k] * 100}%` }} /></span>
                      <span className="text-right tabular-nums">{top.score[k].toFixed(2)}</span>
                    </div>
                  ))}
                  <p className="pt-1 text-xs"><span className="text-muted">Score</span> <span className="font-bold">{top.score.S.toFixed(2)}</span></p>
                </div>
              </div>
            )}
          </Panel>
        )}
        {step === "AI" && (
          <Panel title="AI explains, never invents" text="The language model only words the explanation from the facts above. Its output is checked against them before it is shown; if it fails, the verified text appears instead.">
            <div className="space-y-3">
              {!top ? <p className="text-sm text-muted">No top card at this ball.</p> : (
                <blockquote className="border-l-2 border-accent pl-3 text-sm leading-relaxed">{topAi?.explanation ?? top.takeaway ?? top.explanation ?? firstSentence(top.headline)}</blockquote>
              )}
              <p className="flex flex-wrap gap-x-4 gap-y-1 text-xs text-muted">
                {top && <span className="font-semibold text-fg">{topAi?.explanation ? SOURCE[topAi.source] ?? topAi.source : "Verified text (no AI explanation for this card yet)"}</span>}
                {ai && <span>{ai.configured && !ai.mock ? `${ai.provider[0].toUpperCase()}${ai.provider.slice(1)} · ${ai.model}` : "AI not configured"}</span>}
                {ai && <span>{ai.calls} written · {ai.cache_hits} reused · {ai.failures} fell back to verified text</span>}
              </p>
            </div>
          </Panel>
        )}
      </div>

      <details className="group rounded-2xl bg-panel">
        <summary className="cursor-pointer list-none p-4 text-sm font-semibold text-muted hover:text-fg">
          <ChevronRight size={14} className="mr-1 inline transition-transform group-open:rotate-90" aria-hidden />Technical detail: every insight, ranking scores and comparison populations
        </summary>
        <div className="space-y-5 border-t border-line p-4">
          {intel.error && <ErrorNote message={intel.error} />}
          <section className="space-y-2" aria-label="Ranking">
            <h3 className="text-sm font-semibold">Ranking for {prefs?.label ?? "this fan"}</h3>
            {!f ? <Skeleton lines={3} /> : (
              <div className="overflow-x-auto">
                <table className="w-full min-w-[520px] text-left text-[11px]">
                  <thead className="text-muted"><tr><th className="py-1">Insight</th><th>Place</th><th title="Relevance to this fan">U</th><th title="Match significance">M</th><th title="Context">C</th><th title="Evidence quality">E</th><th title="Novelty">N</th><th>Score S</th></tr></thead>
                  <tbody>
                    {[f.primary, ...f.supporting].filter((c) => c !== null).map((c, k) => (
                      <tr key={c.id} className="border-t border-line">
                        <td className="max-w-[260px] truncate py-1" title={c.headline}>{c.headline}</td><td>{k === 0 ? "top" : "supporting"}</td>
                        {(["U", "M", "C", "E", "N", "S"] as const).map((x) => <td key={x} className={x === "S" ? "font-medium text-fg" : "text-muted"}>{c.score[x].toFixed(2)}</td>)}
                      </tr>
                    ))}
                    {f.background.map((b) => <tr key={b.id} className="border-t border-line text-muted"><td className="max-w-[260px] truncate py-1" title={b.headline}>{b.headline}</td><td>background</td><td colSpan={5} /><td>{b.score.toFixed(2)}</td></tr>)}
                  </tbody>
                </table>
                <p className="mt-1 text-[10px] text-muted">Weights: {Object.entries(f.weights).map(([k, v]) => `${k} ${v}`).join(" · ")} · policy {f.feed_policy_version}. Similar insights are grouped and only the best of each group competes.</p>
              </div>
            )}
          </section>
          <section className="space-y-2" aria-label="Active insights">
            <h3 className="text-sm font-semibold">Every active insight at this ball</h3>
            {!i ? <Skeleton lines={4} /> : <>
              <p className="text-[11px] text-muted">{i.stats.evidence_queries} evidence queries · {i.cached ? "reused (cached)" : `${i.stats.generation_ms} ms`} · build {i.dataset_version}</p>
              <ul className="space-y-1.5">{i.candidates.map((c) => <Candidate key={c.id} c={c} />)}</ul>
            </>}
          </section>
          <section className="space-y-2" aria-label="Comparison populations">
            <h3 className="text-sm font-semibold">Comparison populations</h3>
            <p className="text-xs text-muted">Each question is tried from the most specific comparison to broader ones; the first with enough data is used, and broadening is disclosed.</p>
            <EvidenceExplorer matchId={matchId} position={position} />
          </section>
        </div>
      </details>
    </div>
  );
}

function Panel({ title, text, children }: { title: string; text: string; children: React.ReactNode }) {
  return (
    <div className="grid gap-6 md:grid-cols-[minmax(0,0.8fr)_minmax(0,1.2fr)]">
      <div className="space-y-2">
        <h3 className="display text-[1.9rem]">{title}</h3>
        <p className="text-sm leading-relaxed text-muted">{text}</p>
      </div>
      <div className="self-center">{children}</div>
    </div>
  );
}
