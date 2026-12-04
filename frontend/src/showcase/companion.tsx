"use client";

// The fan-facing companion (M7–M8): what a fan would use, shown inside the evaluator workspace and full screen on
// mobile. One component serves the single view, Same Match Different Fans and Traditional vs Intelligent, so every
// demonstration runs the same F1–F6 functionality. Navigation follows how fans use it: For You, Matches, Watchlist,
// Profile; notifications from the bell; catch-up appears in For You on return.
// The persona's feed is requested here (useFeed) so notifications keep arriving whichever tab is open; AI explanations
// are requested only by the visible For You tab, and never while the persona is away.

import { useState } from "react";
import { Compass, ListOrdered, Moon, Radio, User, Eye } from "lucide-react";
import { BRAND } from "@/shared/brand";
import { Empty, ErrorNote, Wordmark } from "@/shared/ui";
import { ForYou, useFeed } from "@/features/f5_feed/for-you";
import { NotificationBell } from "@/features/f2_events/notifications";
import { historyKey, usePersonas } from "@/features/f1_tracking/personas";
import Watchlist from "@/features/f1_tracking/watchlist";
import Profile from "@/features/f1_tracking/profile";
import { Scorecard } from "@/features/f3_match/match-overview";
import { Browse, Featured, Recommended } from "./catalogue";
import { useWorkspace } from "./store";

type Tab = "foryou" | "matches" | "watchlist" | "profile";
const TABS: { id: Tab; label: string; icon: typeof Radio }[] = [
  { id: "foryou", label: "For You", icon: Radio }, { id: "matches", label: "Matches", icon: ListOrdered },
  { id: "watchlist", label: "Watchlist", icon: Eye }, { id: "profile", label: "Profile", icon: User },
];

function Matches({ personaId }: { personaId: string }) {
  const matchId = useWorkspace((s) => s.matchId);
  const replay = useWorkspace((s) => s.replay);
  const prefs = usePersonas((s) => s.personas[personaId]);
  const [browse, setBrowse] = useState(false);
  const pick = (id: string) => useWorkspace.getState().setMatch(id);
  const s = replay?.match_id === matchId ? replay : null;
  return (
    <div className="space-y-5">
      <section className="space-y-2" aria-label="Current match scorecard">
        <p className="label">Scorecard</p>
        {s ? <Scorecard s={s} /> : <Empty>Loading the scorecard…</Empty>}
      </section>
      {prefs && <section className="space-y-2"><p className="label">Recommended for you</p><Recommended prefs={prefs} onPick={pick} current={matchId} /></section>}
      <section className="space-y-2"><p className="label">Featured replays</p><Featured onPick={pick} current={matchId} /></section>
      <section className="space-y-2">
        {browse ? <><p className="label">All replays</p><Browse onPick={pick} current={matchId} /></>
          : <button className="btn w-full" onClick={() => setBrowse(true)}><Compass size={14} aria-hidden />Browse all replays</button>}
      </section>
    </div>
  );
}

export default function Companion({ personaId, compact = false, framed = true }: { personaId: string; compact?: boolean; framed?: boolean }) {
  const matchId = useWorkspace((s) => s.matchId);
  const position = useWorkspace((s) => s.position);
  const replay = useWorkspace((s) => s.replay);
  const prefs = usePersonas((s) => s.personas[personaId]);
  const hist = usePersonas((s) => s.history[historyKey(personaId, matchId)]);
  const [tab, setTab] = useState<Tab>("foryou");
  const { feed, error } = useFeed(personaId, matchId, position);
  const away = hist?.awayFrom !== null && hist?.awayFrom !== undefined && !hist.returning;
  const latest = hist?.unread ? hist.tray[0] : null;
  if (!prefs) return <Empty>This profile no longer exists. Choose another persona.</Empty>;
  const teams = replay?.match_id === matchId ? replay.teams : [];
  return (
    <section aria-label={`${prefs.label}'s companion`}
      className={`flex h-full min-h-0 flex-col overflow-hidden bg-bg ${framed ? "border-white/10 lg:rounded-[1.75rem] lg:border lg:shadow-2xl lg:shadow-black/40" : ""}`}>
      <header className="flex items-center gap-2 border-b border-line px-4 py-2.5">
        <span className="hidden lg:block"><Wordmark size="sm" /></span>
        <span className="min-w-0 flex-1 truncate text-right text-[11px] text-muted">
          <span className="font-medium text-fg">{prefs.label}</span>{teams.length ? ` · ${teams.map((t) => t.name).join(" v ")}` : ""}
        </span>
        <NotificationBell personaId={personaId} matchId={matchId} />
      </header>
      <p className="flex items-center justify-between bg-white/[0.02] px-4 py-1 text-[10px] text-muted">
        <span className="inline-flex items-center gap-1"><span className="h-1.5 w-1.5 rounded-full bg-accent" aria-hidden />Match Replay{replay?.match_id === matchId ? ` · ${replay.competition_id.toUpperCase()}` : ""}</span>
        <span>Recorded match, replayed ball by ball</span>
      </p>
      {latest && !away && tab === "foryou" && (
        <p className="arrive border-b border-line bg-accent/[0.06] px-4 py-1.5 text-xs" role="status"><span className="font-medium text-accent">New alert</span> · {latest.title}</p>
      )}
      <div className="min-h-0 flex-1 overflow-y-auto overflow-x-hidden px-3 py-3 sm:px-4">
        {error && <ErrorNote message={error} />}
        {away ? (
          <div className="flex flex-col items-center gap-2 py-16 text-center">
            <Moon className="text-muted" size={28} aria-hidden />
            <p className="text-sm font-medium">{prefs.label} has stepped away</p>
            <p className="max-w-xs text-xs text-muted">The match keeps going. Alerts are collected quietly, and coming back opens a personal catch-up.</p>
          </div>
        ) : tab === "foryou" ? <ForYou personaId={personaId} matchId={matchId} position={position} feed={feed} compact={compact} />
          : tab === "matches" ? <Matches personaId={personaId} />
          : tab === "watchlist" ? <Watchlist personaId={personaId} matchId={matchId} position={position} feed={feed} />
          : <Profile personaId={personaId} />}
      </div>
      <nav className="grid grid-cols-4 border-t border-line" aria-label={`${BRAND.name} navigation`}>
        {TABS.map((t) => (
          <button key={t.id} onClick={() => setTab(t.id)} aria-current={tab === t.id ? "page" : undefined}
            className={`flex min-h-12 flex-col items-center justify-center gap-0.5 text-[10px] ${tab === t.id ? "text-accent" : "text-muted hover:text-fg"}`}>
            <t.icon size={17} aria-hidden />{t.label}
          </button>
        ))}
      </nav>
    </section>
  );
}
