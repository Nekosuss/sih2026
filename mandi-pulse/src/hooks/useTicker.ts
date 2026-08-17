import { useEffect, useState } from "react";
import { fetchTicker, type TickerEntry } from "../services/api";

const POLL_MS = 30_000;

export function useTicker() {
  const [entries, setEntries] = useState<TickerEntry[]>([]);

  useEffect(() => {
    let cancelled = false;

    const load = () => {
      fetchTicker()
        .then((data) => {
          if (!cancelled) setEntries(data);
        })
        .catch(() => {
          // ticker is decorative; a failed poll just keeps the last known prices
        });
    };

    load();
    const interval = setInterval(load, POLL_MS);
    return () => {
      cancelled = true;
      clearInterval(interval);
    };
  }, []);

  return entries;
}
