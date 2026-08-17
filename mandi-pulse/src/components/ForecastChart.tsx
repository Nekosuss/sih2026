import { useEffect, useRef, useState } from "react";
import anime from "animejs";
import type { CommodityData } from "../types";
import { useReducedMotion } from "../hooks/useReducedMotion";
import { addPeriod, formatShortDate } from "../lib/dates";

const W = 720;
const H = 280;
const padL = 34;
const padR = 12;
const padT = 14;
const padB = 26;
const plotW = W - padL - padR;
const plotH = H - padT - padB;

interface HitPoint {
  x: number;
  y: number;
  isForecast: boolean;
  periodLabel: string;
  dateLabel: string | null;
  value: number;
}

interface Geometry {
  gridLines: { y: number; label: string }[];
  histPath: string;
  forePath: string;
  bandPath: string;
  arimaPath: string | null;
  todayPoint: { x: number; y: number };
  spikePoint: { x: number; y: number } | null;
  hitPoints: HitPoint[];
}

function computeGeometry(d: CommodityData): Geometry {
  const histLen = d.hist.length;
  const foreLen = d.forecast.length;
  const totalPts = histLen + foreLen - 1; // forecast[0] === hist[last]

  const allVals = d.hist.concat(
    d.forecast,
    d.forecast.map((v) => v + d.band),
    d.forecast.map((v) => v - d.band),
    d.arimaForecast ?? []
  );
  const min = Math.min(...allVals) * 0.95;
  const max = Math.max(...allVals) * 1.05;

  const x = (i: number) => padL + (i / totalPts) * plotW;
  const y = (v: number) => padT + plotH - ((v - min) / (max - min)) * plotH;

  const gridLines = Array.from({ length: 5 }, (_, g) => {
    const gy = padT + (g / 4) * plotH;
    const val = max - (g / 4) * (max - min);
    return { y: gy, label: val.toFixed(0) };
  });

  let histPath = "";
  d.hist.forEach((v, i) => {
    histPath += (i === 0 ? "M" : "L") + x(i) + "," + y(v) + " ";
  });

  let forePath = "";
  d.forecast.forEach((v, i) => {
    const idx = histLen - 1 + i;
    forePath += (i === 0 ? "M" : "L") + x(idx) + "," + y(v) + " ";
  });

  let arimaPath: string | null = null;
  if (d.arimaForecast) {
    let path = "";
    d.arimaForecast.forEach((v, i) => {
      const idx = histLen - 1 + i;
      path += (i === 0 ? "M" : "L") + x(idx) + "," + y(v) + " ";
    });
    arimaPath = path;
  }

  let bandTop = "";
  d.forecast.forEach((v, i) => {
    const idx = histLen - 1 + i;
    bandTop += (i === 0 ? "M" : "L") + x(idx) + "," + y(v + d.band) + " ";
  });
  let bandBot = "";
  for (let i = d.forecast.length - 1; i >= 0; i--) {
    const idx = histLen - 1 + i;
    bandBot += "L" + x(idx) + "," + y(d.forecast[i] - d.band) + " ";
  }
  const bandPath = bandTop + bandBot + "Z";

  const todayPoint = { x: x(histLen - 1), y: y(d.hist[histLen - 1]) };

  const spikePoint =
    d.risk >= 65 ? { x: x(totalPts), y: y(d.forecast[d.forecast.length - 1]) } : null;

  const unit = d.periodUnit ?? "day";
  const unitLabel = unit === "month" ? "Month" : "Day";
  const allSeries = d.hist.concat(d.forecast.slice(1));
  const hitPoints: HitPoint[] = allSeries.map((v, i) => {
    const isForecast = i >= histLen - 1;
    const offset = isForecast ? i - (histLen - 1) : -(histLen - 1 - i);
    const periodLabel = `${unitLabel} ${offset >= 0 ? "+" : ""}${offset}`;
    const dateLabel = d.asOfDate ? formatShortDate(addPeriod(d.asOfDate, offset, unit)) : null;
    return { x: x(i), y: y(v), isForecast, periodLabel, dateLabel, value: v };
  });

  return { gridLines, histPath, forePath, bandPath, arimaPath, todayPoint, spikePoint, hitPoints };
}

interface TooltipState {
  visible: boolean;
  left: number;
  top: number;
  date: string;
  price: string;
}

const tooltipHidden: TooltipState = { visible: false, left: 0, top: 0, date: "", price: "" };

interface ForecastChartProps {
  data: CommodityData;
}

