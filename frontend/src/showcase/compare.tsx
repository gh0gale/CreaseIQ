"use client";

// Compact comparison for phone-sized screens (M9.4). Two full phones do not fit side by side on a phone, and switching
// between them hides the point of the comparison, so below 768 px the Two fans and Score app vs CreaseIQ views show one
// moment once and both sides together:
//   SharedMoment  the score, innings, over and current ball, once: both columns are this same moment
//   FanColumn     one fan as the real system serves them at this ball: who they follow and how they set detail and
//                 alerts, their latest alert (or why there is none), and the glance form of their pinned top insight.
//                 Everything comes from that fan's own feed request (useFeed) and insight memory; nothing is written per
//                 fan. "Open app" switches to that fan's full app (One fan view).
//   ScoreAppColumn the conventional score app at the same ball: last ball and this over, the same for everyone
// The comparison mirrors each app's attention rule: the pinned insight stays, a newer one is offered with a Show control.
// Two columns from 360 px; narrower screens stack them, keeping the "same moment" header above both.
// Entry point: MobileCompare.

import { useRef } from "react";
import { BellOff, ChevronRight, Sparkles } from "lucide-react";
import { alertTitle, eventText, shortName } from "@/shared/cricket";
import { teamStyle } from "@/shared/brand";
import { TeamBadge } from "@/shared/ui";
import { historyKey, usePersonas } from "@/features/f1_tracking/personas";
import { showNewInsight, useFeed, usePinnedInsight } from "@/features/f5_feed/for-you";
import { glance } from "@/features/f5_feed/glance";
import { BallStrip } from "@/features/f3_match/match-overview";
import { FanAvatar } from "./fans";
import { TourSpot } from "./phone";
import { useWorkspace } from "./store";

const ALERTS: Record<string, string> = { silent: "Silent", minimal: "Minimal alerts", balanced: "Balanced alerts", detailed: "Detailed alerts" };

function SharedMoment() {
  const replay = useWorkspace((s) => s.replay);
  const matchId = useWorkspace((s) => s.matchId);
  const s = replay?.match_id === matchId ? replay : null;
  if (!s) return <div className="h-20 animate-pulse rounded-2xl bg-panel" aria-hidden />;
  const inn = s.innings.at(-1) ?? null;
  const live = inn && !inn.closed ? inn : null;
  return (
    <section className="surface-glow space-y-1.5 rounded-2xl p-3 text-white" aria-label="This moment, shared by both">
      <p className="tag text-[11px] text-white/70">Same match · same ball for both</p>
      {inn ? (
        <div className="flex items-center gap-2">
          <TeamBadge id={inn.batting_team.team_id} name={inn.batting_team.name} size="md" />
          <span className="font-display text-[1.9rem] font-extrabold italic leading-none">{inn.runs}/{inn.wickets}</span>
          <span className="text-[12px] text-white/70">{inn.overs} ov · innings {inn.number}{live?.phase ? ` · ${live.phase.label}` : ""}</span>
        </div>
      ) : <p className="text-sm font-semibold">{s.teams.map((t) => teamStyle(t.team_id).abbr).join(" v ")} · before the first ball</p>}
      {live?.target_runs ? <p className="text-[12px] font-semibold text-accent-2">Need {live.runs_required} off {live.balls_remaining} balls</p> : null}
      {s.result && <p className="text-[12px] font-semibold">{s.result.text}</p>}
      <p className="text-[11px] text-white/60">{eventText(s)}</p>
    </section>
  );
}

