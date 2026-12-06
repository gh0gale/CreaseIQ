"use client";

// F2 notification presentation (M5 tray, M7–M8 centre, M7–M8-R banner). Notifications come from the persona's own
// history (personas.ts): deduplicated by event id, dropped on backward seek, consolidated by the backend after forward
// jumps. Nothing here creates or rewrites a notification; the banner only presents what the backend selected.
// Entry points:
//   pushBanner          called by the feed hook with the notifications that just arrived for one persona
//   NotificationBanner  in-app banner at the top of the phone screen: app identity, title, brief detail; dismissible,
//                       auto-hides, groups arrivals during fast playback ("+2 more"); tap opens the centre on that alert.
//                       Not shown while the fan is away or in Silent mode. An in-app simulation, not OS push delivery.
//                       M9.4: the banner is event-focused and compact: the event title without word-only notes and
//                       trailing score (alertTitle()), and the moment it happened; it covers the app header, not the
//                       score. The full text, every grouped item and why it was sent stay in the centre.
//                       variant "strip" is a one-line form for the simulated stream, so the alert never hides the ground.
//   NotificationBell    unread count; opens the centre
//   NotificationCentre  newest first; new items marked; full text on demand; why it was sent; alert mode editable

import { useEffect, useRef, useState } from "react";
import { Bell, BellOff, ChevronDown, X } from "lucide-react";
import { create } from "zustand";
import type { AlertMode, Notification } from "@/lib/api";
import { BRAND } from "@/shared/brand";
import { alertTitle } from "@/shared/cricket";
import { historyKey, usePersonas } from "@/features/f1_tracking/personas";
import { Empty, Segmented } from "@/shared/ui";
import { spotSelector, useWorkspace } from "@/showcase/store";

export const ALERT_MODES: { value: AlertMode; label: string; hint: string }[] = [
  { value: "minimal", label: "Minimal", hint: "Only critical moments" },
  { value: "balanced", label: "Balanced", hint: "Critical moments plus what directly involves your follows" },
  { value: "detailed", label: "Detailed", hint: "Every relevant development" },
  { value: "silent", label: "Silent", hint: "No interruptions; the feed still updates" },
];
const TONE: Record<string, string> = { critical: "border-l-danger", important: "border-l-accent", notable: "border-l-info", routine: "border-l-line" };
const BANNER_MS = 6500;

type Banner = { n: Notification; extra: number; seq: number };
const useBanners = create<{ banners: Record<string, Banner>; seq: number }>()(() => ({ banners: {}, seq: 0 }));

/** Newest arrival replaces the visible banner; earlier arrivals in the same burst are counted, not stacked. */
export function pushBanner(personaId: string, matchId: string, fresh: Notification[]) {
  if (!fresh.length) return;
  const k = historyKey(personaId, matchId);
  useBanners.setState((s) => {
    const cur = s.banners[k];
    const extra = (cur ? cur.extra + 1 : 0) + fresh.length - 1;
    return { seq: s.seq + 1, banners: { ...s.banners, [k]: { n: fresh[0], extra, seq: s.seq + 1 } } };
  });
}

/** Drops a banner (dismissed, expired, or, with `beyond`, only if it is about a moment after that position). */
export function clearBanner(personaId: string, matchId: string, beyond?: number) {
  const k = historyKey(personaId, matchId);
  useBanners.setState((s) => {
    const b = s.banners[k];
    if (!b || (beyond !== undefined && b.n.position <= beyond)) return {};
    const banners = { ...s.banners };
    delete banners[k];
    return { banners };
  });
}

function meta(n: Notification): string {
  const first = n.items[0]?.score;
  const last = n.items.at(-1)?.score;
  if (n.consolidated && n.items.length > 1 && last) return `${first ?? "start"} to ${last}`;
  return first ? `at ${first}` : "";
}

