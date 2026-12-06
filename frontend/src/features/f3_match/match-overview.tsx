"use client";

// F3 match presentation (M7–M8, redesigned M7–M8-R). Facts come from the replay state at the shared cursor (identical
// for every persona). Entry points:
//   LiveScore              the dark score card every cricket app opens with: teams, score, overs, chase need, batters
//                          at the crease, current bowler, this over's balls; match details (rates, partnership,
//                          runs per over) on demand. Used by the CreaseIQ app and by the conventional score app.
//   MatchOverview          LiveScore for the persona's For You screen
//   Scorecard              full batting and bowling cards, fall of wickets and phase splits (Matches tab)
//   ConventionalScoreboard a fair conventional score app at the same moment (Traditional vs Intelligent)
// Overs come from legal balls, so extras never advance the ball count; staged player confirmations are not deliveries.

import { useState } from "react";
import { ChevronDown } from "lucide-react";
import type { FeedResponse, InningsView, ReplayState } from "@/lib/api";
import { teamStyle } from "@/shared/brand";
import { ballLabel, ballMark, fixed } from "@/shared/cricket";
import { TeamBadge } from "@/shared/ui";
import { useWorkspace } from "@/showcase/store";

const STATUS: Record<ReplayState["status"], string> = {
  pre_match: "Starting soon", in_progress: "Replay paused", innings_break: "Innings break",
  awaiting_result: "Awaiting result", complete: "Result",
};
const TONE = {
  wicket: "bg-[#e11d48] text-white", boundary: "bg-success text-[#07090d]", extra: "bg-amber-400/90 text-pitch",
  dot: "bg-white/10 text-white/60", run: "bg-white/20 text-white",
};

export function BallStrip({ inn, limit = 6, light = false }: { inn: InningsView; limit?: number; light?: boolean }) {
  const balls = inn.recent.slice(-limit);
  if (!balls.length) return null;
  return (
    <ol className="flex flex-wrap gap-1" aria-label="Recent deliveries">
      {balls.map((d) => {
        const m = ballMark(d);
        const tone = light && (m.tone === "dot" || m.tone === "run") ? (m.tone === "dot" ? "bg-sunk text-muted" : "bg-line text-fg") : TONE[m.tone];
        return (
          <li key={`${d.over}.${d.ball_in_over}`} title={`${ballLabel(d)}: ${d.label}`}>
            <span className={`flex h-6 min-w-6 items-center justify-center rounded-full px-1 text-[10px] font-bold ${tone}`}>{m.text}</span>
          </li>
        );
      })}
    </ol>
  );
}

/** Runs per completed or current over, wicket overs marked (a real per-over record, not a projection). */
export function Manhattan({ inn, height = 52 }: { inn: InningsView; height?: number }) {
  const rows = inn.overs_summary;
  if (rows.length < 2) return null;
  const max = Math.max(...rows.map((o) => o.runs), 12);
  return (
    <figure aria-label={`Runs per over, innings ${inn.number}`}>
      <div className="flex items-end gap-px" style={{ height }}>
        {rows.map((o) => (
          <div key={o.over} className="flex flex-1 flex-col items-center justify-end" title={`Over ${o.over}: ${o.runs} runs, ${o.wickets} wickets (${o.bowler.name})`}>
            {o.wickets > 0 && <span className="mb-0.5 h-1.5 w-1.5 rounded-full bg-danger" aria-hidden />}
            <div className={`w-full rounded-t-sm ${o.legal_balls < 6 ? "bg-accent/35" : "bg-accent/80"}`} style={{ height: Math.max(2, Math.round((o.runs / max) * (height - 8))) }} />
          </div>
        ))}
      </div>
      <figcaption className="mt-1 flex justify-between text-[9px] text-muted"><span>Over 1</span><span>Runs per over · red dot: wicket</span><span>{rows.at(-1)?.over}</span></figcaption>
    </figure>
  );
}

function Details({ inn }: { inn: InningsView }) {
  return (
    <div className="space-y-2 border-t border-line px-3 py-2.5 text-xs">
      <dl className="grid grid-cols-3 gap-2">
        <div><dt className="text-[10px] text-muted">Run rate</dt><dd className="font-semibold">{fixed(inn.current_run_rate)}</dd></div>
        {inn.target_runs !== null
          ? <div><dt className="text-[10px] text-muted">Required rate</dt><dd className="font-semibold">{fixed(inn.required_run_rate)}</dd></div>
          : <div><dt className="text-[10px] text-muted">Wickets left</dt><dd className="font-semibold">{inn.wickets_remaining}</dd></div>}
        <div><dt className="text-[10px] text-muted">Balls left</dt><dd className="font-semibold">{inn.balls_remaining}</dd></div>
      </dl>
      {inn.partnership && <p><span className="text-muted">Partnership: </span>{inn.partnership.runs} off {inn.partnership.legal_balls} balls (wicket {inn.partnership.for_wicket})</p>}
      <Manhattan inn={inn} />
    </div>
  );
}

