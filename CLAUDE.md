# Mandi Pulse — AI Price Intelligence & Buffer Stock Decision Support

Internal hackathon project (24hrs, solo build). Problem statement: DCA (Dept. of Consumer
Affairs) wants AI/ML forecasting for pulses, onion, potato prices to replace/augment their
current ARIMA-based approach, with explainability and buffer-stock intervention recommendations.

Full problem statement ID: PSS01 — "AI-Enabled Predictive Price Intelligence and Buffer Stock
Decision Support System." Expected outputs: (1) price forecasts, (2) early spike warnings,
(3) explainable predictions, (4) interactive dashboard, (5) intervention reports.

## Current state

**Frontend: ported to React.** The live version is `mandi-pulse/` — Vite + React +
TypeScript, componentized per dashboard section (`src/components/`), animations still via
anime.js (npm, pinned to 3.2.1 to match the original API). Design direction unchanged: "mandi
price board" aesthetic — warm dark ink background, turmeric gold / vermilion / moong green
accents, Fraunces serif for display type, IBM Plex Sans/Mono for body/data. Run with
`cd mandi-pulse && npm run dev`. **Note:** the original standalone `mandi-pulse-dashboard.html`
(zero-backend, hardcoded-data fallback) is gone from disk as of the React port — it was never
deleted by a Claude Code session, so if you need a no-moving-parts demo fallback again, it'd
need to be rebuilt from the current `DATA`-shaped API responses rather than assumed to exist.

**Backend: exists now.** `backend/` — FastAPI app (`backend/app/main.py`) serving the
dashboard's data over HTTP instead of it being hardcoded client-side. Run with
`cd backend && python -m uvicorn app.main:app --port 8000 --reload`. The frontend's
`vite.config.ts` proxies `/api` to `http://localhost:8000` in dev, so no CORS setup is needed
locally — both need to be running for the dashboard to show data.

The API's response shape is the same contract the old static `DATA` object used — the
frontend's `CommodityData` TypeScript type (`mandi-pulse/src/types.ts`) and the backend's
per-commodity dict are the same fields, kept in sync by hand. **This is the contract**, don't
rename these fields without updating both sides:

```js
{
  key: "onion", label: "Onion", unit: "₹/kg", model: "<description of model used>",
  periodUnit: "day" | "month",  // OPTIONAL, added for Tur — omit it and the frontend defaults to "day"
  asOfDate: "2025-06-11",  // ISO date, the real-world date `hist`'s last entry / `forecast`'s
                           // anchor point corresponds to. Mock commodities get today's date
                           // stamped on at request time (see main.py) since they have no real
                           // underlying dates.
  backtestMape: 19.1,  // OPTIONAL, real models only (onion/tur) — mock commodities omit this.
                       // Drives the hero stat tiles; don't fake a number for mock commodities
                       // just to fill the tile, the Hero component already handles it being absent.
  arimaForecast: [...],  // OPTIONAL, real models only. Same length/anchor as `forecast`, but
                          // from a fresh ARIMA fit on ALL history (not the backtest-only model
                          // that produces `backtestMape`/arima_mape) — this is what draws the
                          // dotted "ARIMA baseline" line on the chart. Renders only when present;
                          // don't fabricate one for mock commodities.
  hist: [12 recent prices, one per periodUnit step],
  forecast: [N forecast values, forecast[0] == last hist value (anchor point)],
  band: <number, ± confidence band width>,
  spikePct: <number, % change from last actual to last forecast>,
  risk: <0-100>, riskLabel: "Low risk" | "Moderate" | "High risk",
  alertHeadline: '<html string, use <strong> for the % figure>',
  alertBody: "<explanation text>",
  memoBody: "<buffer-stock recommendation text, govt-memo style>",
  memoQty: "<e.g. '4,200 T' or '—' if no action needed>",
  memoWindow: "<e.g. 'Days 9–14' or 'Months 1–6'>",
  factors: [{ name, desc, val (0-100), dir: "pos"|"neg" }, ...]  // SHAP-style, max ~5
}
```

`periodUnit` exists because Tur's model is monthly, not daily — the forecast chart's hover
tooltip and the "N-day/N-month AI forecast" panel copy both read this field
(`mandi-pulse/src/components/ForecastChart.tsx`, `mandi-pulse/src/App.tsx`) rather than
hardcoding "day". If you add another monthly (or weekly, etc.) commodity, extend
`PeriodUnit` in `mandi-pulse/src/types.ts` rather than assuming everything is daily.

