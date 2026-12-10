import { useEffect, useRef } from "react";

/** Run `fn` every `ms` while `enabled`; always uses the latest `fn`. */
export function usePolling(fn: () => void, ms: number, enabled: boolean) {
  const ref = useRef(fn);
  ref.current = fn;
  useEffect(() => {
    if (!enabled) return;
    const t = setInterval(() => ref.current(), ms);
    return () => clearInterval(t);
  }, [ms, enabled]);
}

export function fmtDuration(ms: number | undefined | null, digits = 1) {
  if (ms == null) return null;
  return ms < 1000 ? `${ms}ms` : `${(ms / 1000).toFixed(digits)}s`;
}