/** Score card at the cursor. `badge` labels the card (Match Replay); details stay folded until asked for. */
/** Inside a side-by-side phone (.phone-compact, two-phone views) the card keeps only the score lines and the chase, so
 * each fan's personalised alerts and insights show without scrolling; batters, this over and match details are hidden. */
export function LiveScore({ s, badge = "Match Replay" }: { s: ReplayState; badge?: string }) {
  const [more, setMore] = useState(false);
  const cur = s.innings.at(-1) ?? null;
  const live = cur && !cur.closed ? cur : null;
  const bowler = live?.bowler ? live.bowling.find((x) => x.player.player_id === live.bowler?.player_id) : null;
  const batters = live ? live.batting.filter((b) => b.status === "batting") : [];
  // "Replay running" only while the replay actually plays; paused, breaks and the result say so.
  const playing = useWorkspace((x) => x.playing);
  const running = playing && s.status === "in_progress";
  return (
    <section className="overflow-hidden rounded-2xl bg-panel" aria-label="Score" data-tour="score">
      <div className="space-y-2.5 surface-glow p-3 text-white">
        <p className="flex items-center justify-between text-[10px] text-white/60">
          <span className="inline-flex items-center gap-1.5">
            {running && <span className="live-dot text-accent-2" aria-hidden />}
            <span className="tag text-xs text-white">{running ? "Replay running" : STATUS[s.status]}</span>
            {live?.phase && <span>· {live.phase.label}</span>}
          </span>
          <span className="rounded bg-white/10 px-1.5 py-0.5 font-medium in-[.phone-compact]:hidden">{badge} · {s.competition_id.toUpperCase()}</span>
        </p>
        {s.innings.length === 0 && (
          <div className="flex items-center gap-2">{s.teams.map((t) => <TeamBadge key={t.team_id} id={t.team_id} name={t.name} size="md" />)}
            <span className="text-sm font-medium">{s.teams.map((t) => t.name).join(" v ")}</span></div>
        )}
        {s.innings.map((i) => (
          <div key={i.number} className={i === cur ? "" : "text-white/60"}>
            {/* The full team name sits on its own line (never truncated, never under the score); hidden in compact phones,
                where the badge carries the short name. */}
            {i === cur && <p className="text-[13px] font-medium leading-tight in-[.phone-compact]:hidden">{i.batting_team.name}</p>}
            <div className="flex items-center gap-2">
              <TeamBadge id={i.batting_team.team_id} name={i.batting_team.name} size={i === cur ? "md" : "sm"} />
              {i !== cur && <span className="text-xs">{teamStyle(i.batting_team.team_id).abbr}</span>}
              <span className="flex-1" />
              <span className={i === cur ? "font-display text-[2rem] font-extrabold italic leading-none tracking-tight" : "text-sm font-semibold"}>{i.runs}/{i.wickets}</span>
              <span className="w-12 text-right text-[11px] text-white/60">{i.overs} ov</span>
            </div>
          </div>
        ))}
        {s.result && <p className="rounded-lg bg-white/10 px-2 py-1.5 text-sm font-semibold">{s.result.text}</p>}
        {s.status === "pre_match" && s.toss.team && <p className="text-xs text-white/70">{s.toss.team.name} won the toss and chose to {s.toss.decision}.</p>}
        {live?.target_runs !== null && live && <p className="text-[13px] font-semibold text-accent-2">Need {live.runs_required} off {live.balls_remaining} balls · RRR {fixed(live.required_run_rate)}</p>}
        {live && (
          <div className="grid grid-cols-[1fr_auto] items-end gap-2 border-t border-white/10 pt-2 text-[11px] in-[.phone-compact]:hidden">
            <div className="space-y-0.5">
              {batters.map((b) => (
                <p key={b.player.player_id} className="flex justify-between gap-2"><span className="truncate">{b.player.name}{b.player.player_id === live.striker?.player_id ? " *" : ""}</span>
                  <span className="font-semibold">{b.runs} <span className="font-normal text-white/60">({b.balls})</span></span></p>
              ))}
              <p className="flex justify-between gap-2 text-white/70"><span className="truncate">{live.bowler ? live.bowler.name : "Bowler to come"}</span>
                {bowler && <span>{bowler.wickets}/{bowler.runs} <span className="text-white/50">({bowler.overs})</span></span>}</p>
            </div>
          </div>
        )}
        {live && <div className="in-[.phone-compact]:hidden"><BallStrip inn={live} /></div>}
      </div>
      {live && (
        <div className="in-[.phone-compact]:hidden">
          <button className="flex w-full items-center justify-between px-3 py-1.5 text-[11px] max-sm:min-h-10 font-medium text-muted hover:text-fg" aria-expanded={more} onClick={() => setMore(!more)}>
            Match details<ChevronDown size={13} className={more ? "rotate-180" : ""} aria-hidden />
          </button>
          {more && <Details inn={live} />}
        </div>
      )}
    </section>
  );
}