export function NotificationBanner({ personaId, matchId, onOpen, variant = "card" }: { personaId: string; matchId: string; onOpen: (n: Notification) => void; variant?: "card" | "strip" }) {
  const b = useBanners((s) => s.banners[historyKey(personaId, matchId)]);
  const hidden = usePersonas((s) => {
    const h = s.history[historyKey(personaId, matchId)];
    return s.personas[personaId]?.alerts === "silent" || (h?.awayFrom !== null && h?.awayFrom !== undefined && !h.returning);
  });
  const seq = b?.seq;
  // While a walkthrough step rings this very notification ("banner#<ref>"), it stays up until the step changes.
  const held = useWorkspace((s) => !!b && !!s.spot?.split("|").some((x) => x.startsWith("banner#") && b.n.id.includes(x.slice(7))));
  useEffect(() => {
    if (seq === undefined || held) return;
    const t = setTimeout(() => clearBanner(personaId, matchId), BANNER_MS);
    return () => clearTimeout(t);
  }, [seq, personaId, matchId, held]);
  // A walkthrough step that points at something else on this phone (the match report, a tab) must not have it hidden
  // under the banner: the banner yields as soon as it covers that target. The alert stays in the notification centre.
  const box = useRef<HTMLDivElement>(null);
  const spot = useWorkspace((s) => s.spot);
  useEffect(() => {
    const targets = (spot ?? "").split("|").filter((x) => x && !x.startsWith("banner") && x !== "bell");
    if (seq === undefined || held || !targets.length) return;
    const t = setInterval(() => {
      const el = box.current, phone = el?.closest(".phone-screen");
      if (!el || !phone) return;
      const r = el.getBoundingClientRect();
      const covers = targets.some((n) => {
        const q = phone.querySelector(spotSelector(n))?.getBoundingClientRect();
        return !!q && q.top < r.bottom && q.bottom > r.top;
      });
      if (covers) clearBanner(personaId, matchId);
    }, 300);
    return () => clearInterval(t);
  }, [seq, spot, held, personaId, matchId]);
  if (!b || hidden) return null;
  const title = alertTitle(b.n.title);
  if (variant === "strip") return (
    <div ref={box} role="status" aria-live="polite">
      <button key={b.seq} data-tour="banner" data-ref={b.n.id} onClick={() => { onOpen(b.n); clearBanner(personaId, matchId); }} title={b.n.title}
        className="drop-in flex min-h-9 max-w-full items-center gap-1.5 rounded-full bg-black/75 py-1 pl-1 pr-2.5 text-left text-[12px] font-semibold text-white shadow-lg backdrop-blur">
        <span className="flex h-5 w-5 shrink-0 items-center justify-center rounded-full bg-pitch"><BrandGlyph /></span>
        <span className="line-clamp-2 leading-tight">{title}</span>{b.extra > 0 && <span className="shrink-0 font-normal text-white/70">+{b.extra}</span>}
      </button>
    </div>
  );
  return (
    <div ref={box} className="pointer-events-none absolute inset-x-1.5 top-1 z-40" role="status" aria-live="polite">
      <div key={b.seq} data-tour="banner" data-ref={b.n.id} className="drop-in pointer-events-auto flex items-center gap-2 rounded-2xl border border-white/10 bg-raised/95 px-2.5 py-1.5 shadow-xl shadow-black/50 backdrop-blur">
        <button className="flex min-h-10 min-w-0 flex-1 items-center gap-2 text-left" onClick={() => { onOpen(b.n); clearBanner(personaId, matchId); }} title={b.n.title}
          aria-label={`${BRAND.name} alert: ${b.n.title}. Open`}>
          <span className="flex h-7 w-7 shrink-0 items-center justify-center rounded-lg bg-pitch"><BrandGlyph /></span>
          <span className="min-w-0 flex-1">
            <span className="line-clamp-2 text-[13px] font-semibold leading-tight">{title}</span>
            <span className="block truncate text-[11px] text-muted">{[meta(b.n), b.extra > 0 ? `+${b.extra} more` : ""].filter(Boolean).join(" · ")}</span>
          </span>
        </button>
        <button className="-my-1 -mr-1 flex h-10 w-9 shrink-0 items-center justify-center text-muted hover:text-fg" onClick={() => clearBanner(personaId, matchId)} aria-label="Dismiss notification"><X size={14} /></button>
      </div>
    </div>
  );
}

