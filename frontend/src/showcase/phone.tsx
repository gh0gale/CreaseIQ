"use client";

// Phone frame (M7–M8-R, revised R2): a realistic device around the working app (never a screenshot). The app inside
// uses the site's own dark design; the device itself is light titanium so it stands out on the dark page. Framed sizes
// (640 px and up) are driven by the viewport height so the whole simulation fits one screen below the navigation
// (globals.css: .phone-lg, .phone-md). The screen is a positioned container, so in-app screens, the notification banner
// and the walkthrough spotlight stay inside it. Below 640 px (M9.4) there is no device at all: on a real phone the app is
// the page, so the screen has no fixed height and no inner scroll (the page scrolls; header, alert and tab bar stick),
// and detail screens cover the viewport.

import { type ReactNode, type RefObject, useEffect, useRef, useState } from "react";
import { BatteryFull, Signal, Wifi } from "lucide-react";
import { spotSelector, useWorkspace } from "./store";

function StatusBar() {
  return (
    <div className="relative hidden h-9 shrink-0 items-center justify-between bg-panel px-7 text-[12px] font-semibold text-fg sm:flex" aria-hidden>
      <span>7:30</span>
      <span className="absolute left-1/2 top-2 h-[24px] w-[92px] -translate-x-1/2 rounded-full bg-black" />
      <span className="flex items-center gap-1"><Signal size={13} /><Wifi size={13} /><BatteryFull size={16} /></span>
    </div>
  );
}

type Box = { x: number; y: number; w: number; h: number };

/** Fallback targets (after the first in "a|b") are only used once the first has had this long to appear. */
const FALLBACK_MS = 2500;
/** Stop bringing a target into view once it has been seen this many ticks, so the fan can scroll away freely. */
const SETTLED_TICKS = 3;


/** Walkthrough spotlight: rings the app element named by the current step and scrolls it into view inside the app,
 * never the page. Re-measured while active, since the app re-renders as the replay moves. Readiness is bounded: a
 * target inside the fan's feed counts only once that feed matches the replay position, so the ring never lands on a
 * card from the previous moment while the new one loads. */
