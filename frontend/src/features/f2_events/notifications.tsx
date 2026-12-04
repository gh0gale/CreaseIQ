"use client";

// F2 notification centre (M5 tray, product view M7–M8). Notifications come from the persona's own history
// (personas.ts), already deduplicated by event id, dropped on backward seek, and consolidated after forward jumps.
// Entry points:
//   NotificationBell    unread count for one persona; opens the centre and marks it read
//   NotificationCentre  newest first; new items marked; short titles with the full text on demand; why it was sent;
//                       alert mode editable in place (Silent keeps the feed, only interruptions stop)

import { useState } from "react";
import { Bell, BellOff, ChevronDown } from "lucide-react";
import type { AlertMode, Notification } from "@/lib/api";
import { historyKey, usePersonas } from "@/features/f1_tracking/personas";
import { Empty, Segmented, Sheet } from "@/shared/ui";

export const ALERT_MODES: { value: AlertMode; label: string; hint: string }[] = [
  { value: "minimal", label: "Minimal", hint: "Only critical moments" },
  { value: "balanced", label: "Balanced", hint: "Critical moments plus what directly involves your follows" },
  { value: "detailed", label: "Detailed", hint: "Every relevant development" },
  { value: "silent", label: "Silent", hint: "No interruptions; the feed still updates" },
];
const TONE: Record<string, string> = { critical: "border-l-danger", important: "border-l-warn", notable: "border-l-accent", routine: "border-l-line" };

function Item({ n, isNew }: { n: Notification; isNew: boolean }) {
  const [open, setOpen] = useState(false);
  return (
    <li className={`rounded-lg border border-line border-l-2 bg-panel p-2.5 ${TONE[n.significance] ?? TONE.routine}`}>
      <button className="flex w-full items-start justify-between gap-2 text-left" aria-expanded={open} onClick={() => setOpen(!open)}>
        <span>
          <span className="block text-sm font-medium">{n.title}{isNew && <span className="ml-1.5 rounded bg-accent/15 px-1 text-[9px] font-semibold uppercase text-accent">New</span>}</span>
          <span className="text-[10px] text-muted">{n.consolidated && n.items.length > 1 && n.items.at(-1)?.score ? `${n.items[0].score ?? "start"} to ${n.items.at(-1)?.score} · ` : n.items[0]?.score ? `at ${n.items[0].score} · ` : ""}{n.significance}{n.consolidated ? ` · ${n.items.length + n.more} updates` : ""}</span>
        </span>
        <ChevronDown size={14} className={`mt-1 shrink-0 ${open ? "rotate-180" : ""}`} aria-hidden />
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

export function NotificationCentre({ personaId, matchId, unreadAtOpen }: { personaId: string; matchId: string; unreadAtOpen: number }) {
  const prefs = usePersonas((s) => s.personas[personaId]);
  const tray = usePersonas((s) => s.history[historyKey(personaId, matchId)]?.tray ?? []);
  if (!prefs) return null;
  return (
    <div className="space-y-3">
      <div className="space-y-1">
        <p className="label">Alert mode</p>
        <Segmented label="Alert mode" value={prefs.alerts} options={ALERT_MODES}
          onChange={(alerts) => usePersonas.getState().save({ ...prefs, alerts })} />
        <p className="text-[11px] text-muted">{ALERT_MODES.find((m) => m.value === prefs.alerts)?.hint}. Changes apply to future moments only.</p>
      </div>
      {tray.length === 0
        ? <Empty>{prefs.alerts === "silent" ? "Silent mode: no interruptions. Your feed keeps updating." : "No alerts yet in this match."}</Empty>
        : <ul className="space-y-2">{tray.map((n, i) => <Item key={n.id} n={n} isNew={i < unreadAtOpen} />)}</ul>}
    </div>
  );
}

export function NotificationBell({ personaId, matchId }: { personaId: string; matchId: string }) {
  const unread = usePersonas((s) => s.history[historyKey(personaId, matchId)]?.unread ?? 0);
  const silent = usePersonas((s) => s.personas[personaId]?.alerts === "silent");
  const [open, setOpen] = useState<number | null>(null);
  const show = () => { setOpen(unread); usePersonas.getState().markRead(personaId, matchId); };
  const Icon = silent ? BellOff : Bell;
  return (
    <>
      <button className="btn btn-sm btn-ghost relative" onClick={show} aria-label={`Notifications${unread ? `, ${unread} unread` : ""}`}>
        <Icon size={17} aria-hidden />
        {unread > 0 && <span className="absolute -right-0.5 -top-0.5 flex h-4 min-w-4 items-center justify-center rounded-full bg-accent px-1 text-[9px] font-bold text-bg">{unread}</span>}
      </button>
      <Sheet open={open !== null} onClose={() => setOpen(null)} title="Notifications">
        {open !== null && <NotificationCentre personaId={personaId} matchId={matchId} unreadAtOpen={open} />}
      </Sheet>
    </>
  );
}
