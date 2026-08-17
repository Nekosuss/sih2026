export function Hero() {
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
          <span className="num">7</span>
          <span className="label">Commodities tracked</span>
        </div>
        <div className="hero-stat">
          <span className="num">21d</span>
          <span className="label">Forecast horizon</span>
        </div>
        <div className="hero-stat">
          <span className="num">±6.2%</span>
          <span className="label">Backtest MAPE</span>
        </div>
        <div className="hero-stat">
          <span className="num">3</span>
          <span className="label">Active spike warnings</span>
        </div>
      </div>
    </header>
  );
}
