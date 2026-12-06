"use client";

// Small cross-feature UI primitives (M7–M8, restyled M7–M8-R): wordmark, team badge, sheet, segmented control,
// value-kind tag, and loading / empty / error states. Feature-specific cards stay in their feature files.
// Sheet has two presentations: a page-level modal <dialog> (evaluator surfaces), and, inside the phone (ScreenContext),
// an in-app screen that slides over the app like a mobile detail view, so the fan's app never escapes its frame.

import { createContext, useContext, useEffect, useRef, useSyncExternalStore, type ReactNode } from "react";
import { ChevronLeft, X } from "lucide-react";
import { BRAND, teamStyle } from "./brand";
import { onWakeChange, wakeState } from "@/lib/api";

/** True inside a fan's app screen (phone frame or full-width mobile app): sheets open as in-app screens. */
export const ScreenContext = createContext(false);

export function Wordmark({ size = "md", tone = "dark" }: { size?: "sm" | "md" | "lg"; tone?: "dark" | "light" }) {
  const cls = size === "lg" ? "text-3xl" : size === "sm" ? "text-lg" : "text-[1.45rem]";
  return (
    <span className={`inline-flex items-center gap-1.5 font-display font-extrabold italic uppercase tracking-tight ${cls} ${tone === "light" ? "text-white" : "text-fg"}`} aria-label={BRAND.name}>
      {/* The brand mark (M9.3, same drawing as app/icon.svg without its tile): a C arc for the crease, the "i" stem
          as the crease line and its dot as the ball. */}
      <svg viewBox="8 9 46 46" className="h-[1em] w-[1em]" aria-hidden>
        <path d="M41.3 43.3A16 16 0 1 1 41.3 22.7" fill="none" stroke="var(--color-accent)" strokeWidth="9" />
        <rect x="45" y="26" width="7" height="24" rx="1.5" fill="currentColor" />
        <circle cx="48.5" cy="16.5" r="4.3" fill="var(--color-accent-2)" />
      </svg>
      <span>{BRAND.short[0]}<span className="text-accent">{BRAND.short[1]}</span></span>
    </span>
  );
}

export function TeamBadge({ id, name, size = "sm" }: { id?: string; name: string; size?: "sm" | "md" }) {
  const t = teamStyle(id ?? name);
  return (
    <span className={`inline-flex shrink-0 items-center justify-center rounded-md font-bold text-white ${size === "md" ? "h-7 min-w-10 px-1.5 text-[11px]" : "h-5 min-w-7 px-1 text-[10px]"}`}
      style={{ background: t.color }} title={name}>
      {t.abbr}
    </span>
  );
}

type SheetProps = {
  open: boolean; onClose: () => void; title: string; children: ReactNode; side?: "right" | "left" | "bottom"; wide?: boolean;
};

/** True while the viewport is at most `maxWidth` px wide (M9.4). Server render and first paint assume a wide screen. */
export function useNarrow(maxWidth = 767): boolean {
  const query = `(max-width: ${maxWidth}px)`;
  return useSyncExternalStore((cb) => { const m = matchMedia(query); m.addEventListener("change", cb); return () => m.removeEventListener("change", cb); },
    () => matchMedia(query).matches, () => false);
}

/** In-app screen: covers the app screen (not the page), back button top-left, Escape closes. On a phone-sized screen,
 * where the app runs full width in the page (M9.4), it covers the whole viewport like a native detail screen. */
