"use client";

// Simulated live stream (M7–M8-R2): an integration concept running on the match replay, not live video. Shows where CreaseIQ is meant to live in a real product: on top of the live
// match broadcast, not only in a score screen. The showcase has no video (out of scope), so the broadcast picture is a
// drawn ground: outfield, 30-yard circle, pitch and an illustrative field (fielder positions are a standard drawing, not
// data). Everything else is real and live at the replay cursor: the broadcast score bar from the same replay state the
// phone shows, the fan's alert banner and the fan's top insight (useFeed). Entry point: StreamView.

import { Sparkles } from "lucide-react";
import type { InningsView, ReplayState } from "@/lib/api";
import { teamStyle } from "@/shared/brand";
import { Kind } from "@/shared/ui";
import { cardSummary, useFeed } from "@/features/f5_feed/for-you";
import { NotificationBanner } from "@/features/f2_events/notifications";
import { usePersonas } from "@/features/f1_tracking/personas";
import { BallStrip } from "@/features/f3_match/match-overview";
import { useWorkspace } from "./store";

const surname = (name: string) => name.split(" ").at(-1)?.toUpperCase() ?? name.toUpperCase();

// Illustrative field for a right-hander, in ground coordinates (0–100 across, 0–100 down; the pitch runs vertically
// through the centre, the bowler's end at the bottom). A drawing, not the recorded field.
const FIELD = [[50, 21], [57, 19], [62, 22], [76, 34], [83, 55], [70, 76], [58, 86], [30, 70], [20, 45], [33, 22], [44, 84]];

function Ground({ bat, bowl }: { bat: string; bowl: string }) {
  return (
    <svg viewBox="0 0 100 100" preserveAspectRatio="none" className="absolute inset-x-[-12%] bottom-[-6%] top-[14%] h-[92%] w-[124%] [transform:perspective(700px)_rotateX(38deg)]" aria-hidden>
      <defs>
        <pattern id="mow" width="10" height="100" patternUnits="userSpaceOnUse"><rect width="5" height="100" fill="#2e7d46" /><rect x="5" width="5" height="100" fill="#287140" /></pattern>
      </defs>
      <ellipse cx="50" cy="50" rx="49" ry="49" fill="url(#mow)" />
      <ellipse cx="50" cy="50" rx="47" ry="47" fill="none" stroke="#f4f4f4" strokeWidth="0.5" />
      <ellipse cx="50" cy="52" rx="26" ry="30" fill="none" stroke="#ffffff" strokeOpacity="0.5" strokeWidth="0.3" strokeDasharray="1.2 1.2" />
      <rect x="47.6" y="36" width="4.8" height="30" fill="#d6c08d" />
      <line x1="47" x2="53" y1="39" y2="39" stroke="#fff" strokeWidth="0.25" /><line x1="47" x2="53" y1="63" y2="63" stroke="#fff" strokeWidth="0.25" />
      {FIELD.map(([x, y]) => <circle key={`${x}-${y}`} cx={x} cy={y} r="1.1" fill={bowl} stroke="#fff" strokeWidth="0.25" />)}
      <circle cx="50" cy="66.5" r="1.1" fill={bowl} stroke="#fff" strokeWidth="0.25" />
      <circle cx="49" cy="37.5" r="1.1" fill={bat} stroke="#fff" strokeWidth="0.25" /><circle cx="51.5" cy="62" r="1.1" fill={bat} stroke="#fff" strokeWidth="0.25" />
    </svg>
  );
}

/** Broadcast-style score bar: batting side and score, the two batters, the match context, the bowler and this over. */
function ScoreBar({ s, inn }: { s: ReplayState; inn: InningsView | null }) {
  // Before the first ball the bar shows the two teams in fixture order.
  const batRef = inn?.batting_team ?? s.teams[0], bowlRef = inn?.bowling_team ?? s.teams[1];
  const bat = batRef ? teamStyle(batRef.team_id) : null;
  const bowl = bowlRef ? teamStyle(bowlRef.team_id) : null;
  const live = inn && !inn.closed ? inn : null;
  const batters = live ? live.batting.filter((b) => b.status === "batting") : [];
  const bowler = live?.bowler ? live.bowling.find((x) => x.player.player_id === live.bowler?.player_id) : null;
  const context = s.result ? s.result.text
    : live?.target_runs ? `To win ${live.runs_required} off ${live.balls_remaining}`
      : s.status === "pre_match" && s.toss.team ? `Toss: ${teamStyle(s.toss.team.team_id).abbr}, chose to ${s.toss.decision}`
        : live?.phase?.label ?? "";
  return (
    <div className="absolute inset-x-0 bottom-0 flex h-[15%] min-h-14 items-stretch overflow-hidden text-white shadow-[0_-8px_24px_rgba(0,0,0,0.5)]"
      style={{ background: `linear-gradient(90deg, ${bat?.color ?? "#1f2937"} 0%, #14161c 30%, #14161c 70%, ${bowl?.color ?? "#1f2937"} 100%)` }}>
      <div className="flex items-center gap-2 px-3">
        <span className="flex h-9 w-9 shrink-0 items-center justify-center rounded-full border-2 border-white/70 text-[11px] font-extrabold" style={{ background: bat?.color }}>{bat?.abbr ?? "—"}</span>
        <div className="leading-tight">
          <p className="font-display text-lg font-extrabold italic">{bat?.abbr ?? "—"}</p>
          {bowl && <p className="text-[11px] text-white/70">v {bowl.abbr}</p>}
        </div>
        {inn && <p className="ml-1 font-display text-3xl font-extrabold italic leading-none text-[#ffd34d]">{inn.runs}-{inn.wickets}</p>}
        {inn && <p className="text-sm font-semibold">{inn.overs}</p>}
      </div>
      <div className="hidden min-w-0 flex-1 flex-col justify-center border-l border-white/15 px-3 text-[12px] sm:flex">
        {batters.map((b) => (
          <p key={b.player.player_id} className="flex justify-between gap-3 font-semibold">
            <span className="truncate">{b.player.player_id === live?.striker?.player_id ? "▸ " : "  "}{surname(b.player.name)}</span>
            <span className="tabular-nums">{b.runs} <span className="text-[10px] font-normal text-white/70">{b.balls}</span></span>
          </p>
        ))}
      </div>
      <div className="flex min-w-0 flex-[1.1] items-center justify-center border-l border-white/15 bg-black/30 px-3 text-center">
        <p className="font-display text-[15px] font-bold uppercase italic leading-tight">{context}</p>
      </div>
      <div className="hidden min-w-0 flex-[1.3] flex-col justify-center gap-1 border-l border-white/15 px-3 text-[12px] md:flex [&_li_span]:h-5 [&_li_span]:min-w-5 [&_ol]:flex-nowrap">
        {live?.bowler && (
          <p className="flex justify-between gap-3 font-semibold"><span className="truncate">{surname(live.bowler.name)}</span>
            {bowler && <span className="tabular-nums">{bowler.wickets}-{bowler.runs} <span className="text-[10px] font-normal text-white/70">{bowler.overs}</span></span>}</p>
        )}
        {live && <BallStrip inn={live} />}
      </div>
      <div className="flex items-center px-3">
        <span className="flex h-9 w-9 items-center justify-center rounded-full border-2 border-white/70 text-[11px] font-extrabold" style={{ background: bowl?.color ?? "#1f2937" }}>{bowl?.abbr ?? ""}</span>
      </div>
    </div>
  );
}

