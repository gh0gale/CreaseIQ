"use client";

// Replay driver (M7–M8; stop-at target M7–M8-R), mounted once by the simulation section. The browser holds only (match, position); the backend
// returns the facts revealed up to that position. One request in flight: a newer request aborts the older one, so a
// stale state never lands. A response moves the shared cursor; a cursor change from elsewhere (guide, seek, match
// switch) fetches the state for it. Playback schedules the next step only after the previous state has arrived.

import { useCallback, useEffect, useRef, useState } from "react";
import { api, type ReplayMeta, type ReplayState, type ReplayUnit } from "@/lib/api";
import { errorText } from "@/shared/ui";
import { useWorkspace } from "./store";

export type Driver = {
  meta: ReplayMeta | null; error: string | null;
  step: (unit: ReplayUnit, direction?: "forward" | "back") => void;
  seek: (innings: number, over: number) => void;
};

export function useReplayDriver(): Driver {
  const matchId = useWorkspace((s) => s.matchId);
  const position = useWorkspace((s) => s.position);
  const playing = useWorkspace((s) => s.playing);
  const speed = useWorkspace((s) => s.speed);
  const replay = useWorkspace((s) => s.replay);
  const [meta, setMeta] = useState<{ id: string; data: ReplayMeta } | null>(null);
  const [error, setError] = useState<string | null>(null);
  const ctrl = useRef<AbortController | null>(null);

  const request = useCallback((path: string, params: Record<string, string | number>) => {
    ctrl.current?.abort();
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
  const step = useCallback((unit: ReplayUnit, direction: "forward" | "back" = "forward") => {
    const s = useWorkspace.getState().replay;
    if (s && s.match_id === matchId) request("step", { position: s.position, unit, direction });
  }, [matchId, request]);

  useEffect(() => {
    if (!playing || !current || current.is_final || error) return;
    const t = setTimeout(() => step("event"), speed);
    return () => clearTimeout(t);
  }, [playing, current, speed, step, error]);

  return {
    meta: meta?.id === matchId ? meta.data : null, error, step,
    seek: (innings, over) => request("seek", { innings, over }),
  };
}
