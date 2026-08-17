import { useEffect, useRef } from "react";
import anime from "animejs";
import { useReducedMotion } from "../hooks/useReducedMotion";
import type { TickerEntry } from "../services/api";

interface TickerProps {
  entries: TickerEntry[];
}

export function Ticker({ entries }: TickerProps) {
  const reduceMotion = useReducedMotion();
  const priceRefs = useRef<(HTMLSpanElement | null)[]>([]);

  const items = [...entries, ...entries]; // duplicate for seamless loop

  useEffect(() => {
    if (reduceMotion) return;

    const interval = setInterval(() => {
      const chips = priceRefs.current.filter(Boolean) as HTMLSpanElement[];
      if (!chips.length) return;
      const el = chips[Math.floor(Math.random() * chips.length)];
      anime({
        targets: el,
        rotateX: [
          { value: 90, duration: 150, easing: "easeInQuad" },
          { value: 0, duration: 150, easing: "easeOutQuad" },
        ],
      });
    }, 1400);

    return () => clearInterval(interval);
  }, [reduceMotion, entries.length]);

  return (
    <div className="ticker-wrap" aria-hidden="true">
      <div className="ticker-track">
        {items.map((d, i) => (
          <div className="ticker-chip" key={`${d.key}-${i}`}>
            <span className="name">{d.label}</span>
            <span
              className="price"
              ref={(el) => {
                priceRefs.current[i] = el;
              }}
            >
              {d.unit === "₹/kg" ? `₹${d.price.toFixed(1)}` : d.price}
            </span>
            <span className={`delta ${d.up ? "up" : "down"}`}>{d.deltaPct.toFixed(1)}%</span>
          </div>
        ))}
      </div>
    </div>
  );
}
