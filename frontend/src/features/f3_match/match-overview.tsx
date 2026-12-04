"use client";

// F3 match presentation (M7–M8). Facts come from the replay state at the shared cursor (identical for every persona);
// the persona's feed adds only its own phase label. Entry points:
//   MatchOverview          compact live overview at the top of For You: score, overs, rates, chase need, partnership,
//                          crease, bowler, ball strip, runs-per-over chart
//   Scorecard              full batting and bowling cards, fall of wickets and phase splits (Matches tab)
//   ConventionalScoreboard what a conventional score app shows, for the Traditional vs Intelligent comparison
// Overs come from legal balls, so extras never advance the ball count; staged player confirmations are not deliveries.

import type { FeedResponse, InningsView, ReplayState } from "@/lib/api";
import { ballLabel, ballMark, fixed } from "@/shared/cricket";
import { Kind, TeamBadge } from "@/shared/ui";
import { useWorkspace } from "@/showcase/store";

const STATUS: Record<ReplayState["status"], string> = {
  pre_match: "Before the first ball", in_progress: "In play", innings_break: "Innings break",
  awaiting_result: "Awaiting result", complete: "Result",
};
const TONE = { wicket: "bg-danger/80 text-white", boundary: "bg-accent/80 text-bg", extra: "bg-warn/25 text-warn", dot: "bg-white/5 text-muted", run: "bg-white/10" };

function Stat({ label, value, kind = "live" }: { label: string; value: string | number; kind?: string }) {
  return (
    <div className="min-w-0">
      <p className="flex items-center gap-1 text-[10px] text-muted">{label}<Kind kind={kind} /></p>
      <p className="truncate text-sm font-medium">{value}</p>
    </div>
  );
}

function BallStrip({ inn, limit = 8 }: { inn: InningsView; limit?: number }) {
  const balls = inn.recent.slice(-limit);
  if (!balls.length) return null;
  return (
    <ol className="flex flex-wrap gap-1" aria-label="Recent deliveries">
      {balls.map((d) => {
        const m = ballMark(d);
        return (
          <li key={`${d.over}.${d.ball_in_over}`} title={`${ballLabel(d)}: ${d.label}`} className="flex flex-col items-center gap-0.5">
            <span className={`flex h-7 min-w-7 items-center justify-center rounded-full px-1 text-[11px] font-semibold ${TONE[m.tone]}`}>{m.text}</span>
            <span className="text-[9px] text-muted">{ballLabel(d)}</span>
          </li>
        );
      })}
    </ol>
  );
}

/** Runs per completed or current over, wicket overs marked (a real per-over record, not a projection). */
export function Manhattan({ inn, height = 56 }: { inn: InningsView; height?: number }) {
  const rows = inn.overs_summary;
  if (rows.length < 2) return null;
  const max = Math.max(...rows.map((o) => o.runs), 12);
  return (
    <figure aria-label={`Runs per over, innings ${inn.number}`}>
      <div className="flex items-end gap-px" style={{ height }}>
        {rows.map((o) => (
          <div key={o.over} className="flex flex-1 flex-col items-center justify-end" title={`Over ${o.over}: ${o.runs} runs, ${o.wickets} wickets (${o.bowler.name})`}>
            {o.wickets > 0 && <span className="mb-0.5 h-1.5 w-1.5 rounded-full bg-danger" aria-hidden />}
            <div className={`w-full rounded-t-sm ${o.legal_balls < 6 ? "bg-accent/30" : "bg-accent/70"}`} style={{ height: Math.max(2, Math.round((o.runs / max) * (height - 8))) }} />
          </div>
        ))}
      </div>
      <figcaption className="mt-1 flex justify-between text-[9px] text-muted"><span>Over 1</span><span>Runs per over · red dot: wicket</span><span>{rows.at(-1)?.over}</span></figcaption>
    </figure>
  );
}

function ChaseBar({ inn }: { inn: InningsView }) {
  if (inn.target_runs === null) return null;
  const done = Math.min(100, (inn.runs / inn.target_runs) * 100);
  const used = Math.min(100, ((inn.max_legal_balls - inn.balls_remaining) / inn.max_legal_balls) * 100);
  return (
    <div className="space-y-1" aria-label="Chase progress">
      <div className="relative h-1.5 rounded bg-white/5"><div className="absolute inset-y-0 left-0 rounded bg-accent" style={{ width: `${done}%` }} /></div>
      <div className="relative h-1.5 rounded bg-white/5"><div className="absolute inset-y-0 left-0 rounded bg-white/30" style={{ width: `${used}%` }} /></div>
      <p className="flex justify-between text-[10px] text-muted"><span>Runs {inn.runs} of {inn.target_runs}</span><span>Balls used {inn.max_legal_balls - inn.balls_remaining} of {inn.max_legal_balls}</span></p>
    </div>
  );
}

