import { useCallback, useEffect, useRef, useState } from "react";
import { ApiError } from "../api/client";

export interface Resource<T> {
  data: T | null;
  error: ApiError | null;
  /** True only for the first load, so skeletons show once and refreshes never move the layout. */
  loading: boolean;
  /** True while a refresh is running and old data is still on screen. */
  refreshing: boolean;
  reload: () => void;
}

/**
 * Fetches on mount and whenever `deps` change. Keeps the previous data on screen while refreshing.
 * `fetcher` is read through a ref so callers can pass an inline function.
 */
export function useResource<T>(fetcher: () => Promise<T>, deps: readonly unknown[]): Resource<T> {
  const [state, setState] = useState<{ data: T | null; error: ApiError | null; loading: boolean; refreshing: boolean }>({
    data: null, error: null, loading: true, refreshing: false,
  });
  const fetchRef = useRef(fetcher);
  fetchRef.current = fetcher;
  const [nonce, setNonce] = useState(0);
  const reload = useCallback(() => setNonce((n) => n + 1), []);

  useEffect(() => {
    let cancelled = false;
    setState((s) => ({ ...s, error: null, refreshing: s.data !== null, loading: s.data === null }));
    fetchRef.current().then(
      (data) => { if (!cancelled) setState({ data, error: null, loading: false, refreshing: false }); },
      (err: unknown) => {
        if (cancelled) return;
        const e = err instanceof ApiError ? err : new ApiError(0, "Something went wrong. Try again.");
        setState((s) => ({ ...s, error: e, loading: false, refreshing: false }));
      },
    );
    return () => { cancelled = true; };
    // eslint-disable-next-line react-hooks/exhaustive-deps -- `deps` is the caller's explicit trigger list
  }, [...deps, nonce]);

  return { ...state, reload };
}