**Onion: real model trained, and now served live.** Only real commodity so far.
- `model/build_onion.py` — original training pipeline (needs raw source CSVs — see below —
  which aren't in this repo/environment, so it can't be re-run here as-is).
- `model/onion_model.pkl` — the saved trained XGBoost model (joblib). **Note:** the version
  originally in this file was pickled under a different XGBoost version and fails to load
  ("input stream corrupted") against whatever xgboost gets `pip install`ed fresh — if that
  happens again, run `model/retrain_onion.py`, which refits the same model/features from
  `onion_history.csv` alone (no raw CSVs needed) and overwrites the pkl with one compatible
  with the currently-installed xgboost.
- `model/onion_history.csv` — the merged 121-day price/rainfall/arrivals frame. This alone is
  enough to retrain or backtest — you don't need the original raw source CSVs for onion anymore.
- `model/predict.py` — standalone inference script, loads the .pkl and runs live forecasting
  without retraining: `python predict.py --days 21 --model-dir .` (run from `model/`).
- `backend/app/onion_forecast.py` — the same load-model-and-predict logic as `predict.py`,
  wrapped for the API: computes the ARIMA/XGBoost backtest + SHAP factor attribution once at
  process startup (cached in memory), then serves fresh recursive forecasts per request/horizon
  off the persisted model. This is what `GET /api/commodities/onion/forecast` actually calls.
- `model/onion-forecast.json` — the original one-shot output, now superseded by the live
  endpoint above; kept as a reference for the expected shape.
- **`onion_history.csv` ends 2025-06-11** — over a year before Tur's data, which runs through
  2026-08 (essentially "now"). Now that the dashboard shows real dates
  (`asOfDate`/`periodUnit`, added for the export-PDF/date-range work), this gap is visible
  on screen: the Onion tab shows 2025 dates, the Tur tab shows 2026 ones. This is a real
  property of the source data, not a bug — if it comes up in a demo, the honest answer is
  "onion's source snapshot predates tur's"; don't be tempted to fake `onion_history.csv`
  forward to today's date just to hide it.

**Tur: real model trained, served live.** Second real commodity, and deliberately different
from onion in cadence and framing — this is the "medium-term" forecast (6 months ahead) next
to onion's "short-term" one (21 days), which maps directly onto the problem statement's
explicit ask for both.
- `model/tur_pulses_raw.csv` — copy of `IMC_Pulses_price-time_series.csv` (Tur only, monthly,
  Aug-2021 to Aug-2026 — 61 months — both `MandiWholeSalePrice` and `MSP` rows per month).
  Source file lives in `~/Downloads` on this machine, not tracked upstream anywhere else found
  so far; the copy in `model/` is the one to treat as canonical for this repo.
- `model/build_tur.py` — standalone training/backtest script, same "run this to see the
  pipeline" role as `build_onion.py`: `python build_tur.py` (run from `model/`).
- `backend/app/tur_forecast.py` — live-serving version, same startup-cache-then-serve shape as
  `onion_forecast.py`. Training here is cheap (61 rows) so unlike onion there's no persisted
  `.pkl` — it just refits at process startup.
