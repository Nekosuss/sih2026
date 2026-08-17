import { useRef, type MouseEvent } from "react";
import anime from "animejs";
import type { CommodityMeta } from "../services/api";
import { useReducedMotion } from "../hooks/useReducedMotion";

interface TabsProps {
  commodities: CommodityMeta[];
  current: string;
  onChange: (key: string) => void;
}

const MAGNETIC_STRENGTH = 0.35;

export function Tabs({ commodities, current, onChange }: TabsProps) {
  const reduceMotion = useReducedMotion();
  const btnRefs = useRef<Record<string, HTMLButtonElement | null>>({});

  function handleMove(key: string, e: MouseEvent<HTMLButtonElement>) {
    if (reduceMotion) return;
    const el = btnRefs.current[key];
    if (!el) return;
    const rect = el.getBoundingClientRect();
    const relX = e.clientX - (rect.left + rect.width / 2);
    const relY = e.clientY - (rect.top + rect.height / 2);
    el.style.transform = `translate(${relX * MAGNETIC_STRENGTH}px, ${relY * MAGNETIC_STRENGTH}px)`;
  }

  function handleLeave(key: string) {
    const el = btnRefs.current[key];
    if (!el) return;
    if (reduceMotion) {
      el.style.transform = "";
      return;
    }
    anime({ targets: el, translateX: 0, translateY: 0, duration: 500, easing: "easeOutElastic(1, 0.5)" });
  }

  return (
    <nav className="tabs" role="tablist" aria-label="Select commodity">
      {commodities.map(({ key, label }) => (
        <button
          key={key}
          ref={(el) => {
            btnRefs.current[key] = el;
          }}
          className="tab"
          role="tab"
          aria-selected={key === current}
          onClick={() => onChange(key)}
          onMouseMove={(e) => handleMove(key, e)}
          onMouseLeave={() => handleLeave(key)}
        >
          {label}
        </button>
      ))}
    </nav>
  );
}
