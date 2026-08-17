"""
Real Tur (Arhar) model, built from tur_pulses_raw.csv (IMC_Pulses_price-time_series.csv).

Unlike onion, this is monthly data (61 months, Aug-2021 to Aug-2026) — far fewer points
than onion's daily series, so per CLAUDE.md this deliberately does NOT reuse onion's
daily-style lag features (lag_1/3/7/14 on a daily cadence would be meaningless here).
Instead: lag_1/2/3 (recent momentum), lag_12 (year-ago comparison, since Tur has a real
harvest-cycle seasonality), a seasonal month-of-year encoding, and the gap between last
month's actual price and the current month's announced MSP (Minimum Support Price) — a
genuine policy signal specific to pulses that onion doesn't have.

This is also the "medium-term" forecast counterpart to onion's short-term 21-day one —
the problem statement explicitly asks for both short- and medium-term forecasts, and a
6-month monthly horizon is the natural medium-term read for a monthly series.

Run directly to see the full pipeline + backtest printed:
    python build_tur.py
"""
import numpy as np
import pandas as pd

RAW_CSV = "tur_pulses_raw.csv"
# Backtest window and forecast horizon are deliberately different lengths: a 6-month holdout
# is too short and noisy to trust on only 61 months of data (checked — MAPE swings wildly
# depending on which 6 months you hold out, since a couple of unusually flat months can make
# naive persistence look artificially strong). 12 months gives a full seasonal cycle and a much
# more stable error estimate. HORIZON stays at 6 — that's the medium-term forecast actually
# shown on the dashboard, distinct from the longer window used just to validate accuracy.
HOLDOUT = 12
HORIZON = 6
FEATURE_COLS = ["month_sin", "month_cos", "lag_1", "lag_2", "lag_3", "lag_12", "msp_gap"]


def load_monthly_frame() -> pd.DataFrame:
    raw = pd.read_csv(RAW_CSV)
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
    """Steps forward one month at a time, feeding each prediction back in as lag_1.
    MSP is held at its last known value going forward — it's only revised a couple of
    times a year and no future announcement is available to condition on."""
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


def main():
    df = load_monthly_frame()
    print(f"Tur monthly series: {len(df)} months, {df['date'].min().date()} to {df['date'].max().date()}")

    train_full, test_full = df.iloc[:-HOLDOUT], df.iloc[-HOLDOUT:]

    # ARIMA baseline — the problem statement names ARIMA as the method already used for
    # pulses specifically, so this is a direct, on-brief comparison point.
    from statsmodels.tsa.arima.model import ARIMA
    import warnings
    warnings.filterwarnings("ignore")

    arima_model = ARIMA(train_full["price"].values, order=(1, 1, 1)).fit()
    arima_pred = arima_model.forecast(steps=HOLDOUT)
    arima_mape = float(np.mean(np.abs((test_full["price"].values - arima_pred) / test_full["price"].values)) * 100)
    print(f"ARIMA(1,1,1) baseline MAPE ({HOLDOUT}mo holdout): {arima_mape:.2f}%")

    persistence_pred = np.full(HOLDOUT, train_full["price"].iloc[-1])
    persistence_mape = float(np.mean(np.abs((test_full["price"].values - persistence_pred) / test_full["price"].values)) * 100)
    print(f"Naive persistence baseline MAPE: {persistence_mape:.2f}%")

    import xgboost as xgb

    bt_train_feat = build_features(train_full).dropna(subset=FEATURE_COLS + ["price"])
    xgb_bt = xgb.XGBRegressor(n_estimators=120, max_depth=2, learning_rate=0.08, subsample=0.9, random_state=42)
    xgb_bt.fit(bt_train_feat[FEATURE_COLS], bt_train_feat["price"])
    xgb_bt_preds = recursive_forecast(train_full[["date", "price", "msp"]], xgb_bt, HOLDOUT)
    mape = float(np.mean(np.abs((test_full["price"].values - np.array(xgb_bt_preds)) / test_full["price"].values)) * 100)
    print(f"XGBoost recursive MAPE ({HOLDOUT}mo holdout): {mape:.2f}%")

    resid_std = float(np.std(test_full["price"].values - np.array(xgb_bt_preds)))

    full_feat = build_features(df).dropna(subset=FEATURE_COLS + ["price"])
    xgb_final = xgb.XGBRegressor(n_estimators=150, max_depth=2, learning_rate=0.08, subsample=0.9, random_state=42)
    xgb_final.fit(full_feat[FEATURE_COLS], full_feat["price"])

    forecast_vals = recursive_forecast(df[["date", "price", "msp"]], xgb_final, HORIZON)
    band = round(resid_std, 0) if resid_std > 0 else float(df["price"].std() * 0.1)

    last_price = df["price"].iloc[-1]
    spike_pct = round((forecast_vals[-1] - last_price) / last_price * 100, 1)
    risk = int(min(95, max(5, abs(spike_pct) * 3.5)))
    risk_label = "High risk" if risk >= 65 else "Moderate" if risk >= 40 else "Low risk"

    import shap
    explainer = shap.TreeExplainer(xgb_final)
    shap_values = explainer.shap_values(full_feat[FEATURE_COLS])
    mean_abs_shap = np.abs(shap_values).mean(axis=0)
    contributions = (mean_abs_shap / mean_abs_shap.sum() * 100).round(1)

    label_map = {
        "month_sin": ("Seasonal harvest cycle", "Kharif Tur harvest timing"),
        "month_cos": ("Seasonal harvest cycle", "Kharif Tur harvest timing"),
        "lag_1": ("Previous month price", "Short-term momentum"),
        "lag_2": ("Two-month price trend", "Short-term momentum"),
        "lag_3": ("Quarterly price trend", "Medium-term momentum"),
        "lag_12": ("Year-ago price (YoY)", "Same-month last year comparison"),
        "msp_gap": ("Price vs. MSP support", "Gap between market price and announced MSP"),
    }

    recent_trend = full_feat["price"].iloc[-1] - full_feat["price"].iloc[-3]
    ranked = sorted(zip(FEATURE_COLS, contributions), key=lambda t: -t[1])
    # month_sin/month_cos both map to the same human label — merge them before taking top 5
    merged: dict[str, float] = {}
    for fname, val in ranked:
        label, desc = label_map[fname]
        merged[label] = merged.get(label, 0.0) + float(val)
    top5 = sorted(merged.items(), key=lambda t: -t[1])[:5]

    factors = []
    for label, val in top5:
        if label == "Price vs. MSP support":
            direction = "neg"  # price sitting further above MSP tends to signal room to ease back down
        else:
            direction = "pos" if recent_trend >= 0 else "neg"
        desc = next(d for l, d in label_map.values() if l == label)
        factors.append({"name": label, "desc": desc, "val": round(val, 1), "dir": direction})

    print("\nTop factors (real SHAP attribution):")
    for f in factors:
        print(f"  {f['name']:28s} {f['val']:5.1f}%  ({f['dir']})")

    print(f"\nLast known price: {last_price:.0f} Rs/Qtl on {df['date'].iloc[-1].date()}")
    print(f"{HORIZON}-month forecast (Rs/Qtl): {forecast_vals}")
    print(f"Projected change: {spike_pct:+.1f}% | risk {risk} ({risk_label})")


if __name__ == "__main__":
    main()