- Deliberately **not** onion's daily lag features (lag_1/3/7/14) — monthly data with 61 points
  can't support that. Features are lag_1/2/3 (recent momentum), lag_12 (year-ago, real
  harvest-cycle seasonality), sin/cos month-of-year encoding, and `msp_gap` (last month's price
  minus the current month's announced MSP) — a policy signal onion doesn't have. SHAP ranks
  `msp_gap` the single dominant factor (~61%), which is a defensible, explainable finding, not
  a fluke: Tur has an active MSP floor, onion doesn't.
- **Backtest window ≠ forecast horizon, on purpose.** HOLDOUT=12 months for backtesting,
  HORIZON=6 months for the forecast actually shown. A 6-month holdout was tried first and is
  too noisy on only 61 points — whichever few months land in it dominate the result, and one
  particular 6-month stretch happened to be unusually flat, making naive persistence
  (`MAPE≈3.4%`) beat both ARIMA and XGBoost. A 12-month holdout is far more stable: XGBoost
  7.7% vs ARIMA(1,1,1) 11.4% vs naive persistence 11.3% — a real, non-cherry-picked win. If you
  touch `HOLDOUT` in `tur_forecast.py`, re-check this — it's genuinely sensitive to window size
  at this data volume, not a case of "any reasonable choice gives the same answer."

**Potato, Gram: still mock data**, living in `backend/app/mock_commodities.py` (moved
server-side from the frontend during the React port) instead of a client-side `DATA` object.
Not yet built as real models.

## Data available (in this environment / hand these to Claude Code as needed)

- `Agriculture_price_dataset.csv` — 737k rows, daily mandi-level prices (min/max/modal),
  multiple states/commodities/markets, June 2023–June 2025. THE key price source.
  Columns: STATE, District Name, Market Name, Commodity, Variety, Grade, Min_Price,
  Max_Price, Modal_Price, Price Date (format `%m/%d/%Y`).
  Maharashtra Onion: ~26.7k rows, Nashik district alone ~8k rows (best coverage).
  Maharashtra Potato: ~13.5k rows, Pune district markets have best coverage — NOT yet used.
- `rainfall_maha_2021-2025.csv` — 122k rows, daily rainfall by district/station, Jan 2021–Jul
  2025. Column `Manual Daily Rainfall (mm)`, `Data Acquisition Time` format `%d-%m-%Y %H:%M`.
  Merged into the onion model on Nashik district. NOTE: rainfall was 0 for the entire onion
  training window (Feb–Jun 2025, dry season) — SHAP correctly gives it ~0% contribution. This
  is a real finding, not a bug — worth including it in the demo as "the model correctly
  recognizes rainfall isn't currently a driver, would show up if trained across monsoon months."
- `IMC_Pulses_price-time_series.csv` — Tur (Arhar) only, monthly, actually Aug-2021 to
  Aug-2026 (61 months — this note previously said Apr 2022–Sep 2025, which was wrong; verify
  against the file directly if it matters, don't trust either note blindly). Columns:
  Commodity, Month (`Aug-2021` style), UOM, Value, Metric (`MandiWholeSalePrice` or `MSP`),
  Source. **Now used** — see the Tur section above. Copied into `model/tur_pulses_raw.csv`.
- `humid_tel(e)_hr_maharashtra*.csv` (3 files, 2021/2022/2025) — hourly humidity by station,
  large files (up to 53MB). Secondary/optional regressor, not yet used.
- `kharif_maha_22-23.xls`, `rabi_crops_maharashtra*.xls`, `areaprodyeild_Maha_2020-2023_*.xls` —
  these are actually HTML tables (use `pd.read_html`, not `pd.read_excel`). District-level
  yearly area/production/yield for cereals, pulses, oilseeds. Has Arhar/Tur, Gram, Urad, Moong
  (useful for a Tur/pulses model as a slow-moving yearly feature) but does NOT have Onion or
  Potato (they're horticultural, not covered by these food-grain reports).
- `ONION_JAN_2021.csv`, `Onion_Feb_2021.csv` — small district-wise monthly onion price summary
  tables, messy header format. Low value — `Agriculture_price_dataset.csv` supersedes these.
- `horizontal_crop_vertical_year_report.xls` — not yet inspected.

## Modeling decisions & why (read before changing the approach)

- **Forecasting engine is XGBoost with recursive multi-step prediction**, not Prophet. Prophet
  was tried first and produced wild, indefensible forecasts (±30-48% swings) because the price
  series is genuinely volatile (₹1000–5680/quintal range) and Prophet's trend extrapolation
  ran away, especially with under 2 years of history (yearly seasonality is unstable below
  730 days — Prophet itself warns about this). Switched to XGBoost specifically because
  **tree-based models can't predict outside the range of values seen in training**, which
  naturally bounds the forecast and avoids runaway extrapolation without needing manual caps.
- **Training window is 120 days** (most recent), not the full 2-year history. The full history
  swings from a low of ~1000 to a high of ~5680 Rs/quintal (real seasonal onion volatility from
  kharif/rabi harvest cycles) — training on all of it lets old regimes dominate the trend.
  120 days keeps the model responsive to the CURRENT regime. If you extend to Tur/Potato,
  check the recent price stability first before picking a window length; don't just copy 120.
- **ARIMA(2,1,2) is used as the explicit baseline**, not a strawman — the problem statement
  says ARIMA is the Dept.'s current method, so beating it on backtest MAPE is the actual pitch.
  Current result: XGBoost 18.8% MAPE vs ARIMA 20.9% vs naive persistence 21.1% (21-day
  holdout backtest). This is a modest, believable improvement — don't be tempted to juice this
  number, judges will probe an implausibly large gain.
- **All `XGBRegressor` calls are seeded (`random_state=42`)** — onion's backtest MAPE used to
  drift a little (18.5–19.1%) between backend restarts since XGBoost tree-building has real
  randomness and nothing pinned it. Seeded everywhere it's fit at runtime or offline
  (`onion_forecast.py`, `tur_forecast.py`, `retrain_onion.py`, `build_onion.py`, `build_tur.py`)
  — verified reproducible across independent process runs, not just within one. If you add a
  new XGBRegressor anywhere, seed it too, or this class of "why did the number change, I didn't
  touch anything" confusion comes back.
- **SHAP (TreeExplainer) on the same XGBoost model** produces the explainability factors —
  no separate model needed for that, it reads directly off the forecasting model.
- **Prices converted Rs/Quintal → Rs/kg** (÷100) before going into the dashboard, since the UI
  is labeled ₹/kg. Keep this conversion if you add Potato/Gram from the same source file.

## Recommended next steps (in priority order for a solo, time-boxed build)

1. **Potato model** — use `Agriculture_price_dataset.csv`, filter Maharashtra + Potato, best
   district appears to be Pune-area markets — check coverage before committing. Can mostly
   reuse `build_onion.py`'s structure (daily cadence, same source file) rather than Tur's
   monthly approach. Wire it the same way onion/tur were: a `backend/app/potato_forecast.py`
   following the `_ModelState` startup-cache pattern, remove `"potato"` from
   `mock_commodities.py`, add it to `main.py`'s `_forecast_for`/`DEFAULT_HORIZON`.
2. **Gram model** — same source file, same pattern as Potato once that's proven out.
3. ~~Report/export polish~~ — done. `GET /api/commodities/{key}/advisory.pdf`
   (`backend/app/advisory_pdf.py`, reportlab — chosen over WeasyPrint specifically to avoid
   its GTK/Pango/Cairo system-dependency install pain on Windows) renders a real one-page PDF
   off the same dict the forecast endpoint returns, no separate data model. The memo card's
   button (`mandi-pulse/src/components/MemoCard.tsx`) fetches it as a blob and triggers a
   real browser download. **Gotcha if you touch this:** reportlab's base-14 fonts (Helvetica)
   have no glyph for ₹ — it silently renders as a black box — so the PDF renders "Rs." instead
   via `_format_price()`/`_display_unit()` in `advisory_pdf.py`. Don't reintroduce a raw `₹`
   into PDF text without registering a Unicode-capable font first.

## Constraints / environment notes

- Two apps now, run both for a working dashboard: `mandi-pulse/` (Vite+React, `npm run dev`,
  port 5173/5183) and `backend/` (FastAPI, `python -m uvicorn app.main:app --port 8000
  --reload`). The original `mandi-pulse-dashboard.html` still works standalone with zero
  backend (it has its own hardcoded `DATA`) if you need a no-moving-parts fallback demo.
- Python deps for `backend/` are in `backend/requirements.txt` (fastapi, uvicorn, pandas,
  numpy, joblib, xgboost, scikit-learn, shap, statsmodels, reportlab) — `pip install -r
  backend/requirements.txt`. On Windows without a venv, `pip install` here defaults to
  `--user` installs; use `--break-system-packages` instead if the environment needs it.
- The onion inference path (backtest + SHAP) takes a couple seconds on first request after the
  backend starts (cold cache), then is instant — see the caching note in
  `backend/app/onion_forecast.py`.
- **`uvicorn --reload` got flaky on this machine** while building the Tur model — after several
  rapid file edits, `--reload` silently stopped picking up changes (no error logged, but the
  server kept answering with stale code), and `netstat`/`tasklist` disagreed about which PIDs
  actually held port 8000, leaving two dead listeners. If the backend seems to be ignoring your
  edits, don't trust `--reload` — check `netstat -ano | grep :8000`, kill whatever's actually
  listed in `tasklist` for those PIDs (not just what `netstat` claims), and start one fresh
  `uvicorn` process without `--reload` to confirm before debugging your actual code change.
