"""
Serves live Tur (Arhar) forecasts — the medium-term counterpart to onion's short-term
21-day forecast. Same startup-cache-then-serve shape as onion_forecast.py, but the
underlying model differs on purpose: monthly data (61 points) with monthly-appropriate
features (recent lags, year-ago comparison, seasonal encoding, MSP gap) instead of
onion's daily lag structure — see build_tur.py for the full rationale.

Training here is cheap (61 rows, tiny trees) so unlike onion there's no persisted .pkl —
this just refits at process startup, which finishes in well under a second.
"""
from pathlib import Path

import numpy as np
import pandas as pd
import xgboost as xgb
import shap
from statsmodels.tsa.arima.model import ARIMA
import warnings

warnings.filterwarnings("ignore")

MODEL_DIR = Path(__file__).resolve().parent.parent.parent / "model"

FEATURE_COLS = ["month_sin", "month_cos", "lag_1", "lag_2", "lag_3", "lag_12", "msp_gap"]

LABEL_MAP = {
    "month_sin": ("Seasonal harvest cycle", "Kharif Tur harvest timing"),
    "month_cos": ("Seasonal harvest cycle", "Kharif Tur harvest timing"),
    "lag_1": ("Previous month price", "Short-term momentum"),
    "lag_2": ("Two-month price trend", "Short-term momentum"),
    "lag_3": ("Quarterly price trend", "Medium-term momentum"),
    "lag_12": ("Year-ago price (YoY)", "Same-month last year comparison"),
    "msp_gap": ("Price vs. MSP support", "Gap between market price and announced MSP"),
}

# 12 months gives a stable backtest error estimate (61 points is too little for a 6-month
# holdout not to be dominated by whichever few months happen to land in it). HORIZON is the
# forecast actually served — the medium-term read the dashboard shows.
HOLDOUT = 12
HORIZON = 6
to_kg = lambda v: round(v / 100, 1)


def load_monthly_frame() -> pd.DataFrame:
    raw = pd.read_csv(MODEL_DIR / "tur_pulses_raw.csv")
    raw["date"] = pd.to_datetime(raw["Month"], format="%b-%Y")

    wsp = raw[raw["Metric"] == "MandiWholeSalePrice"][["date", "Value"]].rename(columns={"Value": "price"})
    msp = raw[raw["Metric"] == "MSP"][["date", "Value"]].rename(columns={"Value": "msp"})

    df = wsp.merge(msp, on="date", how="left").sort_values("date").reset_index(drop=True)
    df = df.set_index("date").asfreq("MS")
    df["price"] = df["price"].interpolate(limit=2)
    df["msp"] = df["msp"].ffill()
    df = df.dropna(subset=["price"]).reset_index()
    return df


def build_features(frame: pd.DataFrame) -> pd.DataFrame:
    f = frame.copy()
    month = f["date"].dt.month
    f["month_sin"] = np.sin(2 * np.pi * month / 12)
    f["month_cos"] = np.cos(2 * np.pi * month / 12)
    for lag in [1, 2, 3, 12]:
        f[f"lag_{lag}"] = f["price"].shift(lag)
    f["msp_gap"] = f["lag_1"] - f["msp"]
    return f


def recursive_forecast(history_df: pd.DataFrame, model, steps: int) -> list[float]:
    work = history_df.copy().reset_index(drop=True)
    preds = []
    last_msp = work["msp"].iloc[-1]
    for _ in range(steps):
        feat_row = build_features(work).iloc[[-1]][FEATURE_COLS]
        pred = float(model.predict(feat_row)[0])
        preds.append(round(pred, 2))
        next_date = work["date"].iloc[-1] + pd.DateOffset(months=1)
        work = pd.concat([work, pd.DataFrame([{
            "date": next_date, "price": pred, "msp": last_msp
        }])], ignore_index=True)
    return preds


