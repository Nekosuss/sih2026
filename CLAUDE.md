# Mandi Pulse — AI Price Intelligence & Buffer Stock Decision Support

Internal hackathon project (24hrs, solo build). Problem statement: DCA (Dept. of Consumer
Affairs) wants AI/ML forecasting for pulses, onion, potato prices to replace/augment their
current ARIMA-based approach, with explainability and buffer-stock intervention recommendations.

Full problem statement ID: PSS01 — "AI-Enabled Predictive Price Intelligence and Buffer Stock
Decision Support System." Expected outputs: (1) price forecasts, (2) early spike warnings,
(3) explainable predictions, (4) interactive dashboard, (5) intervention reports.

## Current state

**Frontend: ported to React.** `mandi-pulse-dashboard.html` (the original single-file
HTML/CSS/JS build) still exists and still works standalone, but the live version is now
`mandi-pulse/` — Vite + React + TypeScript, componentized per dashboard section
(`src/components/`), animations still via anime.js (npm, pinned to 3.2.1 to match the original
API). Design direction unchanged: "mandi price board" aesthetic — warm dark ink background,
turmeric gold / vermilion / moong green accents, Fraunces serif for display type, IBM Plex
Sans/Mono for body/data. Run with `cd mandi-pulse && npm run dev`.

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
  label: "Onion", unit: "₹/kg", model: "<description of model used>",
  hist: [12 recent daily prices],
  forecast: [N forecast values, forecast[0] == last hist value (anchor point)],
  band: <number, ± confidence band width>,
  spikePct: <number, % change from last actual to last forecast>,
  risk: <0-100>, riskLabel: "Low risk" | "Moderate" | "High risk",
  alertHeadline: '<html string, use <strong> for the % figure>',
  alertBody: "<explanation text>",
  memoBody: "<buffer-stock recommendation text, govt-memo style>",
  memoQty: "<e.g. '4,200 T' or '—' if no action needed>",
  memoWindow: "<e.g. 'Days 9–14'>",
  factors: [{ name, desc, val (0-100), dir: "pos"|"neg" }, ...]  // SHAP-style, max ~5
}
```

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

**Tur, Potato, Gram: still mock data**, now living in `backend/app/mock_commodities.py`
(moved server-side from the frontend during the React port) instead of a client-side `DATA`
object. Not yet built as real models.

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
- `IMC_Pulses_price-time_series.csv` — Tur (Arhar) only, monthly, Apr 2022–Sep 2025.
  Columns: Commodity, Month (`Aug-2021` style), UOM, Value, Metric (`MandiWholeSalePrice` or
  `MSP`), Source. NOT yet used — this is the source for a Tur model.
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
  Current result: XGBoost 18.5% MAPE vs ARIMA 20.9% vs naive persistence 21.1% (21-day
  holdout backtest). This is a modest, believable improvement — don't be tempted to juice this
  number, judges will probe an implausibly large gain.
- **SHAP (TreeExplainer) on the same XGBoost model** produces the explainability factors —
  no separate model needed for that, it reads directly off the forecasting model.
- **Prices converted Rs/Quintal → Rs/kg** (÷100) before going into the dashboard, since the UI
  is labeled ₹/kg. Keep this conversion if you add Potato/Gram from the same source file.

## Recommended next steps (in priority order for a solo, time-boxed build)

1. **Tur model** — use `IMC_Pulses_price-time_series.csv` (monthly wholesale price). Monthly
   cadence means fewer data points than onion's daily series; consider a simpler model
   (Holt-Winters/exponential smoothing, or just a smaller XGBoost) rather than forcing daily-
   style lag features onto monthly data. Could enrich with the Kharif Arhar/Tur production
   data as a yearly-level feature.
2. **Potato model** — same source (`Agriculture_price_dataset.csv`), filter Maharashtra +
   Potato, best district appears to be Pune-area markets — check coverage before committing.
   Can mostly reuse `build_onion.py` structure since it's the same source file.
3. Wire whichever commodity you finish into `DATA.<key>` in `mandi-pulse-dashboard.html` the
   same way onion was wired in — paste field values directly, no live fetch is needed since
   this a single-file offline demo (there's no running backend).
4. Report/export polish — the "Export advisory PDF" button in the memo card is currently just
   a fake button with a setTimeout animation, not real PDF generation. Low priority unless
   time allows; the memo card itself already reads well as the "report."

## Constraints / environment notes

- Two apps now, run both for a working dashboard: `mandi-pulse/` (Vite+React, `npm run dev`,
  port 5173/5183) and `backend/` (FastAPI, `python -m uvicorn app.main:app --port 8000
  --reload`). The original `mandi-pulse-dashboard.html` still works standalone with zero
  backend (it has its own hardcoded `DATA`) if you need a no-moving-parts fallback demo.
- Python deps for `backend/` are in `backend/requirements.txt` (fastapi, uvicorn, pandas,
  numpy, joblib, xgboost, scikit-learn, shap, statsmodels) — `pip install -r
  backend/requirements.txt`. On Windows without a venv, `pip install` here defaults to
  `--user` installs; use `--break-system-packages` instead if the environment needs it.
- The onion inference path (backtest + SHAP) takes a couple seconds on first request after the
  backend starts (cold cache), then is instant — see the caching note in
  `backend/app/onion_forecast.py`.
