"use client";

// F1 persona state (M5). Preferences and every persona's history live in the browser only (sessionStorage, no
// account); the backend is stateless and receives the preferences with each request. History is per persona and per
// match, so personas never share notifications, viewed position or catch-up.
//   since     last position this persona was notified for (null: notify from the next response on)
//   lastSeen  last position this persona viewed (novelty and catch-up baseline)
//   awayFrom  viewed baseline frozen while the persona is away (simulated absence); returning asks for a catch-up
//   unread    notifications delivered since this persona last opened the notification centre (M7–M8)

import { create } from "zustand";
import { createJSONStorage, persist } from "zustand/middleware";
import type { CatchUp, FeedResponse, Notification, Preferences, PresetPersona } from "@/lib/api";

const MAX_TRAY = 30;
const MAX_DELIVERED = 400;

export type History = {
  since: number | null; lastSeen: number | null; awayFrom: number | null; returning: boolean;
  delivered: Record<string, number>; tray: Notification[]; catchUp: CatchUp | null; unread: number;
};
const EMPTY: History = { since: null, lastSeen: null, awayFrom: null, returning: false, delivered: {}, tray: [], catchUp: null, unread: 0 };

export const historyKey = (personaId: string, matchId: string) => `${personaId}:${matchId}`;

type Store = {
  personas: Record<string, Preferences>;
  presets: Record<string, Preferences>;
  order: string[];
  names: Record<string, string>;
  history: Record<string, History>;
  seed: (presets: PresetPersona[]) => void;
  save: (p: Preferences) => void;
  resetPreset: (id: string) => void;
  markRead: (personaId: string, matchId: string) => void;
  setCatchUp: (personaId: string, matchId: string, c: CatchUp | null) => void;
  addCustom: () => string;
  remove: (id: string) => void;
  addNames: (names: Record<string, string>) => void;
  leave: (personaId: string, matchId: string, position: number) => void;
  comeBack: (personaId: string, matchId: string) => void;
  dismissCatchUp: (personaId: string, matchId: string) => void;
  /** asked: the request was the return from an absence (sent while `returning`), so it carries the catch-up. */
  applyFeed: (personaId: string, r: FeedResponse, asked?: boolean) => void;
  resetHistory: (personaId: string, matchId: string) => void;
};

export function requestBody(h: History | undefined, prefs: Preferences, position: number) {
  const hist = h ?? EMPTY;
  const lastSeen = hist.returning ? hist.awayFrom : hist.awayFrom !== null ? null : hist.lastSeen;
  return { preferences: prefs, position, since: hist.since, last_seen: lastSeen !== null && lastSeen < position ? lastSeen : null };
}

