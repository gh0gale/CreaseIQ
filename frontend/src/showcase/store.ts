"use client";

// Evaluator workspace state (M7–M8, M7–M8-R): one shared replay cursor and the evaluator's choices. Per-persona
// preferences and histories stay in features/f1_tracking/personas.ts (one source of truth each); this store holds only
//   matchId, position     the shared replay cursor (every phone reads it)
//   playing, speed        playback; stopAt pauses playback when the cursor reaches it ("play to this moment");
//                         playSpeed is that run's own pace (the walkthrough's), so the visitor's chosen speed is kept
//   active, compare       persona ids shown in the phone(s)
//   mode                  single | compare | traditional | stream
//   guide, tour           guided-demo step index (null: free exploration) and which tour: full walkthrough or quick highlights
//   behind                Behind the Intelligence section expanded
//   spot, appTab          walkthrough only (not persisted): the app element to highlight, and a tab to open in the app
// plus non-persisted runtime data shared with Behind the Intelligence: the replay state at the cursor, and the latest
// feed and explanation responses per persona (read-only copies of what the phones already requested).

import { create } from "zustand";
import { createJSONStorage, persist } from "zustand/middleware";
import type { ExplanationsResponse, FeedResponse, ReplayState } from "@/lib/api";

export type Mode = "single" | "compare" | "traditional" | "stream";

/** CSS selector for one walkthrough spot target: "name" or "name#ref" (data-ref contains ref: a notification, candidate
 * or player id). */
export const spotSelector = (target: string) => {
  const [name, ref] = target.split("#");
  return `[data-tour="${name}"]${ref ? `[data-ref*="${ref}"]` : ""}`;
};
export type Tour = "full" | "quick";
export const FEATURED = ["1473458", "1473489", "1512772", "1466426"] as const;

type Workspace = {
  matchId: string; position: number; playing: boolean; speed: number; stopAt: number | null; playSpeed: number | null;
  active: string; compare: string; mode: Mode; guide: number | null; tour: Tour; behind: boolean;
  spot: string | null; appTab: { tab: string; seq: number } | null;
  replay: ReplayState | null;
  feeds: Record<string, FeedResponse>;
  explanations: Record<string, ExplanationsResponse>;
  setMatch: (matchId: string, position?: number) => void;
  setPosition: (position: number) => void;
  setPlaying: (playing: boolean) => void;
  playTo: (position: number, speed?: number) => void;
  setSpeed: (ms: number) => void;
  setPersonas: (active: string, compare?: string) => void;
  setMode: (mode: Mode) => void;
  setGuide: (step: number | null) => void;
  setTour: (tour: Tour) => void;
  setBehind: (open: boolean) => void;
  setSpot: (spot: string | null) => void;
  showTab: (tab: string) => void;
  setReplay: (s: ReplayState | null) => void;
  setFeed: (personaId: string, f: FeedResponse) => void;
  setExplanations: (personaId: string, r: ExplanationsResponse) => void;
};

export const useWorkspace = create<Workspace>()(persist((set) => ({
  matchId: FEATURED[0], position: 0, playing: false, speed: 1000, stopAt: null, playSpeed: null,
  active: "aarav", compare: "rajesh", mode: "stream", guide: null, tour: "full", behind: false,
  spot: null, appTab: null, replay: null, feeds: {}, explanations: {},
  setMatch: (matchId, position = 0) => set((s) => (s.matchId === matchId && s.position === position ? {}
    : { matchId, position, playing: false, stopAt: null, playSpeed: null, replay: s.matchId === matchId ? s.replay : null })),
  setPosition: (position) => set({ position }),
  setPlaying: (playing) => set({ playing, stopAt: null, playSpeed: null }),
  playTo: (position, speed) => set({ playing: true, stopAt: position, playSpeed: speed ?? null }),
  setSpeed: (speed) => set({ speed, playSpeed: null }),
  setPersonas: (active, compare) => set((s) => ({ active, compare: compare ?? (s.compare === active ? s.active : s.compare) })),
  setMode: (mode) => set({ mode }),
  setGuide: (guide) => set(guide === null ? { guide, spot: null } : { guide }),
  setTour: (tour) => set({ tour }),
  setBehind: (behind) => set({ behind }),
  setSpot: (spot) => set({ spot }),
  showTab: (tab) => set((s) => ({ appTab: { tab, seq: (s.appTab?.seq ?? 0) + 1 } })),
  setReplay: (replay) => set({ replay }),
  setFeed: (personaId, f) => set((s) => ({ feeds: { ...s.feeds, [personaId]: f } })),
  setExplanations: (personaId, r) => set((s) => ({ explanations: { ...s.explanations, [personaId]: r } })),
}), {
  name: "creaseiq-workspace-r",
  storage: createJSONStorage(() => sessionStorage),
  partialize: (s) => ({ matchId: s.matchId, position: s.position, speed: s.speed, active: s.active, compare: s.compare,
    mode: s.mode, guide: s.guide, tour: s.tour }),
}));