function ScoreLine({ inn, current }: { inn: InningsView; current: boolean }) {
  return (
    <div className={`flex items-center gap-2 ${current ? "" : "text-muted"}`}>
      <TeamBadge id={inn.batting_team.team_id} name={inn.batting_team.name} size={current ? "md" : "sm"} />
      <span className={`flex-1 truncate ${current ? "font-medium" : "text-xs"}`}>{inn.batting_team.name}</span>
      <span className={current ? "text-2xl font-semibold" : "text-sm"}>{inn.runs}/{inn.wickets}</span>
      <span className="w-14 text-right text-xs text-muted">({inn.overs} ov)</span>
    </div>
  );
}

export function MatchOverview({ feed, compact = false }: { feed: FeedResponse; compact?: boolean }) {
  const replay = useWorkspace((s) => s.replay);
  const s = replay && replay.match_id === feed.match_id ? replay : null;
  if (!s) return null;
  const cur = s.innings.at(-1) ?? null;
  const live = cur && !cur.closed ? cur : null;
  return (
    <section className="card space-y-3 p-3" aria-label="Match overview">
      <p className="flex items-center justify-between text-[10px] text-muted">
        <span>{STATUS[s.status]}{live?.phase ? ` · innings ${live.number} · ${live.phase.label}` : ""}</span>
        <span>Match Replay</span>
      </p>
      {s.innings.length === 0 && <div className="flex items-center gap-2">{s.teams.map((t) => <TeamBadge key={t.team_id} id={t.team_id} name={t.name} size="md" />)}<span className="text-sm">{s.teams.map((t) => t.name).join(" v ")}</span></div>}
      {s.innings.map((i) => <ScoreLine key={i.number} inn={i} current={i === cur} />)}
      {s.result && <p className="rounded-lg bg-accent/10 px-2 py-1.5 text-sm font-medium text-accent">{s.result.text}</p>}
      {s.status === "pre_match" && s.toss.team && <p className="text-xs text-muted">{s.toss.team.name} won the toss and chose to {s.toss.decision}.</p>}
      {live && (
        <>
          <div className="grid grid-cols-3 gap-2">
            <Stat label="Run rate" value={fixed(live.current_run_rate)} kind="derived" />
            {live.target_runs !== null
              ? <><Stat label="Need" value={`${live.runs_required} off ${live.balls_remaining}`} /><Stat label="Req. rate" value={fixed(live.required_run_rate)} kind="derived" /></>
              : <><Stat label="Wickets in hand" value={live.wickets_remaining} /><Stat label="Balls left" value={live.balls_remaining} /></>}
          </div>
          {live.target_runs !== null && <ChaseBar inn={live} />}
          {!compact && (
            <div className="grid gap-1 text-xs sm:grid-cols-2">
              <p><span className="text-muted">Batting: </span>{live.batting.filter((b) => b.status === "batting").map((b) => `${b.player.name}${b.player.player_id === live.striker?.player_id ? "*" : ""} ${b.runs} (${b.balls})`).join(" · ") || "—"}</p>
              <p><span className="text-muted">Bowling: </span>{live.bowler ? (() => { const w = live.bowling.find((x) => x.player.player_id === live.bowler?.player_id); return w ? `${w.player.name} ${w.wickets}/${w.runs} (${w.overs})` : live.bowler.name; })() : "to be confirmed"}</p>
              {live.partnership && <p className="sm:col-span-2"><span className="text-muted">Partnership: </span>{live.partnership.runs} off {live.partnership.legal_balls} balls for wicket {live.partnership.for_wicket}</p>}
            </div>
          )}
          <BallStrip inn={live} limit={compact ? 6 : 8} />
          {!compact && <Manhattan inn={live} />}
        </>
      )}
    </section>
  );
}

