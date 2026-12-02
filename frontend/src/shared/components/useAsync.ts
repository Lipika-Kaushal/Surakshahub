import { useCallback, useEffect, useRef, useState } from "react";

interface Settled<T> {
  key: string;
  data: T | null;
  error: unknown;
}

/** Minimal data-loading hook. Re-runs when `deps` change or `reload()` is called. */
export function useAsync<T>(load: () => Promise<T>, deps: readonly unknown[] = []) {
  const [tick, setTick] = useState(0);
  const [settled, setSettled] = useState<Settled<T>>({ key: "", data: null, error: null });
  const key = JSON.stringify([deps, tick]);
  const loadRef = useRef(load);

  useEffect(() => {
    loadRef.current = load;
  });

  useEffect(() => {
    let cancelled = false;
    loadRef.current().then(
      (data) => {
        if (!cancelled) setSettled({ key, data, error: null });
      },
      (error: unknown) => {
        if (!cancelled) setSettled((s) => ({ key, data: s.data, error }));
      },
    );
    return () => {
      cancelled = true;
    };
  }, [key]);

  const reload = useCallback(() => setTick((t) => t + 1), []);
  const current = settled.key === key;
  return { data: settled.data, error: current ? settled.error : null, loading: !current, reload };
}
