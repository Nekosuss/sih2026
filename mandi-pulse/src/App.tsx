import { useState } from "react";
import { Ticker } from "./components/Ticker";
import { Hero } from "./components/Hero";
import { Tabs } from "./components/Tabs";
import { ForecastChart } from "./components/ForecastChart";
import { AlertCard } from "./components/AlertCard";
import { MemoCard } from "./components/MemoCard";
import { FactorsPanel } from "./components/FactorsPanel";
import { Footer } from "./components/Footer";
import { Reveal } from "./components/Reveal";
import { useCommodities } from "./hooks/useCommodities";
import { useForecast } from "./hooks/useForecast";
import { useTicker } from "./hooks/useTicker";
import { addPeriod, formatShortDate } from "./lib/dates";
import type { CommodityData } from "./types";

// Matches the risk-tier boundary used everywhere else in the UI (AlertCard's pill color,
// FactorsPanel) — "Moderate" and above counts as an active warning worth surfacing up top.
const SPIKE_WARNING_RISK_THRESHOLD = 40;

function describeForecastRange(data: CommodityData): string {
  const unit = data.periodUnit ?? "day";
  const horizon = data.forecast.length - 1;
  const histSpan = data.hist.length - 1;

  if (!data.asOfDate) {
    return `Historical mandi price vs. ${horizon}-${unit} AI forecast — ${data.label} (${data.unit})`;
  }

  const histStart = formatShortDate(addPeriod(data.asOfDate, -histSpan, unit));
  const asOf = formatShortDate(addPeriod(data.asOfDate, 0, unit));
  const forecastEnd = formatShortDate(addPeriod(data.asOfDate, horizon, unit));
  return (
    `Historical price (${histStart} – ${asOf}) vs. ${horizon}-${unit} AI forecast ` +
    `(${asOf} – ${forecastEnd}) — ${data.label} (${data.unit})`
  );
}

function App() {
  const commodities = useCommodities();
  const tickerEntries = useTicker();
  const [current, setCurrent] = useState("onion");
  const { data, loading, error, retry } = useForecast(current);

  const spikeWarnings = tickerEntries.filter((e) => e.risk >= SPIKE_WARNING_RISK_THRESHOLD).length;

  return (
    <>
      <Ticker entries={tickerEntries} />

      <div className="shell">
        <Hero data={data} trackedCount={commodities.length} spikeWarnings={spikeWarnings} />

        <Tabs commodities={commodities} current={current} onChange={setCurrent} />

        {error && !data && (
          <div className="panel" style={{ marginTop: 20, borderColor: "var(--vermilion)" }}>
            <p style={{ margin: 0 }}>
              Couldn't reach the forecasting API ({error}).{" "}
              <button
                className="tab"
                style={{ marginLeft: 8 }}
                onClick={retry}
              >
                Retry
              </button>
            </p>
          </div>
        )}

        {data && (
          // Keyed by commodity so switching tabs remounts this whole block — Reveal's
          // entrance animation replays on every switch, not just the first load, which is
          // what makes a tab click feel like a fresh answer arriving rather than a static swap.
          <div key={data.key}>
            <Reveal y={20}>
              <main className="grid">
                <section className="panel" aria-labelledby="chartTitle" style={{ opacity: loading ? 0.6 : 1 }}>
                  <div className="panel-head">
                    <div>
                      <h2 className="panel-title" id="chartTitle">
                        Price forecast
                      </h2>
                      <p className="panel-desc" id="chartDesc">
                        {describeForecastRange(data)}
                      </p>
                    </div>
                    <span className="pill gold">{data.model}</span>
                  </div>
                  <div className="chart-legend">
                    <span>
                      <i className="swatch hist"></i> Historical (actual)
                    </span>
                    <span>
                      <i className="swatch fore"></i> Forecast
                    </span>
                    <span>
                      <i className="swatch band"></i> Confidence band
                    </span>
                    {data.arimaForecast && (
                      <span>
                        <i className="swatch arima"></i> ARIMA baseline (Dept.'s current method)
                      </span>
                    )}
                  </div>
                  <ForecastChart data={data} />
                </section>

                <aside className="side-col">
                  <AlertCard data={data} />
                  <MemoCard data={data} />
                </aside>
              </main>
            </Reveal>

            <Reveal y={20} delay={120}>
              <FactorsPanel data={data} />
            </Reveal>
          </div>
        )}

        <Footer />
      </div>
    </>
  );
}

export default App;
