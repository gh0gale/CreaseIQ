"use client";

// Latest-wins request hook that cannot starve. A new key never aborts the request in flight: when that request
// finishes, the hook fires once more for the newest key (intermediate keys are skipped). During fast playback the
// view therefore updates at the pace of the backend instead of waiting for playback to pause (the M4 debounce did).

import { useEffect, useRef, useState } from "react";

export type Latest<T> = { data: T | null; key: string | null; error: string | null; busy: boolean; retry: () => void };

export function useLatest<T>(key: string | null, load: (key: string) => Promise<T>): Latest<T> {
  const [state, setState] = useState<Omit<Latest<T>, "retry">>({ data: null, key: null, error: null, busy: false });
  const [attempt, setAttempt] = useState(0);   // retry: request the current key again after a failure
  const busy = useRef(false);
  const pending = useRef<string | null>(null);
  const loader = useRef(load);
  const alive = useRef(true);

  useEffect(() => {
    loader.current = load;
  });

  useEffect(() => {
    alive.current = true;
    return () => { alive.current = false; };
  }, []);

  useEffect(() => {
    if (key === null) return;
    pending.current = key;
    const run = () => {
      if (busy.current || pending.current === null || !alive.current) return;
      const k = pending.current;
      pending.current = null;
      busy.current = true;
      setState((s) => ({ ...s, busy: true }));
      loader.current(k)
        .then((data) => { if (alive.current) setState({ data, key: k, error: null, busy: false }); })
        .catch((e: unknown) => {
          if (alive.current) setState((s) => ({ ...s, error: e instanceof Error ? e.message : "Request failed", busy: false }));
        })
        .finally(() => { busy.current = false; run(); });
    };
    run();
  }, [key, attempt]);

  return { ...state, retry: () => setAttempt((n) => n + 1) };
}
