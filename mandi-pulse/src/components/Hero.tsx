import type { CommodityData } from "../types";

interface HeroProps {
  data: CommodityData | null;
  trackedCount: number;
  spikeWarnings: number;
}

export function Hero({ data, trackedCount, spikeWarnings }: HeroProps) {
  const horizonValue = data
    ? `${data.forecast.length - 1}${data.periodUnit === "month" ? "mo" : "d"}`
    : "—";
  const mapeValue = data?.backtestMape != null ? `±${data.backtestMape}%` : "—";
  const horizonLabel = data ? `${data.label} forecast horizon` : "Forecast horizon";
  const mapeLabel = data ? `${data.label} backtest MAPE` : "Backtest MAPE";

  return (
    <header className="hero">
      <div>
        <div className="eyebrow">
          <span className="dot"></span> Live · 550 price-reporting centres · Dept. of Consumer Affairs
        </div>
        <h1 className="title">
          Read the mandi
          <br />
          <em>before</em> it spikes.
        </h1>
        <p className="sub">
          AI-enabled forecasting for pulses, onion and potato — built to replace ARIMA-only trend
          reading with explainable, multi-factor predictions that support buffer-stock decisions.
        </p>
      </div>
      <div className="hero-stats">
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