function InningsCard({ inn }: { inn: InningsView }) {
  return (
    <div className="space-y-2">
      <ScoreLine inn={inn} current />
      <div className="overflow-x-auto">
        <table className="w-full min-w-[320px] text-xs">
          <thead className="text-left text-[10px] text-muted"><tr><th className="py-1">Batter</th><th className="text-right">R</th><th className="text-right">B</th><th className="text-right">4s</th><th className="text-right">6s</th><th className="text-right">SR</th></tr></thead>
          <tbody>
            {inn.batting.map((b) => (
              <tr key={b.player.player_id} className="border-t border-line align-top">
                <td className="py-1">{b.player.name}{b.player.player_id === inn.striker?.player_id ? "*" : ""}<span className="block text-[10px] text-muted">{b.dismissal ? b.dismissal.text : b.status === "retired_not_out" ? "retired not out" : "not out"}</span></td>
                <td className="text-right font-medium">{b.runs}</td><td className="text-right">{b.balls}</td><td className="text-right">{b.fours}</td><td className="text-right">{b.sixes}</td><td className="text-right">{fixed(b.strike_rate, 1)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <p className="text-[10px] text-muted">Extras {inn.extras.total} (wides {inn.extras.wides}, no-balls {inn.extras.noballs}, byes {inn.extras.byes}, leg byes {inn.extras.legbyes})</p>
      <div className="overflow-x-auto">
        <table className="w-full min-w-[320px] text-xs">
          <thead className="text-left text-[10px] text-muted"><tr><th className="py-1">Bowler</th><th className="text-right">O</th><th className="text-right">R</th><th className="text-right">W</th><th className="text-right">Econ</th><th className="text-right">Dots</th></tr></thead>
          <tbody>
            {inn.bowling.map((w) => (
              <tr key={w.player.player_id} className={`border-t border-line ${w.player.player_id === inn.bowler?.player_id && !inn.closed ? "text-accent" : ""}`}>
                <td className="py-1">{w.player.name}</td><td className="text-right">{w.overs}</td><td className="text-right">{w.runs}</td><td className="text-right font-medium">{w.wickets}</td><td className="text-right">{fixed(w.economy)}</td><td className="text-right">{w.dots}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {inn.fall_of_wickets.length > 0 && <p className="text-[10px] text-muted">Fall of wickets: {inn.fall_of_wickets.map((f) => `${f.runs}/${f.wicket} (${f.player.name}, ${f.overs})`).join(" · ")}</p>}
      {inn.phases.length > 0 && <p className="text-[10px] text-muted">Phases: {inn.phases.map((p) => `${p.label} ${p.runs}/${p.wickets}`).join(" · ")}</p>}
    </div>
  );
}

export function Scorecard({ s }: { s: ReplayState }) {
  if (!s.innings.length) return <p className="text-xs text-muted">The scorecard starts with the first ball.</p>;
  return <div className="space-y-5">{[...s.innings].reverse().map((i) => <InningsCard key={i.number} inn={i} />)}</div>;
}

/** Conventional score app view: score, figures, recent factual events, chase requirement. Nothing personalised. */
export function ConventionalScoreboard({ s }: { s: ReplayState }) {
  const cur = s.innings.at(-1);
  return (
    <div className="space-y-3 text-xs">
      {s.result && <p className="font-medium text-accent">{s.result.text}</p>}
      {cur && !cur.closed && cur.target_runs !== null && <p className="text-sm">Need {cur.runs_required} from {cur.balls_remaining} balls · RRR {fixed(cur.required_run_rate)}</p>}
      {cur && !cur.closed && <p className="text-muted">CRR {fixed(cur.current_run_rate)}{cur.partnership ? ` · Partnership ${cur.partnership.runs} (${cur.partnership.legal_balls})` : ""}</p>}
      {cur && <BallStrip inn={cur} />}
      {s.last_delivery && <p>Last ball {ballLabel(s.last_delivery)}: {s.last_delivery.bowler.name} to {s.last_delivery.batter.name}, {s.notes.filter((n) => n.type === "delivery").map((n) => n.text).join(" ") || s.last_delivery.label}</p>}
      {s.notes.some((n) => n.type !== "delivery") && <ul className="space-y-0.5">{s.notes.filter((n) => n.type !== "delivery").map((n, k) => <li key={k} className={n.type === "wicket" ? "text-danger" : ""}>{n.text}</li>)}</ul>}
      <Scorecard s={s} />
    </div>
  );
}
