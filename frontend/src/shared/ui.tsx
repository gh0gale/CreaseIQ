"use client";

// Small cross-feature UI primitives (M7–M8): wordmark, team badge, accessible sheet, segmented control, value-kind
// tag, and loading / empty / error states. Feature-specific cards stay in their feature files.

import { useEffect, useRef, type ReactNode } from "react";
import { X } from "lucide-react";
import { BRAND, teamStyle } from "./brand";

export function Wordmark({ size = "md" }: { size?: "sm" | "md" | "lg" }) {
  const cls = size === "lg" ? "text-3xl" : size === "sm" ? "text-base" : "text-lg";
  return (
    <span className={`inline-flex items-center gap-1.5 font-semibold tracking-tight ${cls}`} aria-label={BRAND.name}>
      <svg viewBox="0 0 20 20" className="h-[1em] w-[1em]" aria-hidden>
        <rect x="3" y="4" width="2.4" height="13" rx="1" fill="currentColor" />
        <rect x="8.8" y="4" width="2.4" height="13" rx="1" fill="currentColor" />
        <rect x="14.6" y="4" width="2.4" height="13" rx="1" fill="var(--color-accent)" />
        <rect x="2.5" y="2" width="15" height="1.6" rx="0.8" fill="var(--color-accent)" />
      </svg>
      <span>{BRAND.short[0]}<span className="text-accent">{BRAND.short[1]}</span></span>
    </span>
  );
}

export function TeamBadge({ id, name, size = "sm" }: { id?: string; name: string; size?: "sm" | "md" }) {
  const t = teamStyle(id ?? name);
  return (
    <span className={`inline-flex shrink-0 items-center justify-center rounded-md font-semibold text-white ${size === "md" ? "h-8 min-w-10 px-1.5 text-xs" : "h-5 min-w-7 px-1 text-[10px]"}`}
      style={{ background: t.color }} title={name}>
      {t.abbr}
    </span>
  );
}

/** Modal side sheet built on <dialog>: focus trap, Escape to close and inert background come from the platform. */
export function Sheet({ open, onClose, title, children, side = "right", wide = false }: {
  open: boolean; onClose: () => void; title: string; children: ReactNode; side?: "right" | "left" | "bottom"; wide?: boolean;
}) {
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
      className={`${pos} m-0 border border-line bg-panel p-0 text-fg backdrop:bg-black/60`} aria-label={title}>
      <div className="flex h-full flex-col">
        <div className="flex items-center justify-between gap-2 border-b border-line px-4 py-3">
          <h2 className="text-sm font-semibold">{title}</h2>
          <button className="btn btn-sm btn-ghost" onClick={onClose} aria-label="Close"><X size={16} /></button>
        </div>
        <div className="min-h-0 flex-1 overflow-y-auto p-4">{open && children}</div>
      </div>
    </dialog>
  );
}

export function Segmented<T extends string>({ value, options, onChange, label }: {
  value: T; options: { value: T; label: string; hint?: string }[]; onChange: (v: T) => void; label: string;
}) {
  return (
    <div role="radiogroup" aria-label={label} className="inline-flex flex-wrap rounded-lg border border-line p-0.5">
      {options.map((o) => (
        <button key={o.value} role="radio" aria-checked={value === o.value} title={o.hint}
          className={`min-h-8 rounded-md px-2.5 text-xs transition-colors ${value === o.value ? "bg-accent/15 font-medium text-accent" : "text-muted hover:text-fg"}`}
          onClick={() => onChange(o.value)}>{o.label}</button>
      ))}
    </div>
  );
}

const KIND: Record<string, string> = { live: "text-accent", historical: "text-info", derived: "text-fg", estimate: "text-warn" };
/** Value-kind tag: live (current match), historical, derived, estimate. Text, not colour alone. */
export function Kind({ kind }: { kind: string }) {
  return <span className={`text-[9px] font-medium uppercase tracking-wider ${KIND[kind] ?? "text-muted"}`}>{kind}</span>;
}

export function Skeleton({ lines = 2 }: { lines?: number }) {
  return (
    <div className="space-y-1.5" aria-hidden>
      {Array.from({ length: lines }, (_, i) => (
        <div key={i} className="h-3 animate-pulse rounded bg-white/5" style={{ width: `${90 - i * 18}%` }} />
      ))}
    </div>
  );
}

export function Empty({ children }: { children: ReactNode }) {
  return <p className="rounded-lg border border-dashed border-line p-4 text-center text-xs text-muted">{children}</p>;
}

export function ErrorNote({ message, onRetry }: { message: string; onRetry?: () => void }) {
  return (
    <p role="alert" className="flex items-center gap-2 text-xs text-danger">
      {message}{onRetry && <button className="btn btn-sm" onClick={onRetry}>Retry</button>}
    </p>
  );
}

export const errorText = (e: unknown) => (e instanceof Error ? e.message : "Unexpected error");
