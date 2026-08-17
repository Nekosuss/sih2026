"""
Serves live onion forecasts from the trained model in ../../model/.

Split into a startup phase and a per-request phase:

- Startup (module import time): load history + the persisted onion_model.pkl,
  run the same ARIMA-vs-XGBoost backtest build_onion.py does to get the MAPE
  numbers and the confidence-band width, fit a SHAP TreeExplainer on the
  persisted model, and rank factor attributions. All of this depends only on
  onion_history.csv + the model, which are both static in this demo, so it's
  computed once and cached in memory rather than redone per request.
- Per-request: only the recursive multi-day forecast runs, against whatever
  horizon (`days`) the caller asks for. This is what predict.py does standalone
  — here it's the same logic, reused inside the API.
"""
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
import xgboost as xgb
import shap
from statsmodels.tsa.arima.model import ARIMA
import warnings

warnings.filterwarnings("ignore")

MODEL_DIR = Path(__file__).resolve().parent.parent.parent / "model"

FEATURE_COLS = ["dow", "lag_1", "lag_3", "lag_7", "lag_14", "rolling_mean_7", "rain_30d_lag", "report_count_lag"]

LABEL_MAP = {
    "dow": ("Day-of-week pattern", "Weekly trading cycle effect"),
    "lag_1": ("Previous day price", "Short-term momentum"),
    "lag_3": ("3-day price trend", "Short-term momentum"),
    "lag_7": ("Weekly price trend", "Medium-term momentum"),
    "lag_14": ("Two-week price trend", "Medium-term momentum"),
    "rolling_mean_7": ("7-day rolling average", "Underlying price level"),
    "rain_30d_lag": ("Rainfall (30d, Nashik)", "Cumulative rainfall in growing belt"),
    "report_count_lag": ("Market activity", "Number of mandi reports (arrivals proxy)"),
}

HOLDOUT = 21
to_kg = lambda v: round(v / 100, 1)


def build_features(frame: pd.DataFrame) -> pd.DataFrame:
    f = frame.copy()
    f["dow"] = f["date"].dt.dayofweek
    for lag in [1, 3, 7, 14]:
        f[f"lag_{lag}"] = f["price"].shift(lag)
    f["rolling_mean_7"] = f["price"].shift(1).rolling(7).mean()
    f["rain_30d_lag"] = f["rain_30d"].shift(1)
    f["report_count_lag"] = f["report_count"].shift(1)
    return f


def recursive_forecast(history_df: pd.DataFrame, model, steps: int) -> list[float]:
    """Step forward one day at a time, feeding each prediction back in as the
    new lag_1. Tree-based, so predictions stay bounded within the training
    range instead of running away like a linear trend extrapolation could."""
    work = history_df.copy().reset_index(drop=True)
    preds = []
    last_rain30 = work["rain_30d"].iloc[-1]
    last_reports = work["report_count"].iloc[-1]
    for _ in range(steps):
        feat_row = build_features(work).iloc[[-1]][FEATURE_COLS]
        pred = float(model.predict(feat_row)[0])
        preds.append(round(pred, 1))
        next_date = work["date"].iloc[-1] + pd.Timedelta(days=1)
        work = pd.concat([work, pd.DataFrame([{
            "date": next_date, "price": pred, "rain_30d": last_rain30, "report_count": last_reports
        }])], ignore_index=True)
    return preds


