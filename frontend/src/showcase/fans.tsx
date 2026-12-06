"use client";

// Meet the fans (M7–M8-R): the problem told through the approved preset personas, plus "Create your own". The short
// stories and speech bubbles are illustrative copy for fictional fans (docs/user_example.md); the preference line under
// each card is read from the persona's actual preferences, so what the card says is what the app receives.
// Entry points:
//   FanAvatar   initial-in-a-circle identity used on cards, the workspace and inside the app header
//   FanCards    selectable fan cards with speech bubbles; selecting sets the workspace's active fan
//   fanSummary  one-line preference summary from real preferences (follows, detail, alerts)
// Below 768 px (M9.4) the cards become a plain list, one fan per row with nothing cut off at the screen edge: who the fan
// is, what they follow, their detail and alert settings, and which one is selected; "Create your own" is the last row.

import { useRef } from "react";
import { Check, ChevronLeft, ChevronRight, Pencil, UserPlus } from "lucide-react";
import type { Preferences } from "@/lib/api";
import { usePersonas } from "@/features/f1_tracking/personas";
import { useWorkspace } from "./store";

export const FAN_STORY: Record<string, { who: string; line: string; bubble: string }> = {
  aarav: { who: "Reads every contest", line: "Follows Jasprit Bumrah and Virat Kohli and wants the numbers behind each duel.",
    bubble: "When Bumrah bowls to Kohli, tell me how that has gone before." },
  rajesh: { who: "Busy Mumbai Indians supporter", line: "Follows his team but can't watch every ball.",
    bubble: "Tell me when something big happens, and catch me up quickly when I'm back." },
  neha: { who: "Follows one player closely", line: "Tracks Ravindra Jadeja wherever he plays.",
    bubble: "When Jadeja is involved, show me how he's doing and what it means." },
  neutral: { who: "No favourites", line: "Enjoys a good match without following anyone in particular.",
    bubble: "Just show me the moments that matter in this match." },
};
const COLOURS: Record<string, string> = { aarav: "#ff5a1f", rajesh: "#2f6fd6", neha: "#d9a514", neutral: "#6b7280" };
const TAGS: Record<string, string> = { aarav: "Stats fan", rajesh: "On the go", neha: "Player tracker", neutral: "Neutral" };

export function FanAvatar({ id, label, size = "md" }: { id: string; label: string; size?: "sm" | "md" | "lg" }) {
  const cls = size === "lg" ? "h-12 w-12 text-2xl" : size === "sm" ? "h-7 w-7 text-base" : "h-9 w-9 text-xl";
  const c = COLOURS[id] ?? "#22c58b";
  return (
    <span className={`inline-flex shrink-0 items-center justify-center rounded-full font-display font-extrabold italic text-white ring-2 ring-white/15 ${cls}`}
      style={{ background: `linear-gradient(135deg, ${c}, ${c}99)` }} aria-hidden>
      {(label.trim()[0] ?? "?").toUpperCase()}
    </span>
  );
}

export function fanSummary(p: Preferences, names: Record<string, string>): string {
  const follows = [...p.players, ...p.teams].map((x) => names[x] ?? x);
  return `${follows.length ? `Follows ${follows.join(", ")}` : "Follows no one"} · ${p.depth} detail · ${p.alerts} alerts`;
}

