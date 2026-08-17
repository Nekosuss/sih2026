# Mandi Pulse

**AI-Enabled Predictive Price Intelligence & Buffer Stock Decision Support**

Built for Smart India Hackathon problem statement **PSS01**: the Department of Consumer
Affairs monitors prices of essential commodities and maintains buffer stocks of pulses and
onion for market interventions, currently relying on ARIMA-based forecasting. This project
replaces that with explainable, multi-factor ML forecasting — and is honest in the README
about exactly how much of it is real versus representative demo data.

![Mandi Pulse dashboard](docs/screenshot.png)

## What's actually real here

It's easy for a hackathon README to blur "built" and "mocked up." This one doesn't:

| Commodity | Status | Model |
|---|---|---|
| **Onion** | ✅ Real, trained model | XGBoost (recursive), rainfall + arrivals features, Nashik daily prices |
| **Tur (Arhar)** | ✅ Real, trained model | XGBoost (recursive), MSP-gap + seasonal features, monthly wholesale prices |
| Potato | Representative demo data | Not yet a trained model |
| Gram (Chana) | Representative demo data | Not yet a trained model |

Both real models are backtested against an **ARIMA baseline** — specifically because ARIMA is
named in the problem statement as the Department's current method — and against a naive
"tomorrow = today" persistence baseline, so the improvement claim is checkable, not asserted.

| | XGBoost MAPE | ARIMA baseline | Naive persistence | Backtest window | Forecast horizon |
|---|---|---|---|---|---|
| Onion | **18.8%** | 20.9% | 21.1% | 21 days | 21 days (short-term) |
| Tur | **8.4%** | 11.4% | 11.3% | 12 months | 6 months (medium-term) |

## What it does

Mapped directly to the problem statement's five expected outputs:

1. **Price forecasts** — short-term (onion, 21 days) and medium-term (tur, 6 months), on the
   same dashboard, distinguished explicitly since the PS asks for both.
2. **Early spike warnings** — a risk score (Low/Moderate/High) computed from projected price
   movement, surfaced as an alert panel and a live-computed "active spike warnings" count.
3. **Explainable predictions** — SHAP (TreeExplainer) attribution on the same model that
   produces the forecast, not a separate post-hoc justification.
4. **Interactive dashboard** — React/TypeScript, real dates, a forecast chart with a confidence
   band *and* a plotted ARIMA baseline for direct visual comparison against the current method.
5. **Intervention reports** — a real, downloadable PDF advisory generated server-side from the
   live forecast, not a static mockup.

## Architecture

```
mandi-pulse/   React + TypeScript + Vite frontend
backend/       FastAPI service — serves forecasts, ticker data, and PDF exports
model/         Training/backtest scripts, trained model artifacts, source data
```

The frontend calls the backend over a REST API (`GET /api/commodities/{key}/forecast`, etc.);
the backend computes each model's backtest and SHAP attribution once at startup and serves
fast from there. No database — model state lives in memory, recomputed fresh whenever the
backend restarts. See [`CLAUDE.md`](CLAUDE.md) for the full implementation history and the
reasoning behind specific modeling decisions (why XGBoost over Prophet, why the two models use
different features/hyperparameters, why backtest windows aren't copy-pasted between them).

## Running it locally

**Backend:**
```bash
cd backend
pip install -r requirements.txt
python -m uvicorn app.main:app --port 8000
```

**Frontend** (in a separate terminal):
```bash
cd mandi-pulse
npm install
npm run dev
```

The frontend proxies `/api` to `localhost:8000` in dev, so both need to be running. Open the
URL Vite prints (typically `http://localhost:5173`).

## Tech stack

- **Frontend**: React, TypeScript, Vite, anime.js
- **Backend**: FastAPI, Uvicorn
- **Modeling**: XGBoost, SHAP, statsmodels (ARIMA baseline), pandas
- **Reports**: reportlab (server-side PDF generation)

## Data sources

- Onion: real Nashik mandi price data + real rainfall data (Maharashtra)
- Tur: real monthly wholesale price data + announced Minimum Support Price (MSP)

## Known gaps

This is a hackathon prototype, not a production system — worth being upfront about:

- Potato and Gram aren't real models yet (see table above)
- Backtest accuracy comes from a single train/test split per commodity, not rolling
  cross-validation
- No live data ingestion — source data is a static snapshot, not a live feed
- No authentication, deployment, or production hardening

---

*Prototype build · demo data where noted · internal hackathon.*
