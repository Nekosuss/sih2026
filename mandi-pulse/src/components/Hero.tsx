import { useLayoutEffect, useRef } from "react";
import anime from "animejs";
import type { CommodityData } from "../types";
import { useReducedMotion } from "../hooks/useReducedMotion";

interface HeroProps {
  data: CommodityData | null;
  trackedCount: number;
  spikeWarnings: number;
}

function Word({ children, italic = false }: { children: string; italic?: boolean }) {
  return (
    <span className="word-mask">
      <span className="word">{italic ? <em>{children}</em> : children}</span>
    </span>
  );
}

export function Hero({ data, trackedCount, spikeWarnings }: HeroProps) {
  const reduceMotion = useReducedMotion();
  const heroRef = useRef<HTMLElement>(null);
  const titleRef = useRef<HTMLHeadingElement>(null);
  const eyebrowRef = useRef<HTMLDivElement>(null);
  const subRef = useRef<HTMLParagraphElement>(null);
  const statsRef = useRef<HTMLDivElement>(null);

  const horizonValue = data
    ? `${data.forecast.length - 1}${data.periodUnit === "month" ? "mo" : "d"}`
    : "—";
  const mapeValue = data?.backtestMape != null ? `±${data.backtestMape}%` : "—";
  const horizonLabel = data ? `${data.label} forecast horizon` : "Forecast horizon";
  const mapeLabel = data ? `${data.label} backtest MAPE` : "Backtest MAPE";

  // Cursor-reactive glow — cheap, no anime.js needed, just a CSS var a mousemove listener drives.
  useLayoutEffect(() => {
    const hero = heroRef.current;
    if (!hero) return;
    function handleMove(e: MouseEvent) {
      const rect = hero!.getBoundingClientRect();
      hero!.style.setProperty("--mx", `${((e.clientX - rect.left) / rect.width) * 100}%`);
      hero!.style.setProperty("--my", `${((e.clientY - rect.top) / rect.height) * 100}%`);
    }
    hero.addEventListener("mousemove", handleMove);
    return () => hero.removeEventListener("mousemove", handleMove);
  }, []);

  // Entrance choreography, once, on mount — useLayoutEffect so the hidden starting state
  // is applied before the browser paints (no flash of fully-visible-then-hidden text).
  useLayoutEffect(() => {
    if (reduceMotion) return;
    const eyebrow = eyebrowRef.current;
    const sub = subRef.current;
    const words = titleRef.current?.querySelectorAll<HTMLElement>(".word");
    const stats = statsRef.current?.querySelectorAll<HTMLElement>(".hero-stat");

    if (eyebrow) eyebrow.style.opacity = "0";
    if (sub) sub.style.opacity = "0";
    words?.forEach((w) => (w.style.transform = "translateY(115%)"));
    stats?.forEach((s) => (s.style.opacity = "0"));

    anime({ targets: eyebrow, opacity: [0, 1], translateY: [8, 0], duration: 500, easing: "easeOutQuad" });
    anime({
      targets: words ? Array.from(words) : [],
      translateY: ["115%", "0%"],
      duration: 850,
      delay: anime.stagger(55, { start: 200 }),
      easing: "easeOutExpo",
    });
    anime({ targets: sub, opacity: [0, 1], translateY: [12, 0], duration: 650, delay: 900, easing: "easeOutCubic" });
    anime({
      targets: stats ? Array.from(stats) : [],
      opacity: [0, 1],
      translateX: [18, 0],
      duration: 600,
      delay: anime.stagger(80, { start: 1050 }),
      easing: "easeOutCubic",
    });
  }, [reduceMotion]);

  return (
    <header className="hero" ref={heroRef}>
      <div className="hero-glow" aria-hidden="true"></div>
      <div className="hero-copy">
        <div className="eyebrow" ref={eyebrowRef}>
          <span className="dot"></span> Live · 550 price-reporting centres · Dept. of Consumer Affairs
        </div>
        <h1 className="title" ref={titleRef}>
          <Word>Read</Word> <Word>the</Word> <Word>mandi</Word>
          <br />
          <Word italic>before</Word> <Word>it</Word> <Word>spikes.</Word>
        </h1>
        <p className="sub" ref={subRef}>
          AI-enabled forecasting for pulses, onion and potato — built to replace ARIMA-only trend
          reading with explainable, multi-factor predictions that support buffer-stock decisions.
        </p>
      </div>
      <div className="hero-stats" ref={statsRef}>
        <div className="hero-stat">
          <span className="num">{trackedCount}</span>
          <span className="label">Commodities tracked</span>
        </div>
        <div className="hero-stat">
          <span className="num">{horizonValue}</span>
          <span className="label">{horizonLabel}</span>
        </div>
        <div className="hero-stat">
          <span className="num">{mapeValue}</span>
          <span className="label">{mapeLabel}</span>
        </div>
        <div className="hero-stat">
          <span className="num">{spikeWarnings}</span>
          <span className="label">Active spike warnings</span>
        </div>
      </div>
    </header>
  );
}