function FanColumn({ personaId, other }: { personaId: string; other: string }) {
  const matchId = useWorkspace((s) => s.matchId);
  const position = useWorkspace((s) => s.position);
  const p = usePersonas((s) => s.personas[personaId]);
  const names = usePersonas((s) => s.names);
  const h = usePersonas((s) => s.history[historyKey(personaId, matchId)]);
  const { feed } = useFeed(personaId, matchId, position);
  const card = usePinnedInsight(personaId, matchId);
  if (!p) return null;
  const follows = [...p.players.map((x) => shortName(names[x] ?? x)), ...p.teams.map((x) => names[x] ?? teamStyle(x).abbr)];
  const away = h?.awayFrom !== null && h?.awayFrom !== undefined && !h.returning;
  const latest = h?.tray[0] ?? null;
  const g = card ? glance(card) : null;
  // The fan's own "New insight" control: a newer top insight is offered, never swapped in (the app's attention rule).
  const newer = feed?.primary && card && feed.primary.dedupe_key.split("#")[0] !== card.dedupe_key.split("#")[0] ? glance(feed.primary) : null;
  const open = () => { const ws = useWorkspace.getState(); ws.setGuide(null); ws.setPersonas(personaId, other); ws.setMode("single"); };
  return (
    <article className="flex min-w-0 flex-col gap-2 rounded-2xl bg-panel p-2.5" aria-label={`${p.label} at this moment`} data-feed-position={feed?.position}>
      <header className="flex items-center gap-2">
        <FanAvatar id={personaId} label={p.label} size="sm" />
        <span className="min-w-0"><span className="block truncate text-[14px] font-bold leading-tight">{p.label}</span>
          <span className="block truncate text-[11px] text-muted">{follows.length ? follows.join(", ") : "No favourites"}</span></span>
      </header>
      <p className="text-[11px] text-muted"><span className="capitalize">{p.depth}</span> detail · {ALERTS[p.alerts] ?? p.alerts}</p>
      <div className="min-h-[3.25rem] rounded-xl bg-sunk px-2 py-1.5" aria-label="Latest alert">
        <p className="text-[11px] font-semibold uppercase tracking-wide text-muted">Alerts · {h?.tray.length ?? 0}</p>
        {away ? <p className="text-[12px] text-muted">Phone down. Alerts wait for the catch-up.</p>
          : p.alerts === "silent" ? <p className="flex items-center gap-1 text-[12px] text-muted"><BellOff size={12} aria-hidden />No interruptions</p>
          : latest ? <p className="text-[12px] font-medium leading-snug">{alertTitle(latest.title)}</p>
          : <p className="text-[12px] text-muted">None yet: nothing has met {p.label}&apos;s alert level</p>}
      </div>
      <div className="min-h-[6.5rem] flex-1" aria-label="Top insight">
        <p className="flex items-center gap-1 text-[11px] font-semibold uppercase tracking-wide text-accent"><Sparkles size={11} aria-hidden />Top insight</p>
        {g ? (
          <div key={card?.id} className="arrive space-y-1 rounded-lg" data-tour="insight" data-ref={card ? `${card.id} ${card.dedupe_key}` : undefined}>
            <p className="text-[14px] font-bold leading-tight">{g.title}</p>
            <p className="text-[12.5px] leading-snug">{g.take}</p>
            {card?.reasons[0] && <p className="text-[11.5px] leading-snug text-muted"><span className="font-semibold text-fg/80">Why for {p.label}: </span>{card.reasons[0]}</p>}
          </div>
        ) : <p className="text-[12px] text-muted">{feed ? "Nothing stands out right now" : "Loading…"}</p>}
        {newer && !away && <button className="mt-1.5 min-h-10 w-full rounded-lg bg-fg px-2 py-1 text-left text-[11px] font-semibold text-bg" onClick={() => showNewInsight(personaId, matchId)}>
          New insight: {newer.title} · Show</button>}
      </div>
      <button data-tour="open-app" className="btn btn-sm min-h-11 w-full" onClick={open}>Open {p.label}&apos;s app<ChevronRight size={13} aria-hidden /></button>
    </article>
  );
}

function ScoreAppColumn() {
  const replay = useWorkspace((s) => s.replay);
  const matchId = useWorkspace((s) => s.matchId);
  const s = replay?.match_id === matchId ? replay : null;
  const inn = s?.innings.at(-1) ?? null;
  const live = inn && !inn.closed ? inn : null;
  const batters = live ? live.batting.filter((b) => b.status === "batting") : [];
  return (
    <article className="flex min-w-0 flex-col gap-2 rounded-2xl bg-panel p-2.5" aria-label="A conventional score app at this moment">
      <header><span className="block text-[14px] font-bold leading-tight">Score app</span><span className="block text-[11px] text-muted">The same for every fan</span></header>
      <div className="space-y-1 rounded-xl bg-sunk px-2 py-1.5 text-[12px]">
        {batters.map((b) => <p key={b.player.player_id} className="flex justify-between gap-1"><span className="truncate">{shortName(b.player.name)}</span><span className="font-semibold">{b.runs} ({b.balls})</span></p>)}
        {live?.bowler && <p className="truncate text-muted">{shortName(live.bowler.name)} bowling</p>}
        {!live && <p className="text-muted">{s?.result?.text ?? "Waiting for the next innings"}</p>}
      </div>
      {live && <div><p className="mb-1 text-[10px] font-semibold uppercase tracking-wide text-muted">This over</p><BallStrip inn={live} light /></div>}
      <p className="mt-auto text-[11px] text-muted">Score and ball by ball. No alerts chosen for you, no history, no explanation.</p>
    </article>
  );
}

/** Below 360 px the columns stack; this one line keeps the two sides in view as a pair. */
function PairLine({ a, b }: { a: string; b: string }) {
  const label = usePersonas((s) => s.personas);
  const matchId = useWorkspace((s) => s.matchId);
  const hist = usePersonas((s) => s.history);
  const name = (id: string) => (id === "score-app" ? "Score app" : label[id]?.label ?? id);
  const alerts = (id: string) => (id === "score-app" ? "no alerts" : `${hist[historyKey(id, matchId)]?.tray.length ?? 0} alerts`);
  return <p className="hidden rounded-xl bg-panel px-3 py-2 text-[12px] font-semibold max-[359px]:block">{name(a)} · {alerts(a)} <span className="text-muted">vs</span> {name(b)} · {alerts(b)}</p>;
}

export default function MobileCompare({ mode }: { mode: "compare" | "traditional" }) {
  const active = useWorkspace((s) => s.active);
  const compare = useWorkspace((s) => s.compare);
  const box = useRef<HTMLDivElement>(null);
  return (
    <div ref={box} className="relative space-y-2" data-app-scroll>
      <SharedMoment />
      <PairLine a={mode === "compare" ? active : "score-app"} b={mode === "compare" ? compare : active} />
      <div className="grid grid-cols-2 gap-2 max-[359px]:grid-cols-1">
        {mode === "compare"
          ? <><FanColumn personaId={active} other={compare} /><FanColumn personaId={compare} other={active} /></>
          : <><ScoreAppColumn /><FanColumn personaId={active} other={compare} /></>}
      </div>
      <TourSpot screen={box} />
    </div>
  );
}