export function TourSpot({ screen }: { screen: RefObject<HTMLDivElement | null> }) {
  const spot = useWorkspace((s) => s.spot);
  const [box, setBox] = useState<Box | null>(null);
  useEffect(() => {
    if (!spot) return;
    const started = Date.now();
    let seen = 0;
    let last = "";
    // A step may name several targets ("banner|bell"): the first one actually visible wins, so an alert is ringed while
    // its banner shows and the bell afterwards. A target that is gone, scrolled out or covered (another tab, an open
    // screen) is not ringed, so the ring never points at something the fan cannot see.
    const tick = () => {
      const root = screen.current;
      const position = String(useWorkspace.getState().position);
      let b: Box | null = null;
      for (const [k, name] of spot.split("|").entries()) {
        if (k > 0 && Date.now() - started < FALLBACK_MS) break;
        const el = root?.querySelector<HTMLElement>(spotSelector(name));
        if (!root || !el) continue;
        const feedAt = el.closest<HTMLElement>("[data-feed-position]")?.dataset.feedPosition;
        if (feedAt !== undefined && feedAt !== position) continue;
        const inner = el.closest<HTMLElement>("[data-app-scroll]");
        // Below 640 px the app does not scroll inside itself: the page does (the view between the sticky remote and the
        // walkthrough dock). Bring the target into that view once, when the step starts.
        const sc = inner && root.contains(inner) && inner.scrollHeight > inner.clientHeight + 1 ? inner : null;
        if (!sc && inner && seen < SETTLED_TICKS) {
          const r = el.getBoundingClientRect();
          const top = 90, bottom = window.innerHeight - (parseFloat(getComputedStyle(document.documentElement).getPropertyValue("--dock-h")) || 0) - 60;
          if (r.top < top || r.top > bottom) { seen = 0; window.scrollBy({ top: r.top - top - 16, behavior: "smooth" }); }
          else seen += 1;
        }
        if (seen < SETTLED_TICKS && sc) {
          const r = el.getBoundingClientRect(), c = sc.getBoundingClientRect();
          // Scroll only when the target's top is out of sight; a target that starts in view stays where it is, so the
          // score above it (two-phone views) is not scrolled away.
          if (r.top < c.top || r.top > c.bottom - 90) { seen = 0; sc.scrollTo({ top: sc.scrollTop + r.top - c.top - 16, behavior: "smooth" }); }
          else seen += 1;
        }
        // Clip to the visible part of the app's scroll area so the ring never runs over the tab bar.
        const r = el.getBoundingClientRect(), o = root.getBoundingClientRect();
        const view = sc?.getBoundingClientRect();
        const top = view ? Math.max(r.top, view.top + 6) : r.top, bottom = view ? Math.min(r.bottom, view.bottom - 6) : r.bottom;
        if (bottom - top < 12) continue;
        const hit = document.elementFromPoint(r.left + r.width / 2, (top + bottom) / 2);
        if (!hit || !(el.contains(hit) || hit.contains(el))) continue;
        b = { x: r.left - o.left, y: top - o.top, w: r.width, h: bottom - top };
        break;
      }
      const key = b ? Object.values(b).map(Math.round).join(",") : "none";
      if (key !== last) { last = key; setBox(b); }
    };
    const first = setTimeout(tick, 0);
    const id = setInterval(tick, 200);
    return () => { clearTimeout(first); clearInterval(id); };
  }, [spot, screen]);
  if (!spot || !box) return null;
  const below = box.y < 70;
  return (
    <>
      <div className="pointer-events-none absolute z-50 rounded-2xl border-[3px] border-accent transition-all duration-300 [animation:spot-pulse_1.6s_ease-in-out_infinite]"
        style={{ left: box.x - 5, top: box.y - 5, width: box.w + 10, height: box.h + 10 }} aria-hidden />
      <span className="tag pointer-events-none absolute z-50 rounded-full bg-accent px-2.5 py-1 text-[12px] text-white shadow-lg transition-all duration-300"
        style={{ left: Math.max(8, box.x), top: below ? box.y + box.h + 12 : box.y - 34 }} aria-hidden>{below ? "▲" : "▼"} Look here</span>
    </>
  );
}

/** size "lg": one phone, the main stage; "md": two phones side by side. */
export default function PhoneFrame({ children, label, size = "lg" }: { children: ReactNode; label: string; size?: "lg" | "md" }) {
  const screen = useRef<HTMLDivElement>(null);
  return (
    <figure className={`w-full ${size === "lg" ? "phone-lg" : "phone-md"} sm:shrink-0`} aria-label={label}>
      <div className="relative sm:rounded-[3.1rem] sm:bg-gradient-to-br sm:from-[#eef0f4] sm:via-[#aeb3bd] sm:to-[#6f7480] sm:p-[4px] sm:shadow-[0_40px_90px_-30px_rgba(255,90,31,0.5),0_0_0_1px_rgba(255,255,255,0.15)]">
        <span className="absolute -left-[3px] top-28 hidden h-8 w-[3px] rounded-l bg-[#9ea3ad] sm:block" aria-hidden />
        <span className="absolute -left-[3px] top-44 hidden h-14 w-[3px] rounded-l bg-[#9ea3ad] sm:block" aria-hidden />
        <span className="absolute -right-[3px] top-36 hidden h-20 w-[3px] rounded-r bg-[#9ea3ad] sm:block" aria-hidden />
        <div className="sm:rounded-[2.9rem] sm:bg-black sm:p-[7px]">
          <div ref={screen} className={`phone-screen ${size === "md" ? "phone-compact" : ""} relative flex flex-col bg-bg sm:h-[84dvh] sm:min-h-[560px] sm:overflow-hidden sm:rounded-[2.45rem]`}>
            <StatusBar />
            <div className="relative min-h-0 flex-1">{children}</div>
            <div className="hidden h-6 shrink-0 items-center justify-center bg-panel sm:flex" aria-hidden><span className="h-1 w-32 rounded-full bg-fg/80" /></div>
            <TourSpot screen={screen} />
          </div>
        </div>
      </div>
    </figure>
  );
}
