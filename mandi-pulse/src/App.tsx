import { useState } from "react";
import { Ticker } from "./components/Ticker";
import { Hero } from "./components/Hero";
import { Tabs } from "./components/Tabs";
import { ForecastChart } from "./components/ForecastChart";
import { AlertCard } from "./components/AlertCard";
import { MemoCard } from "./components/MemoCard";
import { FactorsPanel } from "./components/FactorsPanel";
import { Footer } from "./components/Footer";
import { useCommodities } from "./hooks/useCommodities";
import { useForecast } from "./hooks/useForecast";

function App() {
  const commodities = useCommodities();
  const [current, setCurrent] = useState("onion");
  const { data, loading, error, retry } = useForecast(current);

  return (
    <>
      <Ticker />

      <div className="shell">
        <Hero />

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
          <>
            <main className="grid">
              <section className="panel" aria-labelledby="chartTitle" style={{ opacity: loading ? 0.6 : 1 }}>
                <div className="panel-head">
                  <div>
                    <h2 className="panel-title" id="chartTitle">
                      Price forecast
                    </h2>
                    <p className="panel-desc" id="chartDesc">
                      Historical mandi price vs. 21-day AI forecast — {data.label} ({data.unit})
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
                </div>
                <ForecastChart data={data} />
              </section>

              <aside className="side-col">
                <AlertCard data={data} />
                <MemoCard data={data} />
              </aside>
            </main>

            <FactorsPanel data={data} />
          </>
        )}

        <Footer />
      </div>
    </>
  );
}

export default App;
