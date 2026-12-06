"use client";

// The fan-facing app (M7–M8, redesigned M7–M8-R): exactly what a fan would use, rendered inside the phone frame (or
// full width on a phone-sized screen). One component serves the single view, Same Match Different Fans and Traditional
// vs Intelligent, so every demonstration runs the same F1–F6 functionality. Navigation follows sports apps: Home (For
// You), Matches, Following, Profile; the bell opens the notification centre; new alerts arrive as an in-app banner.
// The persona's feed is requested here (useFeed) so notifications keep arriving whichever tab is open; AI explanations
// are requested only by the visible Home tab, and never while the persona is away. Detail views open as in-app
// screens over this shell (ScreenContext), so the app never escapes its frame.
// Below 640 px (M9.4) the app is the page, not a phone in a page: no inner scroll, the header is the fan's identity
// and the one place to switch fan, edit the profile or create a fan (FanSwitch; the page has no separate fan card
// above the match), the alert banner covers the header just under the replay remote, the tab bar sticks to the bottom
// of the app (above the walkthrough dock, --dock-h) and respects the safe area.

import { useState } from "react";
import { CalendarDays, ChevronDown, Compass, House, Moon, Star, UserPlus, UserRound } from "lucide-react";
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
import { FanAvatar, fanSummary } from "./fans";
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

/** Phone header menu: switch fan (the same choice as the fan cards), open this fan's profile, or create a fan. */
function FanSwitch({ personaId, onProfile, onClose }: { personaId: string; onProfile: () => void; onClose: () => void }) {
  const order = usePersonas((s) => s.order);
  const personas = usePersonas((s) => s.personas);
  const names = usePersonas((s) => s.names);
  return (
    <div className="space-y-3">
      <ul className="space-y-1.5" role="radiogroup" aria-label="Fan">
        {order.map((id) => personas[id] && (
          <li key={id}><button role="radio" aria-checked={id === personaId} onClick={() => useWorkspace.getState().setPersonas(id)}
            className={`flex min-h-14 w-full items-center gap-3 rounded-xl p-2.5 text-left ${id === personaId ? "bg-accent/15 ring-1 ring-accent" : "bg-panel"}`}>
            <FanAvatar id={id} label={personas[id].label} size="sm" />
            <span className="min-w-0"><span className="block text-[15px] font-bold">{personas[id].label}</span>
              <span className="block text-[12px] leading-snug text-muted first-letter:uppercase">{fanSummary(personas[id], names)}</span></span>
          </button></li>
        ))}
      </ul>
      <button className="btn min-h-11 w-full" onClick={onProfile}><UserRound size={14} aria-hidden />{personas[personaId]?.label}&apos;s preferences</button>
      <a className="btn min-h-11 w-full" href="#fans" onClick={onClose}><UserPlus size={14} aria-hidden />Create your own fan</a>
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
  const [fans, setFans] = useState(false);
  const { feed, error, retry } = useFeed(personaId, matchId, position);
  const away = hist?.awayFrom !== null && hist?.awayFrom !== undefined && !hist.returning;
  if (!prefs) return <Empty>This profile no longer exists. Choose another fan.</Empty>;
  const openAlert = (n: Notification) => { setCentre({ unread: hist?.unread ?? 0, focus: n.id }); usePersonas.getState().markRead(personaId, matchId); };
  return (
    <ScreenContext.Provider value>
      <section aria-label={`${prefs.label}'s ${BRAND.name} app`} className="relative flex flex-col bg-bg text-fg sm:h-full sm:min-h-0 sm:overflow-hidden">
        {/* The alert covers the app header (identity and bell), never the score below it. On a phone it follows the page
            just under the replay remote. */}
        <div className="relative z-40 h-0 max-sm:sticky max-sm:top-[var(--remote-h,0px)]"><NotificationBanner personaId={personaId} matchId={matchId} onOpen={openAlert} /></div>
        <header className="flex min-h-[3.25rem] items-center gap-2 border-b max-sm:min-h-14 border-line bg-panel px-3 py-1.5 max-sm:rounded-t-2xl max-sm:border max-sm:py-2">
          <span className="max-sm:hidden"><Wordmark size="sm" /></span>
          <button className="flex min-h-11 min-w-0 items-center gap-2 sm:hidden" onClick={() => setFans(true)} aria-haspopup="dialog" aria-label={`${prefs.label}'s ${BRAND.name}. Switch fan or edit preferences`}>
            <FanAvatar id={personaId} label={prefs.label} size="sm" />
            <span className="min-w-0"><span className="block truncate text-sm font-bold leading-tight">{prefs.label}&apos;s {BRAND.name}</span>
              <span className="flex items-center gap-0.5 text-[11px] text-muted">Switch fan<ChevronDown size={11} aria-hidden /></span></span>
          </button>
          <span className="flex-1" />
          <NotificationBell personaId={personaId} matchId={matchId} onOpen={(unread) => setCentre({ unread, focus: null })} />
          <button className="max-sm:hidden" onClick={() => setTab("profile")} aria-label={`${prefs.label}'s profile`}><FanAvatar id={personaId} label={prefs.label} size="sm" /></button>
        </header>
        <div data-app-scroll className="no-scrollbar min-h-0 flex-1 overflow-x-clip px-2.5 py-2.5 sm:overflow-y-auto sm:overscroll-contain max-sm:px-0">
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
        <nav className="z-30 grid grid-cols-4 border-t border-line bg-panel pb-1 max-sm:sticky max-sm:bottom-[var(--dock-h,0px)] max-sm:-mx-4 max-sm:pb-[max(0.25rem,env(safe-area-inset-bottom))]" aria-label={`${BRAND.name} navigation`}>
          {TABS.map((t) => (
            <button key={t.id} data-tour={`tab-${t.id}`} onClick={() => setTab(t.id)} aria-current={tab === t.id ? "page" : undefined}
              className={`flex min-h-12 flex-col items-center justify-center gap-0.5 text-[10px] font-medium ${tab === t.id ? "text-accent" : "text-muted hover:text-fg"}`}>
              <t.icon size={18} aria-hidden strokeWidth={tab === t.id ? 2.4 : 1.8} />{t.label}
            </button>
          ))}
        </nav>
        <Sheet open={fans} onClose={() => setFans(false)} title="Whose app?">
          {fans && <FanSwitch personaId={personaId} onClose={() => setFans(false)} onProfile={() => { setFans(false); setTab("profile"); }} />}
        </Sheet>
        <Sheet open={centre !== null} onClose={() => setCentre(null)} title="Notifications">
          {centre && <NotificationCentre personaId={personaId} matchId={matchId} unreadAtOpen={centre.unread} focusId={centre.focus} />}
        </Sheet>
      </section>
    </ScreenContext.Provider>
  );
}