export function MatchOverview({ feed }: { feed: FeedResponse }) {
  const replay = useWorkspace((s) => s.replay);
  const s = replay && replay.match_id === feed.match_id ? replay : null;
  return s ? <LiveScore s={s} /> : null;
}

function InningsCard({ inn }: { inn: InningsView }) {
  return (
    <div className="space-y-2">
      <div className="flex items-center gap-2">
        <TeamBadge id={inn.batting_team.team_id} name={inn.batting_team.name} size="md" />
        <span className="flex-1 truncate text-sm font-semibold">{inn.batting_team.name}</span>
        <span className="text-lg font-bold">{inn.runs}/{inn.wickets}</span><span className="text-xs text-muted">({inn.overs} ov)</span>
      </div>
      <div className="overflow-x-auto">
        <table className="w-full min-w-[300px] text-xs">
          <thead className="text-left text-[10px] text-muted"><tr><th className="py-1">Batter</th><th className="text-right">R</th><th className="text-right">B</th><th className="text-right">4s</th><th className="text-right">6s</th><th className="text-right">SR</th></tr></thead>
          <tbody>
            {inn.batting.map((b) => (
              <tr key={b.player.player_id} className="border-t border-line align-top">
                <td className="py-1">{b.player.name}{b.player.player_id === inn.striker?.player_id ? "*" : ""}<span className="block text-[10px] text-muted">{b.dismissal ? b.dismissal.text : b.status === "retired_not_out" ? "retired not out" : "not out"}</span></td>
                <td className="text-right font-semibold">{b.runs}</td><td className="text-right">{b.balls}</td><td className="text-right">{b.fours}</td><td className="text-right">{b.sixes}</td><td className="text-right">{fixed(b.strike_rate, 1)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <p className="text-[10px] text-muted">Extras {inn.extras.total} (wides {inn.extras.wides}, no-balls {inn.extras.noballs}, byes {inn.extras.byes}, leg byes {inn.extras.legbyes})</p>
      <div className="overflow-x-auto">
        <table className="w-full min-w-[300px] text-xs">
          <thead className="text-left text-[10px] text-muted"><tr><th className="py-1">Bowler</th><th className="text-right">O</th><th className="text-right">R</th><th className="text-right">W</th><th className="text-right">Econ</th><th className="text-right">Dots</th></tr></thead>
          <tbody>
            {inn.bowling.map((w) => (
              <tr key={w.player.player_id} className={`border-t border-line ${w.player.player_id === inn.bowler?.player_id && !inn.closed ? "font-semibold text-accent" : ""}`}>
                <td className="py-1">{w.player.name}</td><td className="text-right">{w.overs}</td><td className="text-right">{w.runs}</td><td className="text-right font-semibold">{w.wickets}</td><td className="text-right">{fixed(w.economy)}</td><td className="text-right">{w.dots}</td>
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

/** Conventional score app at the same moment: score, ball-by-ball, last-ball commentary, scorecard. Nothing personal. */
export function ConventionalScoreboard({ s }: { s: ReplayState }) {
  const cur = s.innings.at(-1);
  const notes = s.notes.filter((n) => n.type !== "delivery");
  return (
    <div className="space-y-3 text-xs">
      <LiveScore s={s} />
      {cur && (
        <section className="card space-y-2 p-3" aria-label="Ball by ball">
          <p className="label">Ball by ball</p>
          <BallStrip inn={cur} limit={12} light />
          {s.last_delivery && <p><span className="font-semibold">{ballLabel(s.last_delivery)}</span> {s.last_delivery.bowler.name} to {s.last_delivery.batter.name}, {s.notes.filter((n) => n.type === "delivery").map((n) => n.text).join(" ") || s.last_delivery.label}</p>}
          {notes.length > 0 && <ul className="space-y-0.5">{notes.map((n, k) => <li key={k} className={n.type === "wicket" ? "font-medium text-danger" : ""}>{n.text}</li>)}</ul>}
        </section>
      )}
      <section className="card p-3" aria-label="Scorecard"><p className="label mb-2">Scorecard</p><Scorecard s={s} /></section>
    </div>
  );
}
