import { useEffect, useRef } from "react";
import anime from "animejs";
import type { CommodityData } from "../types";
import { useReducedMotion } from "../hooks/useReducedMotion";

interface FactorsPanelProps {
  data: CommodityData;
}

export function FactorsPanel({ data }: FactorsPanelProps) {
  const reduceMotion = useReducedMotion();
  const barRefs = useRef<(HTMLDivElement | null)[]>([]);

  const maxVal = Math.max(...data.factors.map((f) => f.val));

  useEffect(() => {
    const bars = barRefs.current.filter(Boolean) as HTMLDivElement[];
    bars.forEach((bar, i) => {
      const val = data.factors[i].val;
      const pct = (val / maxVal) * 100;
      if (reduceMotion) {
        bar.style.width = pct + "%";
        return;
      }
      bar.style.width = "0%";
      anime({
        targets: bar,
        width: pct + "%",
        duration: 800,
        delay: anime.stagger(90),
        easing: "easeOutCubic",
      });
    });
  }, [data, maxVal, reduceMotion]);

  return (
    <section className="panel factors-panel" aria-labelledby="factorsTitle">
      <div className="panel-head">
        <div>
          <h2 className="panel-title" id="factorsTitle">
            Why this forecast — major price drivers
          </h2>
          <p className="panel-desc">Relative contribution of each factor to the forecasted price movement</p>
        </div>
        <span className="pill moong">SHAP-based attribution</span>
      </div>
      <div>
        {data.factors.map((f, i) => (
          <div className="factor-row" key={f.name}>
            <div className="factor-name">
              {f.name}
              <span className="factor-desc">{f.desc}</span>
            </div>
            <div className="factor-bar-track">
              <div
                className={`factor-bar-fill ${f.dir}`}
                ref={(el) => {
                  barRefs.current[i] = el;
                }}
              ></div>
            </div>
            <div className={`factor-val ${f.dir}`}>
              {f.dir === "pos" ? "+" : "−"}
              {f.val}%
            </div>
          </div>
        ))}
      </div>
    </section>
  );
}
