"use client";

// Evaluator workspace state (M7–M8): one shared replay cursor and the evaluator's choices. Per-persona preferences
// and histories stay in features/f1_tracking/personas.ts (one source of truth each); this store holds only
//   matchId, position     the shared replay cursor (every companion reads it)
//   playing, speed        playback
//   active, compare       persona ids shown in the companion(s)
//   mode                  companion | compare | traditional | behind
//   guide                 guided-experience step index (null: free exploration)
//   wide                  companion shown as a wide (desktop) layout instead of a phone-width column
// plus non-persisted runtime data shared with Behind the Intelligence: the replay state at the cursor, and the latest
// feed and explanation responses per persona (read-only copies of what the companions already requested).

import { create } from "zustand";
import { createJSONStorage, persist } from "zustand/middleware";
import type { ExplanationsResponse, FeedResponse, ReplayState } from "@/lib/api";

export type Mode = "companion" | "compare" | "traditional" | "behind";
export const FEATURED = ["1473458", "1473489", "1512772", "1466426"] as const;

type Workspace = {
  matchId: string; position: number; playing: boolean; speed: number;
  active: string; compare: string; mode: Mode; guide: number | null; wide: boolean;
  replay: ReplayState | null;
  feeds: Record<string, FeedResponse>;
  explanations: Record<string, ExplanationsResponse>;
  setMatch: (matchId: string, position?: number) => void;
  setPosition: (position: number) => void;
  setPlaying: (playing: boolean) => void;
  setSpeed: (ms: number) => void;
  setPersonas: (active: string, compare?: string) => void;
  setMode: (mode: Mode) => void;
  setGuide: (step: number | null) => void;
  setWide: (wide: boolean) => void;
  setReplay: (s: ReplayState | null) => void;
  setFeed: (personaId: string, f: FeedResponse) => void;
  setExplanations: (personaId: string, r: ExplanationsResponse) => void;
};

export const useWorkspace = create<Workspace>()(persist((set) => ({
  matchId: FEATURED[0], position: 0, playing: false, speed: 1000,
  active: "aarav", compare: "rajesh", mode: "companion", guide: null, wide: false,
  replay: null, feeds: {}, explanations: {},
  setMatch: (matchId, position = 0) => set((s) => (s.matchId === matchId && s.position === position ? {}
    : { matchId, position, playing: false, replay: s.matchId === matchId ? s.replay : null })),
  setPosition: (position) => set({ position }),
  setPlaying: (playing) => set({ playing }),
  setSpeed: (speed) => set({ speed }),
  setPersonas: (active, compare) => set((s) => ({ active, compare: compare ?? (s.compare === active ? s.active : s.compare) })),
  setMode: (mode) => set({ mode }),
  setGuide: (guide) => set({ guide }),
  setWide: (wide) => set({ wide }),
  setReplay: (replay) => set({ replay }),
  setFeed: (personaId, f) => set((s) => ({ feeds: { ...s.feeds, [personaId]: f } })),
  setExplanations: (personaId, r) => set((s) => ({ explanations: { ...s.explanations, [personaId]: r } })),
}), {
  name: "creaseiq-workspace",
  storage: createJSONStorage(() => sessionStorage),
  partialize: (s) => ({ matchId: s.matchId, position: s.position, speed: s.speed, active: s.active, compare: s.compare,
    mode: s.mode, guide: s.guide, wide: s.wide }),
}));
