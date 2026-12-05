"use client";

// The fan-facing app (M7–M8, redesigned M7–M8-R): exactly what a fan would use, rendered inside the phone frame (or
// full width on a phone-sized screen). One component serves the single view, Same Match Different Fans and Traditional
// vs Intelligent, so every demonstration runs the same F1–F6 functionality. Navigation follows sports apps: Home (For
// You), Matches, Following, Profile; the bell opens the notification centre; new alerts arrive as an in-app banner.
// The persona's feed is requested here (useFeed) so notifications keep arriving whichever tab is open; AI explanations
// are requested only by the visible Home tab, and never while the persona is away. Detail views open as in-app
// screens over this shell (ScreenContext), so the app never escapes its frame.

import { useState } from "react";
import { CalendarDays, Compass, House, Moon, Star, UserRound } from "lucide-react";
import type { Notification } from "@/lib/api";
import { BRAND } from "@/shared/brand";
import { Empty, ErrorNote, ScreenContext, Sheet, Wordmark } from "@/shared/ui";
import { ForYou, useFeed } from "@/features/f5_feed/for-you";
import { NotificationBanner, NotificationBell, NotificationCentre } from "@/features/f2_events/notifications";
import { historyKey, usePersonas } from "@/features/f1_tracking/personas";
import Watchlist from "@/features/f1_tracking/watchlist";
import Profile from "@/features/f1_tracking/profile";
import { Scorecard } from "@/features/f3_match/match-overview";
import { Browse, Featured, Recommended } from "./catalogue";
import { FanAvatar } from "./fans";
import { useWorkspace } from "./store";

type Tab = "home" | "matches" | "following" | "profile";
const TABS: { id: Tab; label: string; icon: typeof House }[] = [
  { id: "home", label: "Home", icon: House }, { id: "matches", label: "Matches", icon: CalendarDays },
  { id: "following", label: "Following", icon: Star }, { id: "profile", label: "Profile", icon: UserRound },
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
      <section className="space-y-2 rounded-2xl bg-panel p-3" aria-label="Current match scorecard">
        <p className="label">Scorecard</p>
        {s ? <Scorecard s={s} /> : <Empty>Loading the scorecard…</Empty>}
      </section>
      {prefs && <section className="space-y-2"><p className="label px-1">Recommended for you</p><Recommended prefs={prefs} onPick={pick} current={matchId} /></section>}
      <section className="space-y-2"><p className="label px-1">Featured replays</p><Featured onPick={pick} current={matchId} /></section>
      <section className="space-y-2">
        {browse ? <><p className="label px-1">All replays</p><Browse onPick={pick} current={matchId} /></>
          : <button className="btn w-full" onClick={() => setBrowse(true)}><Compass size={14} aria-hidden />Browse all replays</button>}
      </section>
    </div>
  );
}

export default function Companion({ personaId }: { personaId: string }) {
  const matchId = useWorkspace((s) => s.matchId);
  const position = useWorkspace((s) => s.position);
  const prefs = usePersonas((s) => s.personas[personaId]);
  const hist = usePersonas((s) => s.history[historyKey(personaId, matchId)]);
  const [tab, setTab] = useState<Tab>("home");
  // The walkthrough can open a tab (appTab.seq increments per request); the fan can still switch freely afterwards.
  const requested = useWorkspace((s) => s.appTab);
  const [seenSeq, setSeenSeq] = useState(0);
  if (requested && requested.seq !== seenSeq) { setSeenSeq(requested.seq); setTab(requested.tab as Tab); }
  const [centre, setCentre] = useState<{ unread: number; focus: string | null } | null>(null);
  const { feed, error, retry } = useFeed(personaId, matchId, position);
  const away = hist?.awayFrom !== null && hist?.awayFrom !== undefined && !hist.returning;
  if (!prefs) return <Empty>This profile no longer exists. Choose another fan.</Empty>;
  const openAlert = (n: Notification) => { setCentre({ unread: hist?.unread ?? 0, focus: n.id }); usePersonas.getState().markRead(personaId, matchId); };
  return (
    <ScreenContext.Provider value>
      <section aria-label={`${prefs.label}'s ${BRAND.name} app`} className="relative flex h-full min-h-0 flex-col overflow-hidden bg-bg text-fg">
        <header className="flex items-center gap-2 border-b border-line bg-panel px-3 py-1.5">
          <Wordmark size="sm" />
          <span className="flex-1" />
          <NotificationBell personaId={personaId} matchId={matchId} onOpen={(unread) => setCentre({ unread, focus: null })} />
          <button onClick={() => setTab("profile")} aria-label={`${prefs.label}'s profile`}><FanAvatar id={personaId} label={prefs.label} size="sm" /></button>
        </header>
        <NotificationBanner personaId={personaId} matchId={matchId} onOpen={openAlert} />
        <div className="no-scrollbar min-h-0 flex-1 overflow-y-auto overflow-x-hidden overscroll-contain px-2.5 py-2.5">
          {error && <ErrorNote message={error} onRetry={retry} />}
          {away ? (
            <div className="flex flex-col items-center gap-2 py-20 text-center">
              <Moon className="text-muted" size={28} aria-hidden />
              <p className="text-sm font-semibold">{prefs.label} has put the phone down</p>
              <p className="max-w-[16rem] text-xs text-muted">The match carries on. Alerts are collected quietly; coming back opens a personal catch-up.</p>
            </div>
          ) : tab === "home" ? <ForYou personaId={personaId} matchId={matchId} position={position} feed={feed} />
            : tab === "matches" ? <Matches personaId={personaId} />
            : tab === "following" ? <Watchlist personaId={personaId} matchId={matchId} position={position} feed={feed} />
            : <Profile personaId={personaId} />}
        </div>
        <nav className="grid grid-cols-4 border-t border-line bg-panel pb-1" aria-label={`${BRAND.name} navigation`}>
          {TABS.map((t) => (
            <button key={t.id} data-tour={`tab-${t.id}`} onClick={() => setTab(t.id)} aria-current={tab === t.id ? "page" : undefined}
              className={`flex min-h-12 flex-col items-center justify-center gap-0.5 text-[10px] font-medium ${tab === t.id ? "text-accent" : "text-muted hover:text-fg"}`}>
              <t.icon size={18} aria-hidden strokeWidth={tab === t.id ? 2.4 : 1.8} />{t.label}
            </button>
          ))}
        </nav>
        <Sheet open={centre !== null} onClose={() => setCentre(null)} title="Notifications">
          {centre && <NotificationCentre personaId={personaId} matchId={matchId} unreadAtOpen={centre.unread} focusId={centre.focus} />}
        </Sheet>
      </section>
    </ScreenContext.Provider>
  );
}