export default function StreamView() {
  const active = useWorkspace((s) => s.active);
  const matchId = useWorkspace((s) => s.matchId);
  const position = useWorkspace((s) => s.position);
  const replay = useWorkspace((s) => s.replay);
  const label = usePersonas((s) => s.personas[active]?.label ?? active);
  const { feed } = useFeed(active, matchId, position);
  const s = replay?.match_id === matchId ? replay : null;
  const inn = s?.innings.at(-1) ?? null;
  const card = feed?.primary ?? null;
  const sum = card ? cardSummary(card, 2) : null;
  return (
    <div className="space-y-2">
      <figure className="relative aspect-video w-full overflow-hidden rounded-2xl bg-[#0b1a12] shadow-[0_40px_90px_-30px_rgba(255,90,31,0.45)]" aria-label="Simulated live stream: CreaseIQ over a match replay">
        {/* Stands and sky behind the ground. */}
        <div className="absolute inset-x-0 top-0 h-[34%] bg-[linear-gradient(180deg,#0d1424_0%,#1b2333_55%,#2a2f3a_100%)]" aria-hidden />
        <div className="absolute inset-x-0 top-[18%] h-[16%] opacity-60 [background:radial-gradient(circle,#ffffff22_1px,transparent_1.5px)_0_0/7px_7px]" aria-hidden />
        <Ground bat={inn ? teamStyle(inn.batting_team.team_id).color : "#e5e7eb"} bowl={inn ? teamStyle(inn.bowling_team.team_id).color : "#9ca3af"} />
        <span className="tag absolute right-3 top-3 rounded-full bg-black/60 px-2.5 py-1 text-[11px] text-white">Simulated stream · Match replay</span>
        <span className="absolute bottom-[calc(15%+0.5rem)] left-3 rounded bg-black/50 px-2 py-0.5 text-[10px] text-white/80">Illustrative field: not recorded positions</span>

        <div className="absolute left-3 top-3 w-[min(22rem,46%)]"><div className="relative">
          <NotificationBanner personaId={active} matchId={matchId} onOpen={() => {}} />
        </div></div>

        {card && (
          <aside className="arrive absolute right-3 top-12 w-[min(19rem,40%)] space-y-1.5 rounded-xl bg-black/75 p-2.5 text-white backdrop-blur" key={card.id} aria-label={`Insight for ${label}`}>
            <p className="flex items-center gap-1 text-[10px] font-semibold text-accent"><Sparkles size={11} aria-hidden />CreaseIQ for {label}</p>
            <p className="text-[12.5px] font-semibold leading-snug">{sum?.now}</p>
            <dl className="flex flex-wrap gap-1">
              {sum?.stats.map((f) => (
                <div key={f.label} className="rounded-md bg-white/10 px-1.5 py-0.5 text-[10.5px]"><dt className="inline text-white/70">{f.label} </dt><dd className="inline font-bold">{f.value ?? "—"}</dd> <Kind kind={f.kind} /></div>
              ))}
            </dl>
            <p className="text-[10px] text-white/60">{sum?.scope ? `${sum.scope} · ` : ""}full analysis in the app</p>
          </aside>
        )}

        {s && <ScoreBar s={s} inn={inn} />}
      </figure>
      <p className="text-[13px] leading-snug text-muted">
        <span className="font-semibold text-fg">Simulated live stream.</span> In a streaming app, CreaseIQ&apos;s alerts and top insight would sit over live video. Here the match is a replay: the score bar, alert and insight are real for {label} at this ball; the ground and fielders are an illustration, not video or recorded positions.
      </p>
    </div>
  );
}
