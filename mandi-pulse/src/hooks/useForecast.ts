import { useEffect, useState } from "react";
import type { CommodityData } from "../types";
import { fetchForecast } from "../services/api";

interface ForecastState {
  data: CommodityData | null;
  loading: boolean;
  error: string | null;
}

export function useForecast(key: string) {
  const [state, setState] = useState<ForecastState>({ data: null, loading: true, error: null });
  const [retryToken, setRetryToken] = useState(0);

  useEffect(() => {
    let cancelled = false;
    setState((prev) => ({ data: prev.data, loading: true, error: null }));

    fetchForecast(key)
      .then((data) => {
        if (!cancelled) setState({ data, loading: false, error: null });
      })
      .catch((err: Error) => {
        if (!cancelled) setState((prev) => ({ data: prev.data, loading: false, error: err.message }));
      });

    return () => {
      cancelled = true;
    };
  }, [key, retryToken]);

  const retry = () => setRetryToken((n) => n + 1);

  return { ...state, retry };
}
