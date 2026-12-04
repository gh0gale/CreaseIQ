"use client";

// F2 in-app notification tray for one persona. Notifications come from that persona's own history (personas.ts),
// already deduplicated by event id; consolidated notifications list every important item plus a "more" count.
// M6: each item shows its short headline; the full text expands on demand.

import type { Notification } from "@/lib/api";

const TONE: Record<string, string> = {
  critical: "border-red-500/50 bg-red-500/10", important: "border-amber-400/40 bg-amber-400/5",
  notable: "border-accent/30", routine: "border-white/10",
};

export default function NotificationTray({ items, onClear }: { items: Notification[]; onClear: () => void }) {
  if (!items.length) return <p className="text-xs text-muted">No notifications yet for this persona.</p>;
  return (
    <div className="space-y-1 text-xs">
      <div className="flex items-center justify-between">
        <span className="font-medium">Notifications ({items.length})</span>
        <button className="btn" onClick={onClear}>Clear history</button>
      </div>
      <ul className="max-h-64 space-y-1 overflow-y-auto">
        {items.map((n) => (
          <li key={n.id} className={`rounded border p-2 ${TONE[n.significance] ?? TONE.routine}`}>
            <p className="font-medium">{n.title} <span className="text-muted">· pos {n.position} · {n.significance}</span></p>
            <ul className="list-disc pl-4">
              {n.items.map((i) => (
                <li key={i.id}>
                  {i.title && i.title !== i.text
                    ? <details><summary className="cursor-pointer">{i.title}{i.score ? <span className="text-muted"> ({i.score})</span> : null}</summary><p className="text-muted">{i.text}</p></details>
                    : <>{i.text}{i.score ? <span className="text-muted"> ({i.score})</span> : null}</>}
                </li>
              ))}
            </ul>
            {n.more > 0 && <p className="text-muted">+{n.more} more updates</p>}
            <p className="text-muted">Why: {n.why}</p>
          </li>
        ))}
      </ul>
    </div>
  );
}