export function ForecastChart({ data }: ForecastChartProps) {
  const reduceMotion = useReducedMotion();
  const svgRef = useRef<SVGSVGElement>(null);
  const histRef = useRef<SVGPathElement>(null);
  const foreRef = useRef<SVGPathElement>(null);
  const bandRef = useRef<SVGPathElement>(null);
  const arimaRef = useRef<SVGPathElement>(null);
  const todayRef = useRef<SVGCircleElement>(null);
  const [tooltip, setTooltip] = useState<TooltipState>(tooltipHidden);

  const geo = computeGeometry(data);

  useEffect(() => {
    const histEl = histRef.current;
    const foreEl = foreRef.current;
    const bandEl = bandRef.current;
    const todayEl = todayRef.current;
    if (!histEl || !foreEl || !bandEl || !todayEl) return;

    if (reduceMotion) return;

    [histEl, foreEl].forEach((path) => {
      const len = path.getTotalLength();
      path.style.strokeDasharray = `${len}`;
      path.style.strokeDashoffset = `${len}`;
    });
    bandEl.style.opacity = "0";

    anime({
      targets: histEl,
      strokeDashoffset: [anime.setDashoffset, 0],
      duration: 900,
      easing: "easeInOutSine",
    });
    anime({
      targets: foreEl,
      strokeDashoffset: [anime.setDashoffset, 0],
      duration: 900,
      delay: 300,
      easing: "easeInOutSine",
      complete: () => {
        foreEl.style.strokeDasharray = "6 5";
        foreEl.style.strokeDashoffset = "0";
      },
    });
    anime({ targets: bandEl, opacity: [0, 1], duration: 700, delay: 900, easing: "easeOutSine" });
    anime({ targets: todayEl, scale: [0, 1], duration: 500, delay: 1200, easing: "easeOutBack" });

    const arimaEl = arimaRef.current;
    if (arimaEl) {
      arimaEl.style.opacity = "0";
      anime({ targets: arimaEl, opacity: [0, 0.85], duration: 600, delay: 1400, easing: "easeOutSine" });
    }
  }, [data, reduceMotion]);

  function showTooltip(point: HitPoint) {
    const svg = svgRef.current;
    if (!svg) return;
    const rect = svg.getBoundingClientRect();
    const left = (point.x / W) * rect.width;
    const top = (point.y / H) * rect.height;
    const priceText = `${data.unit === "₹/kg" ? "₹" : ""}${point.value.toFixed(1)} ${data.unit}`;
    setTooltip({
      visible: true,
      left,
      top,
      date: point.dateLabel ? `${point.periodLabel} · ${point.dateLabel}` : point.periodLabel,
      price: priceText,
    });
  }

  function hideTooltip() {
    setTooltip(tooltipHidden);
  }

  return (
    <div className="chart-wrap">
      <svg
        id="forecastSvg"
        ref={svgRef}
        viewBox={`0 0 ${W} ${H}`}
        preserveAspectRatio="none"
        role="img"
        aria-labelledby="chartTitle chartDesc"
      >
        {geo.gridLines.map((g, i) => (
          <g key={i}>
            <line x1={padL} x2={W - padR} y1={g.y} y2={g.y} className="grid-line" />
            <text x={4} y={g.y + 4} className="axis-label">
              {g.label}
            </text>
          </g>
        ))}

        <path ref={bandRef} d={geo.bandPath} className="band-area" />
        <path ref={histRef} d={geo.histPath} className="line-hist" />
        {geo.arimaPath && <path ref={arimaRef} d={geo.arimaPath} className="line-arima" />}
        <path ref={foreRef} d={geo.forePath} className="line-fore" />

        <circle ref={todayRef} cx={geo.todayPoint.x} cy={geo.todayPoint.y} r={4.5} className="dot-today" />

        {geo.spikePoint && (
          <circle cx={geo.spikePoint.x} cy={geo.spikePoint.y} r={5} className="dot-spike" />
        )}

        {geo.hitPoints.map((p, i) => (
          <circle
            key={i}
            cx={p.x}
            cy={p.y}
            r={10}
            fill="transparent"
            style={{ cursor: "pointer" }}
            onMouseEnter={() => showTooltip(p)}
            onMouseLeave={hideTooltip}
          />
        ))}
      </svg>
      <div
        className="chart-tooltip"
        style={{ left: tooltip.left, top: tooltip.top, opacity: tooltip.visible ? 1 : 0 }}
      >
        <span className="t-date">{tooltip.date}</span>
        <span className="t-price">{tooltip.price}</span>
      </div>
    </div>
  );
}