function ScreenSheet({ open, onClose, title, children }: SheetProps) {
  useEffect(() => {
    if (!open) return;
    const onKey = (e: KeyboardEvent) => { if (e.key === "Escape") onClose(); };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [open, onClose]);
  if (!open) return null;
  return (
    <div role="dialog" aria-label={title} className="slide-in absolute inset-0 z-30 flex flex-col bg-bg max-sm:fixed max-sm:z-[60] max-sm:pb-[env(safe-area-inset-bottom)]">
      <div className="flex items-center gap-1 border-b border-line bg-panel px-2 py-2">
        <button className="btn btn-sm btn-ghost" onClick={onClose} aria-label="Back" autoFocus><ChevronLeft size={18} /></button>
        <h2 className="min-w-0 flex-1 truncate text-sm font-semibold">{title}</h2>
      </div>
      <div className="no-scrollbar min-h-0 flex-1 overflow-y-auto overscroll-contain p-3">{children}</div>
    </div>
  );
}

/** Modal side sheet built on <dialog>: focus trap, Escape to close and inert background come from the platform. */
function DialogSheet({ open, onClose, title, children, side = "right", wide = false }: SheetProps) {
  const ref = useRef<HTMLDialogElement>(null);
  useEffect(() => {
    const d = ref.current;
    if (!d) return;
    if (open && !d.open) d.showModal();
    if (!open && d.open) d.close();
  }, [open]);
  const pos = side === "bottom" ? "mt-auto mb-0 w-full max-w-none max-h-[85vh] rounded-t-2xl"
    : `${side === "left" ? "mr-auto ml-0" : "ml-auto mr-0"} h-full max-h-none w-full ${wide ? "max-w-2xl" : "max-w-md"}`;
  return (
    <dialog ref={ref} onClose={onClose} onClick={(e) => { if (e.target === ref.current) onClose(); }}
      className={`${pos} m-0 border border-line bg-bg p-0 text-fg shadow-2xl backdrop:bg-black/70 backdrop:backdrop-blur-sm`} aria-label={title}>
      <div className="flex h-full flex-col">
        <div className="flex items-center justify-between gap-2 border-b border-line bg-panel px-4 py-3">
          <h2 className="text-sm font-semibold">{title}</h2>
          <button className="btn btn-sm btn-ghost" onClick={onClose} aria-label="Close"><X size={16} /></button>
        </div>
        <div className="min-h-0 flex-1 overflow-y-auto p-4">{open && children}</div>
      </div>
    </dialog>
  );
}

export function Sheet(props: SheetProps) {
  return useContext(ScreenContext) ? <ScreenSheet {...props} /> : <DialogSheet {...props} />;
}

/** Segmented control. An option's `short` label replaces its label below 640 px; `fill` stretches it to the width. */
export function Segmented<T extends string>({ value, options, onChange, label, size = "md", fill = false }: {
  value: T; options: { value: T; label: string; short?: string; hint?: string }[]; onChange: (v: T) => void; label: string; size?: "sm" | "md"; fill?: boolean;
}) {
  return (
    <div role="radiogroup" aria-label={label} className={`${fill ? "flex w-full" : "inline-flex flex-wrap"} gap-0.5 rounded-lg bg-sunk p-0.5`}>
      {options.map((o) => (
        <button key={o.value} role="radio" aria-checked={value === o.value} title={o.hint}
          className={`${size === "sm" ? "min-h-7 px-2 text-[11px]" : "min-h-8 px-2.5 text-xs max-sm:min-h-10"} ${fill ? "flex-1 whitespace-nowrap max-sm:px-1" : ""} rounded-md font-medium transition-colors ${value === o.value ? "bg-fg text-bg shadow-sm" : "text-muted hover:text-fg"}`}
          onClick={() => onChange(o.value)}>{o.short ? <><span className="sm:hidden">{o.short}</span><span className="max-sm:hidden">{o.label}</span></> : o.label}</button>
      ))}
    </div>
  );
}

const KIND: Record<string, string> = { live: "text-success", historical: "text-info", derived: "text-muted", estimate: "text-warn" };
/** Value-kind tag: live (current match state), historical, derived, estimate. Text, not colour alone. In this showcase
 * the current match is a replay, so a live value reads "this match" (never "LIVE", which would suggest a live feed). */
export function Kind({ kind }: { kind: string }) {
  return <span className={`text-[9px] font-semibold uppercase tracking-wide ${KIND[kind] ?? "text-muted"}`}
    title={kind === "live" ? "Live value: the replayed match at this ball" : undefined}>{kind === "live" ? "this match" : kind}</span>;
}

export function Skeleton({ lines = 2 }: { lines?: number }) {
  return (
    <div className="space-y-1.5" aria-hidden>
      {Array.from({ length: lines }, (_, i) => (
        <div key={i} className="h-3 animate-pulse rounded bg-sunk" style={{ width: `${90 - i * 18}%` }} />
      ))}
    </div>
  );
}

export function Empty({ children }: { children: ReactNode }) {
  return <p className="rounded-lg border border-dashed border-line p-4 text-center text-xs text-muted">{children}</p>;
}

/** Free hosting sleeps when idle: while the API wakes, say so; if it does not wake in time, offer a reload. */
export function ServerStarting() {
  const state = useSyncExternalStore(onWakeChange, wakeState, () => "idle" as const);
  if (state === "idle") return null;
  return (
    <div role="status" className="border-b border-line bg-panel px-4 py-2 text-center text-xs text-muted">
      {state === "waking"
        ? "Starting the demo server. Free hosting sleeps when idle, so the first visit can take about a minute."
        : <>The demo server did not start in time. <button className="btn btn-sm ml-2" onClick={() => location.reload()}>Retry</button></>}
    </div>
  );
}

export function ErrorNote({ message, onRetry }: { message: string; onRetry?: () => void }) {
  return (
    <p role="alert" className="flex items-center gap-2 text-xs text-danger">
      {message}{onRetry && <button className="btn btn-sm" onClick={onRetry}>Retry</button>}
    </p>
  );
}

export const errorText = (e: unknown) => (e instanceof Error ? e.message : "Unexpected error");