function BrandGlyph() {
  return (
    <svg viewBox="0 0 20 20" className="h-4 w-4" aria-hidden>
      <rect x="3" y="4" width="2.6" height="13" rx="1.1" fill="#fff" />
      <rect x="8.7" y="4" width="2.6" height="13" rx="1.1" fill="#fff" />
      <rect x="14.4" y="4" width="2.6" height="13" rx="1.1" fill="var(--color-accent-2)" />
      <rect x="2.5" y="1.8" width="15" height="1.7" rx="0.85" fill="var(--color-accent-2)" />
    </svg>
  );
}

function Item({ n, isNew, focused }: { n: Notification; isNew: boolean; focused: boolean }) {
  const [open, setOpen] = useState(focused);
  return (
    <li className={`rounded-lg border border-line border-l-[3px] bg-panel p-2.5 ${TONE[n.significance] ?? TONE.routine} ${focused ? "ring-2 ring-accent/30" : ""}`}>
      <button className="flex w-full items-start justify-between gap-2 text-left" aria-expanded={open} onClick={() => setOpen(!open)}>
        <span>
          <span className="block text-sm font-medium">{n.title}{isNew && <span className="ml-1.5 rounded bg-accent/10 px-1 text-[9px] font-semibold uppercase text-accent">New</span>}</span>
          <span className="text-[11px] text-muted">{[meta(n), n.significance, n.consolidated ? `${n.items.length + n.more} updates` : ""].filter(Boolean).join(" · ")}</span>
        </span>
        <ChevronDown size={14} className={`mt-1 shrink-0 text-muted ${open ? "rotate-180" : ""}`} aria-hidden />
      </button>
      {open && (
        <div className="arrive mt-2 space-y-1.5 text-xs">
          <ul className="space-y-1">{n.items.map((i) => <li key={i.id}>{i.text}{i.score ? <span className="text-muted"> ({i.score})</span> : null}</li>)}</ul>
          {n.more > 0 && <p className="text-muted">+{n.more} smaller updates in the feed</p>}
          <p className="text-muted">Why you got this: {n.why}</p>
        </div>
      )}
    </li>
  );
}

export function NotificationCentre({ personaId, matchId, unreadAtOpen, focusId }: {
  personaId: string; matchId: string; unreadAtOpen: number; focusId?: string | null;
}) {
  const prefs = usePersonas((s) => s.personas[personaId]);
  const tray = usePersonas((s) => s.history[historyKey(personaId, matchId)]?.tray ?? []);
  if (!prefs) return null;
  return (
    <div className="space-y-3">
      <div className="space-y-1">
        <p className="label">Alert mode</p>
        <Segmented label="Alert mode" size="sm" value={prefs.alerts} options={ALERT_MODES}
          onChange={(alerts) => usePersonas.getState().save({ ...prefs, alerts })} />
        <p className="text-[11px] text-muted">{ALERT_MODES.find((m) => m.value === prefs.alerts)?.hint}. Applies to future moments only.</p>
      </div>
      {tray.length === 0
        ? <Empty>{prefs.alerts === "silent" ? "Silent mode: no interruptions. Your feed keeps updating." : "No alerts yet in this match."}</Empty>
        : <ul className="space-y-2">{tray.map((n, i) => <Item key={n.id} n={n} isNew={i < unreadAtOpen} focused={n.id === focusId} />)}</ul>}
    </div>
  );
}

export function NotificationBell({ personaId, matchId, onOpen }: { personaId: string; matchId: string; onOpen: (unread: number) => void }) {
  const unread = usePersonas((s) => s.history[historyKey(personaId, matchId)]?.unread ?? 0);
  const silent = usePersonas((s) => s.personas[personaId]?.alerts === "silent");
  const Icon = silent ? BellOff : Bell;
  return (
    <button data-tour="bell" className="relative flex h-9 w-9 items-center justify-center rounded-full hover:bg-sunk"
      onClick={() => { onOpen(unread); usePersonas.getState().markRead(personaId, matchId); }}
      aria-label={`Notifications${unread ? `, ${unread} unread` : ""}${silent ? ", silent mode" : ""}`}>
      <Icon size={18} aria-hidden />
      {unread > 0 && <span className="absolute right-0.5 top-0.5 flex h-4 min-w-4 items-center justify-center rounded-full bg-accent px-1 text-[9px] font-bold text-white">{unread}</span>}
    </button>
  );
}