export function FanCards({ onCreate, onEdit }: { onCreate: () => void; onEdit: (id: string) => void }) {
  const order = usePersonas((s) => s.order);
  const personas = usePersonas((s) => s.personas);
  const names = usePersonas((s) => s.names);
  const active = useWorkspace((s) => s.active);
  const rail = useRef<HTMLUListElement>(null);
  const select = (id: string) => { const ws = useWorkspace.getState(); ws.setGuide(null); ws.setPersonas(id); };
  const by = (dir: number) => rail.current?.scrollBy({ left: dir * 312, behavior: "smooth" });
  const arrow = "absolute top-[calc((272px*10/16)/2)] z-20 hidden h-11 w-11 -translate-y-1/2 items-center justify-center rounded-full bg-black/70 text-white ring-1 ring-white/20 backdrop-blur hover:bg-black md:flex sm:top-[calc((296px*10/16)/2)]";
  return (
    <>
    <ul className="space-y-2 md:hidden" aria-label="Choose a fan">
      {order.map((id) => {
        const p = personas[id];
        if (!p) return null;
        const on = id === active;
        return (
          <li key={id} className={`relative flex items-center gap-3 rounded-xl p-3 ${on ? "bg-accent/10 ring-2 ring-accent" : "bg-panel ring-1 ring-white/10"}`}>
            <button className="absolute inset-0 z-10 rounded-xl" onClick={() => select(id)} aria-pressed={on} aria-label={`Watch as ${p.label}`} />
            <FanAvatar id={id} label={p.label} />
            <div className="min-w-0 flex-1">
              <p className="text-[15px] font-bold leading-tight">{p.label} <span className="text-[13px] font-medium text-muted">· {FAN_STORY[id]?.who ?? "Your own fan"}</span></p>
              <p className="mt-0.5 text-[12px] leading-snug text-muted first-letter:uppercase">{fanSummary(p, names)}</p>
              {!FAN_STORY[id] && <button className="relative z-20 mt-1 inline-flex min-h-8 items-center gap-1 text-xs font-semibold text-accent" onClick={() => onEdit(id)}><Pencil size={12} aria-hidden />Edit</button>}
            </div>
            <span className={`flex shrink-0 items-center gap-1 rounded-sm px-1.5 py-0.5 text-[11px] font-bold ${on ? "bg-accent text-white" : "bg-white/10 text-fg"}`}>{on ? <><Check size={12} aria-hidden />Watching</> : "Select"}</span>
          </li>
        );
      })}
      <li><button onClick={onCreate} className="flex min-h-14 w-full items-center gap-3 rounded-xl border-2 border-dashed border-white/15 p-3 text-left hover:border-accent/70">
        <span className="flex h-9 w-9 items-center justify-center rounded-full bg-accent/15 text-accent"><UserPlus size={18} aria-hidden /></span>
        <span><span className="block text-[15px] font-bold">Create your own fan</span><span className="text-[12px] text-muted">Pick teams and players, or describe how you follow cricket</span></span>
      </button></li>
    </ul>
    <div className="relative max-md:hidden">
    <button className={`${arrow} -left-3`} onClick={() => by(-1)} aria-label="Scroll fans left"><ChevronLeft size={22} /></button>
    <button className={`${arrow} -right-3`} onClick={() => by(1)} aria-label="Scroll fans right"><ChevronRight size={22} /></button>
    <ul ref={rail} className="-mx-4 flex gap-4 overflow-x-auto px-4 pb-3 [scrollbar-width:none] max-md:snap-x max-md:snap-mandatory" aria-label="Choose a fan">
      {order.map((id) => {
        const p = personas[id];
        if (!p) return null;
        const story = FAN_STORY[id];
        const on = id === active;
        const c = COLOURS[id] ?? "#22c58b";
        return (
          <li key={id} className="w-[272px] shrink-0 snap-start scroll-ml-4 sm:w-[296px]">
            <div className="group relative flex h-full flex-col">
              <button className="absolute inset-0 z-10 rounded-xl" onClick={() => select(id)} aria-pressed={on} aria-label={`Watch as ${p.label}`} />
              <div className={`relative aspect-[16/10] overflow-hidden rounded-xl transition-transform duration-200 group-hover:-translate-y-1 ${on ? "ring-2 ring-accent" : "ring-1 ring-white/10"}`}
                style={{ background: `radial-gradient(120% 90% at 85% 10%, ${c}cc, transparent 60%), linear-gradient(160deg, ${c}55, #0b0e13 75%)` }}>
                <div className="stripes absolute inset-0" aria-hidden />
                <span className="display pointer-events-none absolute -bottom-3 -right-2 select-none text-[7.5rem] text-white/10" aria-hidden>{p.label}</span>
                {story && <p className="absolute left-3 right-3 top-3 rounded-2xl rounded-bl-sm bg-white px-3 py-2 text-[13px] font-medium leading-snug text-[#07090d] shadow-lg">“{story.bubble}”</p>}
                {!story && <span className="absolute left-3 top-3"><FanAvatar id={id} label={p.label} size="lg" /></span>}
                <div className="absolute inset-x-0 bottom-0 flex items-end justify-between bg-gradient-to-t from-black/85 to-transparent px-3 pb-2 pt-8">
                  <span className="tag text-white">{TAGS[id] ?? "Your fan"}</span>
                  <span className={`flex items-center gap-1 rounded-sm px-1.5 py-0.5 text-[11px] font-bold ${on ? "bg-accent text-white" : "bg-white/15 text-white"}`}>
                    {on ? <><Check size={12} aria-hidden />Watching</> : "Select"}
                  </span>
                </div>
              </div>
              <div className="flex items-start gap-2.5 pt-3">
                <FanAvatar id={id} label={p.label} />
                <div className="min-w-0 flex-1">
                  <p className="text-base font-bold leading-tight">{p.label} <span className="text-sm font-medium text-muted">· {story?.who ?? "Your own fan"}</span></p>
                  {story && <p className="mt-1 text-[13px] leading-snug text-fg/90">{story.line}</p>}
                  <p className="mt-1.5 text-xs text-muted first-letter:uppercase">{fanSummary(p, names)}</p>
                  {!story && <button className="relative z-20 mt-1.5 inline-flex items-center gap-1 text-xs font-semibold text-accent" onClick={() => onEdit(id)}><Pencil size={12} aria-hidden />Edit</button>}
                </div>
              </div>
            </div>
          </li>
        );
      })}
      <li className="w-[272px] shrink-0 snap-start scroll-ml-4 sm:w-[296px]">
        <button onClick={onCreate} className="group flex aspect-[16/10] w-full flex-col items-start justify-end gap-1.5 rounded-xl border-2 border-dashed border-white/15 p-4 text-left transition-colors hover:border-accent/70 hover:bg-accent/5">
          <span className="flex h-10 w-10 items-center justify-center rounded-full bg-accent/15 text-accent"><UserPlus size={20} aria-hidden /></span>
          <span className="display text-2xl">Create your own</span>
          <span className="text-[13px] leading-snug text-muted">Pick teams and players, or describe how you follow cricket.</span>
        </button>
      </li>
    </ul>
    </div>
    </>
  );
}