class _OnionModelState:
    """Computed once at import time; reused by every request."""

    def __init__(self):
        self.history = pd.read_csv(MODEL_DIR / "onion_history.csv", parse_dates=["date"])
        self.model = joblib.load(MODEL_DIR / "onion_model.pkl")

        full_feat = build_features(self.history).dropna(subset=FEATURE_COLS + ["price"])
        self.full_feat = full_feat

        # backtest: same train/holdout split + comparison build_onion.py runs,
        # so the "beats ARIMA" numbers stay real rather than hardcoded.
        train_full, test_full = self.history.iloc[:-HOLDOUT], self.history.iloc[-HOLDOUT:]

        arima_model = ARIMA(train_full["price"].values, order=(2, 1, 2)).fit()
        arima_pred = arima_model.forecast(steps=HOLDOUT)
        self.arima_mape = float(np.mean(np.abs((test_full["price"].values - arima_pred) / test_full["price"].values)) * 100)

        # Separate fit on ALL history (not just train_full) — this is what actually forecasts
        # forward from today, for the chart's "here's what the Dept.'s current method would
        # say" overlay. self.arima_mape above stays a backtest score on held-out actuals;
        # this is a live forward projection, same as the XGBoost model gets below.
        self.arima_full = ARIMA(self.history["price"].values, order=(2, 1, 2)).fit()

        persistence_pred = np.full(HOLDOUT, train_full["price"].iloc[-1])
        self.persistence_mape = float(np.mean(np.abs((test_full["price"].values - persistence_pred) / test_full["price"].values)) * 100)

        bt_train_feat = build_features(train_full).dropna(subset=FEATURE_COLS + ["price"])
        bt_model = xgb.XGBRegressor(n_estimators=200, max_depth=3, learning_rate=0.06, subsample=0.9, random_state=42)
        bt_model.fit(bt_train_feat[FEATURE_COLS], bt_train_feat["price"])
        bt_preds = recursive_forecast(train_full[["date", "price", "rain_30d", "report_count"]], bt_model, HOLDOUT)
        self.mape = float(np.mean(np.abs((test_full["price"].values - np.array(bt_preds)) / test_full["price"].values)) * 100)

        resid_std = float(np.std(test_full["price"].values - np.array(bt_preds)))
        self.band_qtl = round(resid_std, 0) if resid_std > 0 else float(self.history["price"].std() * 0.1)

        # SHAP on the persisted (final) model — no retraining involved here.
        explainer = shap.TreeExplainer(self.model)
        shap_values = explainer.shap_values(full_feat[FEATURE_COLS])
        mean_abs_shap = np.abs(shap_values).mean(axis=0)
        contributions = (mean_abs_shap / mean_abs_shap.sum() * 100).round(1)

        recent_trend = full_feat["price"].iloc[-1] - full_feat["price"].iloc[-7]
        rain_trend = (
            full_feat["rain_30d_lag"].iloc[-1] - full_feat["rain_30d_lag"].iloc[-30]
            if len(full_feat) > 30 else 0
        )

        ranked = sorted(zip(FEATURE_COLS, contributions), key=lambda t: -t[1])[:5]
        self.factors = []
        for fname, val in ranked:
            label, desc = LABEL_MAP[fname]
            if fname == "rain_30d_lag":
                direction = "neg" if rain_trend > 0 else "pos"
            elif fname == "report_count_lag":
                direction = "neg"
            else:
                direction = "pos" if recent_trend >= 0 else "neg"
            self.factors.append({"name": label, "desc": desc, "val": round(float(val), 1), "dir": direction})


_state: _OnionModelState | None = None


def _get_state() -> _OnionModelState:
    global _state
    if _state is None:
        _state = _OnionModelState()
    return _state


def get_onion_forecast(days: int = 21) -> dict:
    state = _get_state()
    last_price = state.history["price"].iloc[-1]

    forecast_qtl = recursive_forecast(
        state.history[["date", "price", "rain_30d", "report_count"]], state.model, days
    )
    spike_pct = round((forecast_qtl[-1] - last_price) / last_price * 100, 1)
    risk = int(min(95, max(5, abs(spike_pct) * 3.5)))
    risk_label = "High risk" if risk >= 65 else "Moderate" if risk >= 40 else "Low risk"

    hist_tail_qtl = state.history["price"].tail(12).round(0).tolist()

    arima_forecast_qtl = state.arima_full.forecast(steps=days)

    return {
        "key": "onion",
        "label": "Onion",
        "unit": "₹/kg",
        "model": "XGBoost (recursive) + rainfall & arrivals features (Nashik)",
        "asOfDate": state.history["date"].iloc[-1].date().isoformat(),
        "backtestMape": round(state.mape, 1),
        "hist": [to_kg(v) for v in hist_tail_qtl],
        "forecast": [to_kg(last_price)] + [to_kg(v) for v in forecast_qtl],
        "arimaForecast": [to_kg(last_price)] + [to_kg(v) for v in arima_forecast_qtl],
        "band": to_kg(state.band_qtl),
        "spikePct": spike_pct,
        "risk": risk,
        "riskLabel": risk_label,
        "alertHeadline": f'Forecast shows <strong>{"+" if spike_pct >= 0 else ""}{spike_pct}%</strong> move over {days} days',
        "alertBody": (
            f"Model trained on {len(state.history)} days of Nashik mandi prices merged with real Nashik "
            f"rainfall data. XGBoost backtest MAPE {state.mape:.1f}% vs ARIMA(2,1,2) baseline "
            f"{state.arima_mape:.1f}% (the Dept.'s current method) and a naive persistence baseline of "
            f"{state.persistence_mape:.1f}%."
        ),
        "memoBody": (
            f"Nashik onion prices are forecast to {'rise' if spike_pct >= 0 else 'fall'} {abs(spike_pct)}% "
            f"over the next {days} days. "
            + ("Recommend preparing buffer stock release from Nashik-linked reserves." if spike_pct > 8
               else "No immediate intervention signal; continue routine monitoring.")
        ),
        "memoQty": "~4,000 T (indicative)" if spike_pct > 8 else "—",
        "memoWindow": f"Days 1–{days}",
        "factors": state.factors,
    }