export const usePersonas = create<Store>()(persist((set) => ({
  personas: {}, presets: {}, order: [], names: {}, history: {},

  seed: (presets) => set((s) => {
    const personas = { ...s.personas };
    const order = [...s.order];
    for (const p of presets) {
      if (!personas[p.preferences.persona_id]) {
        personas[p.preferences.persona_id] = p.preferences;
        order.push(p.preferences.persona_id);
      }
    }
    return { personas, order, presets: Object.fromEntries(presets.map((p) => [p.preferences.persona_id, p.preferences])),
      names: { ...s.names, ...Object.assign({}, ...presets.map((p) => p.names)) } };
  }),

  save: (p) => set((s) => ({ personas: { ...s.personas, [p.persona_id]: p } })),

  resetPreset: (id) => set((s) => (s.presets[id] ? { personas: { ...s.personas, [id]: s.presets[id] } } : {})),

  markRead: (personaId, matchId) => set((s) => {
    const k = historyKey(personaId, matchId);
    return s.history[k]?.unread ? { history: { ...s.history, [k]: { ...s.history[k], unread: 0 } } } : {};
  }),

  setCatchUp: (personaId, matchId, c) => set((s) => {
    const k = historyKey(personaId, matchId);
    return { history: { ...s.history, [k]: { ...(s.history[k] ?? EMPTY), catchUp: c } } };
  }),

  addCustom: () => {
    const id = `custom-${Date.now().toString(36)}`;
    set((s) => ({
      personas: { ...s.personas, [id]: { persona_id: id, label: "Custom", players: [], teams: [], watchlist: [],
        interests: [], depth: "balanced", alerts: "balanced", event_alerts: {} } },
      order: [...s.order, id],
    }));
    return id;
  },

  remove: (id) => set((s) => {
    const personas = { ...s.personas };
    delete personas[id];
    const history = Object.fromEntries(Object.entries(s.history).filter(([k]) => !k.startsWith(`${id}:`)));
    return { personas, order: s.order.filter((x) => x !== id), history };
  }),

  addNames: (names) => set((s) => ({ names: { ...s.names, ...names } })),

  leave: (personaId, matchId, position) => set((s) => {
    const k = historyKey(personaId, matchId);
    const h = s.history[k] ?? EMPTY;
    return { history: { ...s.history, [k]: { ...h, awayFrom: h.lastSeen ?? position, returning: false } } };
  }),

  comeBack: (personaId, matchId) => set((s) => {
    const k = historyKey(personaId, matchId);
    const h = s.history[k] ?? EMPTY;
    return { history: { ...s.history, [k]: { ...h, returning: h.awayFrom !== null } } };
  }),

  dismissCatchUp: (personaId, matchId) => set((s) => {
    const k = historyKey(personaId, matchId);
    return { history: { ...s.history, [k]: { ...(s.history[k] ?? EMPTY), catchUp: null } } };
  }),

  resetHistory: (personaId, matchId) => set((s) => ({ history: { ...s.history, [historyKey(personaId, matchId)]: EMPTY } })),

  // Applies one feed response to this persona's history: seek back drops later notifications; new notifications
  // are deduplicated against delivered event ids; a return from absence keeps its catch-up until dismissed. Only the
  // response to the return request ends the absence: a response requested while still away that lands after the fan
  // came back must not consume the return, or the catch-up would never be requested (M9.2, seen at 250 ms latency).
  applyFeed: (personaId, r, asked = false) => set((s) => {
    const k = historyKey(personaId, r.match_id);
    const h = s.history[k] ?? EMPTY;
    const pos = r.position;
    const back = h.since !== null && pos < h.since;
    let delivered = back ? Object.fromEntries(Object.entries(h.delivered).filter(([, p]) => p <= pos)) : { ...h.delivered };
    let tray = back ? h.tray.filter((n) => n.position <= pos) : h.tray;
    const fresh: Notification[] = [];
    for (const n of r.notifications ?? []) {
      const items = n.items.filter((i) => !(i.id in delivered));
      if (!items.length) continue;
      items.forEach((i) => { delivered[i.id] = i.position; });
      fresh.push({ ...n, items });
    }
    tray = [...fresh.reverse(), ...tray].slice(0, MAX_TRAY);
    const entries = Object.entries(delivered);
    if (entries.length > MAX_DELIVERED) delivered = Object.fromEntries(entries.sort((a, b) => b[1] - a[1]).slice(0, MAX_DELIVERED));
    const answered = h.returning && asked;
    const away = h.awayFrom !== null && !answered;
    return {
      history: {
        ...s.history,
        [k]: {
          since: pos, delivered, tray,
          unread: back ? 0 : Math.min(MAX_TRAY, (h.unread ?? 0) + fresh.length),
          lastSeen: away ? h.lastSeen : pos,
          awayFrom: away ? Math.min(h.awayFrom ?? pos, pos) : null,
          returning: h.returning && !answered,
          // First visit keeps the match-so-far overview; a return keeps its catch-up until dismissed.
          catchUp: answered || (h.since === null && h.lastSeen === null) ? r.catch_up : back ? null : h.catchUp,
        },
      },
    };
  }),
}), { name: "creaseiq-personas", storage: createJSONStorage(() => sessionStorage) }));
