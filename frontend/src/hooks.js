import { useCallback, useEffect, useRef, useState } from "react";

/**
 * Poll an async function. Pauses while the browser tab is hidden.
 * `deps` re-triggers an immediate reload (e.g. when a route param changes).
 */
export function usePoll(fn, ms = 3000, deps = []) {
  const [data, setData] = useState(null);
  const [error, setError] = useState(null);
  const [loading, setLoading] = useState(true);
  const saved = useRef(fn);
  saved.current = fn;

  const reload = useCallback(async () => {
    try {
      setData(await saved.current());
      setError(null);
    } catch (e) {
      setError(e.message);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    setLoading(true);
    reload();
    const id = setInterval(() => {
      if (!document.hidden) reload();
    }, ms);
    return () => clearInterval(id);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [ms, reload, ...deps]);

  return { data, error, loading, reload };
}
