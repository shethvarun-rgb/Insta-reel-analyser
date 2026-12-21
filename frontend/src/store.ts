// Browser-side storage: links, parameters, settings and ALL results live in localStorage,
// so they survive a backend (Space) restart.
import { useEffect, useState } from "react";

export function load<T>(key: string, fallback: T): T {
  try {
    const v = localStorage.getItem("ira." + key);
    return v ? (JSON.parse(v) as T) : fallback;
  } catch {
    return fallback;
  }
}

export function save(key: string, value: unknown) {
  try {
    localStorage.setItem("ira." + key, JSON.stringify(value));
  } catch {
    /* storage full or blocked: keep working in memory */
  }
}

export function useStored<T>(key: string, fallback: T) {
  const [v, setV] = useState<T>(() => load(key, fallback));
  useEffect(() => save(key, v), [key, v]);
  return [v, setV] as const;
}
