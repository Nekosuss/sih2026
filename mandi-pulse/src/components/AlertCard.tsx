import { useEffect, useRef } from "react";
import anime from "animejs";
import type { CommodityData } from "../types";
import { useReducedMotion } from "../hooks/useReducedMotion";

interface AlertCardProps {
  data: CommodityData;
}

function riskPillClass(risk: number) {
  if (risk >= 65) return "vermilion";
  if (risk >= 40) return "gold";
  return "moong";
}

export function AlertCard({ data }: AlertCardProps) {
  const reduceMotion = useReducedMotion();
  const fillRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const fill = fillRef.current;
    if (!fill) return;

    fill.style.width = "0%";
    const raf = requestAnimationFrame(() => {
      if (reduceMotion) {
        fill.style.width = data.risk + "%";
        return;
      }
      anime({ targets: fill, width: data.risk + "%", duration: 900, easing: "easeOutCubic" });
    });

    return () => cancelAnimationFrame(raf);
  }, [data, reduceMotion]);

  return (
    <section className="panel alert-card" aria-labelledby="alertTitle">
      <div className="panel-head">
        <div>
          <h2 className="panel-title" id="alertTitle">
            Early warning
          </h2>
        </div>
        <span className={`pill ${riskPillClass(data.risk)}`}>{data.riskLabel}</span>
      </div>
      <p className="alert-headline" dangerouslySetInnerHTML={{ __html: data.alertHeadline }} />
      <p>{data.alertBody}</p>
      <div className="alert-meter">
        <div className="alert-meter-fill" ref={fillRef}></div>
      </div>
      <div className="alert-meter-labels">
        <span>Stable</span>
        <span>Watch</span>
        <span>Spike likely</span>
      </div>
    </section>
  );
}
