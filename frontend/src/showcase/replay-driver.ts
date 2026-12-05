"use client";

// Replay driver (M7–M8; stop-at target M7–M8-R), mounted once by the simulation section. The browser holds only (match, position); the backend
// returns the facts revealed up to that position. One request in flight: a newer request aborts the older one, so a
// stale state never lands. A response moves the shared cursor; a cursor change from elsewhere (guide, seek, match
// switch) fetches the state for it. Playback schedules the next step only after the previous state has arrived, timed
// from when the previous step was sent, so the round trip is not added to every interval (M9.2). When the round trip
// is longer than the interval (fast speeds on a distant free host), one update advances the events that are due
// (bounded by MAX_STEP_EVENTS, never past a stop): playback keeps the chosen pace with one request in flight. Alerts
// are unaffected: each fan's feed covers every event since the previous one it saw.

import { useCallback, useEffect, useRef, useState } from "react";
import { api, type ReplayMeta, type ReplayState, type ReplayUnit } from "@/lib/api";
import { errorText } from "@/shared/ui";
import { useWorkspace } from "./store";

const MAX_STEP_EVENTS = 12; // the backend's bound for one step request

export type Driver = {
  meta: ReplayMeta | null; error: string | null;
  step: (unit: ReplayUnit, direction?: "forward" | "back") => void;
  seek: (innings: number, over: number) => void;
};

export function useReplayDriver(): Driver {
  const matchId = useWorkspace((s) => s.matchId);
  const position = useWorkspace((s) => s.position);
  const playing = useWorkspace((s) => s.playing);
  const speed = useWorkspace((s) => s.playSpeed ?? s.speed);
  const replay = useWorkspace((s) => s.replay);
  const [meta, setMeta] = useState<{ id: string; data: ReplayMeta } | null>(null);
  const [error, setError] = useState<string | null>(null);
  const ctrl = useRef<AbortController | null>(null);
  const lastTick = useRef(0);   // when the previous playback step was sent (0: playback just started)
  const owed = useRef(0);       // events due at the chosen speed and not yet requested

  const request = useCallback((path: string, params: Record<string, string | number>) => {
    ctrl.current?.abort();
    if (path !== "step") { lastTick.current = 0; owed.current = 0; }   // a jump restarts the playback pace
    const c = new AbortController();
    ctrl.current = c;
    api<ReplayState>(`/api/replay/${encodeURIComponent(matchId)}/${path}`, params, c.signal)
      .then((s) => {
        if (ctrl.current !== c) return;
        const ws = useWorkspace.getState();
        ws.setReplay(s);
        if (ws.position !== s.position) ws.setPosition(s.position);
        if (ws.playing && (s.is_final || (ws.stopAt !== null && s.position >= ws.stopAt))) ws.setPlaying(false);
        setError(null);
      })
      .catch((e: unknown) => {
        if ((e as Error).name === "AbortError" || ctrl.current !== c) return;
        setError(errorText(e));
        useWorkspace.getState().setPlaying(false);
      });
  }, [matchId]);

  useEffect(() => {
    const c = new AbortController();
    api<ReplayMeta>(`/api/replay/${encodeURIComponent(matchId)}`, {}, c.signal)
      .then((m) => setMeta({ id: matchId, data: m }))
      .catch((e: unknown) => { if ((e as Error).name !== "AbortError") setError(errorText(e)); });
    return () => c.abort();
  }, [matchId]);

  // Cursor moved by someone other than this driver: fetch the state for it.
  useEffect(() => {
    const s = useWorkspace.getState().replay;
    if (!s || s.match_id !== matchId || s.position !== position) request("state", { position });
  }, [matchId, position, request]);

  useEffect(() => () => ctrl.current?.abort(), []);

  const current = replay && replay.match_id === matchId && replay.position === position ? replay : null;
  const step = useCallback((unit: ReplayUnit, direction: "forward" | "back" = "forward", count = 1) => {
    const s = useWorkspace.getState().replay;
    if (s && s.match_id === matchId) request("step", { position: s.position, unit, direction, ...(count > 1 ? { count } : {}) });
  }, [matchId, request]);

  useEffect(() => { lastTick.current = 0; owed.current = 0; }, [playing, speed, matchId]);

  useEffect(() => {
    if (!playing || !current || current.is_final || error) return;
    const since = lastTick.current ? performance.now() - lastTick.current : 0;
    const t = setTimeout(() => {
      const now = performance.now();
      owed.current += lastTick.current ? (now - lastTick.current) / speed : 1;
      lastTick.current = now;
      const { stopAt } = useWorkspace.getState();
      const room = stopAt !== null && stopAt > current.position ? stopAt - current.position : MAX_STEP_EVENTS;
      const n = Math.max(1, Math.min(Math.floor(owed.current), MAX_STEP_EVENTS, room));
      owed.current = Math.max(0, owed.current - n);
      step("event", "forward", n);
    }, Math.max(0, speed - since));
    return () => clearTimeout(t);
  }, [playing, current, speed, step, error]);

  return {
    meta: meta?.id === matchId ? meta.data : null, error, step,
    seek: (innings, over) => request("seek", { innings, over }),
  };
}