class _TurModelState:
    def __init__(self):
        self.history = load_monthly_frame()

        train_full, test_full = self.history.iloc[:-HOLDOUT], self.history.iloc[-HOLDOUT:]

        arima_model = ARIMA(train_full["price"].values, order=(1, 1, 1)).fit()
        arima_pred = arima_model.forecast(steps=HOLDOUT)
        self.arima_mape = float(np.mean(np.abs((test_full["price"].values - arima_pred) / test_full["price"].values)) * 100)

        # Forward-looking fit on all history — the chart overlay uses this, not arima_mape's
        # backtest-only model, mirroring onion_forecast.py's split.
        self.arima_full = ARIMA(self.history["price"].values, order=(1, 1, 1)).fit()

        persistence_pred = np.full(HOLDOUT, train_full["price"].iloc[-1])
        self.persistence_mape = float(np.mean(np.abs((test_full["price"].values - persistence_pred) / test_full["price"].values)) * 100)

        bt_train_feat = build_features(train_full).dropna(subset=FEATURE_COLS + ["price"])
        bt_model = xgb.XGBRegressor(n_estimators=120, max_depth=2, learning_rate=0.08, subsample=0.9, random_state=42)
        bt_model.fit(bt_train_feat[FEATURE_COLS], bt_train_feat["price"])
        bt_preds = recursive_forecast(train_full[["date", "price", "msp"]], bt_model, HOLDOUT)
        self.mape = float(np.mean(np.abs((test_full["price"].values - np.array(bt_preds)) / test_full["price"].values)) * 100)

        resid_std = float(np.std(test_full["price"].values - np.array(bt_preds)))
        self.band_qtl = round(resid_std, 0) if resid_std > 0 else float(self.history["price"].std() * 0.1)

        full_feat = build_features(self.history).dropna(subset=FEATURE_COLS + ["price"])
        self.full_feat = full_feat
        self.model = xgb.XGBRegressor(n_estimators=150, max_depth=2, learning_rate=0.08, subsample=0.9, random_state=42)
        self.model.fit(full_feat[FEATURE_COLS], full_feat["price"])

        explainer = shap.TreeExplainer(self.model)
        shap_values = explainer.shap_values(full_feat[FEATURE_COLS])
        mean_abs_shap = np.abs(shap_values).mean(axis=0)
        contributions = (mean_abs_shap / mean_abs_shap.sum() * 100).round(1)

        recent_trend = full_feat["price"].iloc[-1] - full_feat["price"].iloc[-3]

        # month_sin/month_cos share one human label — merge their contributions before ranking
        merged: dict[str, float] = {}
        for fname, val in zip(FEATURE_COLS, contributions):
            label, _ = LABEL_MAP[fname]
            merged[label] = merged.get(label, 0.0) + float(val)
        top5 = sorted(merged.items(), key=lambda t: -t[1])[:5]

        desc_by_label = {label: desc for label, desc in LABEL_MAP.values()}
        self.factors = []
        for label, val in top5:
            direction = "neg" if label == "Price vs. MSP support" else ("pos" if recent_trend >= 0 else "neg")
            self.factors.append({
                "name": label, "desc": desc_by_label[label], "val": round(val, 1), "dir": direction,
            })


_state: _TurModelState | None = None


def _get_state() -> _TurModelState:
    global _state
    if _state is None:
        _state = _TurModelState()
    return _state


def get_tur_forecast(months: int = HORIZON) -> dict:
    state = _get_state()
    last_price = state.history["price"].iloc[-1]

    forecast_qtl = recursive_forecast(state.history[["date", "price", "msp"]], state.model, months)
    spike_pct = round((forecast_qtl[-1] - last_price) / last_price * 100, 1)
    risk = int(min(95, max(5, abs(spike_pct) * 3.5)))
    risk_label = "High risk" if risk >= 65 else "Moderate" if risk >= 40 else "Low risk"

    hist_tail_qtl = state.history["price"].tail(12).round(0).tolist()
    arima_forecast_qtl = state.arima_full.forecast(steps=months)

    return {
        "key": "tur",
        "label": "Tur (Arhar)",
        "unit": "₹/kg",
        "model": "XGBoost (recursive) + MSP gap & seasonal features — medium-term",
        "periodUnit": "month",
        "asOfDate": state.history["date"].iloc[-1].date().isoformat(),
        "backtestMape": round(state.mape, 1),
        "hist": [to_kg(v) for v in hist_tail_qtl],
        "forecast": [to_kg(last_price)] + [to_kg(v) for v in forecast_qtl],
        "arimaForecast": [to_kg(last_price)] + [to_kg(v) for v in arima_forecast_qtl],
        "band": to_kg(state.band_qtl),
        "spikePct": spike_pct,
        "risk": risk,
        "riskLabel": risk_label,
        "alertHeadline": f'Forecast shows <strong>{"+" if spike_pct >= 0 else ""}{spike_pct}%</strong> move over {months} months',
        "alertBody": (
            f"Medium-term forecast from {len(state.history)} months of Tur wholesale prices and announced "
            f"MSP. XGBoost backtest MAPE {state.mape:.1f}% vs ARIMA(1,1,1) baseline {state.arima_mape:.1f}% "
            f"(the Dept.'s current method for pulses) and a naive persistence baseline of "
            f"{state.persistence_mape:.1f}%, on a 12-month holdout."
        ),
        "memoBody": (
            f"Tur wholesale prices are forecast to {'rise' if spike_pct >= 0 else 'fall'} {abs(spike_pct)}% "
            f"over the next {months} months. "
            + ("Recommend pre-positioning buffer stock for phased release." if spike_pct > 6
               else "No immediate intervention signal; continue routine monitoring against the MSP floor.")
        ),
        "memoQty": "~1,500 T (indicative)" if spike_pct > 6 else "—",
        "memoWindow": f"Months 1–{months}",
        "factors": state.factors,
    }
