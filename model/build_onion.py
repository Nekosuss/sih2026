"""
Real onion model, built from the uploaded files:
  - Agriculture_price_dataset.csv  -> Nashik district onion modal price, daily
  - rainfall_maha_2021-2025.csv    -> Nashik district rainfall, daily (real external factor)

Outputs onion-forecast.json in the exact shape the dashboard's DATA object expects.
"""
import json
import numpy as np
import pandas as pd

UPLOAD_DIR = "/mnt/user-data/uploads"
OUT_DIR = "/mnt/user-data/outputs"

# ---------------- 1. Load & clean onion prices (Nashik) ----------------
print("Loading Agriculture_price_dataset.csv ...")
prices = pd.read_csv(f"{UPLOAD_DIR}/Agriculture_price_dataset.csv", low_memory=False)
prices["Price Date"] = pd.to_datetime(prices["Price Date"], format="%m/%d/%Y", errors="coerce")

onion = prices[
    (prices["STATE"] == "Maharashtra")
    & (prices["Commodity"] == "Onion")
    & (prices["District Name"] == "nashik")
].copy()

# daily series: median modal price across all Nashik markets that day
daily_price = (
    onion.groupby("Price Date")["Modal_Price"]
    .median()
    .reset_index()
    .rename(columns={"Price Date": "date", "Modal_Price": "price"})
    .sort_values("date")
)
# arrivals proxy: number of market reports that day (more reports ~ more active trading)
daily_count = onion.groupby("Price Date").size().reset_index(name="report_count")
daily_price = daily_price.merge(daily_count, left_on="date", right_on="Price Date", how="left").drop(columns="Price Date")

print(f"Onion (Nashik) daily series: {len(daily_price)} days, "
      f"{daily_price['date'].min().date()} to {daily_price['date'].max().date()}, "
      f"median price {daily_price['price'].median():.0f} Rs/Qtl")

# ---------------- 2. Load & clean rainfall (Nashik) ----------------
print("Loading rainfall_maha_2021-2025.csv ...")
rain = pd.read_csv(f"{UPLOAD_DIR}/rainfall_maha_2021-2025.csv", low_memory=False)
rain["date"] = pd.to_datetime(rain["Data Acquisition Time"], format="%d-%m-%Y %H:%M", errors="coerce").dt.normalize()
rain_nashik = rain[rain["District"] == "Nashik"].copy()
rain_nashik["Manual Daily Rainfall (mm)"] = pd.to_numeric(rain_nashik["Manual Daily Rainfall (mm)"], errors="coerce")

daily_rain = (
    rain_nashik.groupby("date")["Manual Daily Rainfall (mm)"]
    .mean()
    .reset_index()
    .rename(columns={"Manual Daily Rainfall (mm)": "rainfall_mm"})
)
print(f"Rainfall (Nashik) daily series: {len(daily_rain)} days")

# ---------------- 3. Merge into one daily frame ----------------
df = daily_price.merge(daily_rain, on="date", how="left")
df = df.set_index("date").asfreq("D")
df["price"] = df["price"].interpolate(limit=7)
df["report_count"] = df["report_count"].fillna(0)
df["rainfall_mm"] = df["rainfall_mm"].fillna(0)  # no reading = treated as no rainfall that day
df = df.dropna(subset=["price"]).reset_index()

# Use a window that captures the CURRENT price regime — the full 2yr history swings from
# 5680 down to 1000 (real onion seasonality), and letting a trend model extrapolate across
# that full range produces wild, indefensible forecasts for a 21-day horizon. 120 days keeps
# the model responsive to the current regime while still giving XGBoost enough rows to learn from.
df = df[df["date"] >= (df["date"].max() - pd.Timedelta(days=120))].reset_index(drop=True)
print(f"Final merged series used for modeling: {len(df)} rows, "
      f"{df['date'].min().date()} to {df['date'].max().date()}")

df["rain_30d"] = df["rainfall_mm"].rolling(30, min_periods=1).sum()

HOLDOUT = 21
HORIZON = 21
train_full, test_full = df.iloc[:-HOLDOUT], df.iloc[-HOLDOUT:]

# ---------------- 4a. ARIMA baseline — this is the Dept's CURRENT method (per the problem
# statement), so it's the right comparison point rather than a strawman ----------------
from statsmodels.tsa.arima.model import ARIMA
import warnings
warnings.filterwarnings("ignore")

arima_model = ARIMA(train_full["price"].values, order=(2, 1, 2)).fit()
arima_pred = arima_model.forecast(steps=HOLDOUT)
arima_mape = float(np.mean(np.abs((test_full["price"].values - arima_pred) / test_full["price"].values)) * 100)
print(f"ARIMA(2,1,2) baseline MAPE ({HOLDOUT}d holdout): {arima_mape:.2f}%")

persistence_pred = np.full(HOLDOUT, train_full["price"].iloc[-1])
persistence_mape = float(np.mean(np.abs((test_full["price"].values - persistence_pred) / test_full["price"].values)) * 100)
print(f"Naive persistence baseline MAPE: {persistence_mape:.2f}%")

# ---------------- 4b. XGBoost recursive forecast — tree models can't predict outside the
# range of values they were trained on, which keeps this naturally bounded and defensible
# even on a volatile series (unlike a linear/trend extrapolation) ----------------
import xgboost as xgb

FEATURE_COLS = ["dow", "lag_1", "lag_3", "lag_7", "lag_14", "rolling_mean_7", "rain_30d_lag", "report_count_lag"]

def build_features(frame):
    f = frame.copy()
    f["dow"] = f["date"].dt.dayofweek
    for lag in [1, 3, 7, 14]:
        f[f"lag_{lag}"] = f["price"].shift(lag)
    f["rolling_mean_7"] = f["price"].shift(1).rolling(7).mean()
    f["rain_30d_lag"] = f["rain_30d"].shift(1)
    f["report_count_lag"] = f["report_count"].shift(1)
    return f

def recursive_forecast(history_df, model, steps, feature_cols):
    """Step forward one day at a time, feeding each prediction back in as the new lag_1."""
    work = history_df.copy().reset_index(drop=True)
    preds = []
    last_rain30 = work["rain_30d"].iloc[-1]
    last_reports = work["report_count"].iloc[-1]
    for step in range(steps):
        feat_row = build_features(work).iloc[[-1]][feature_cols]
        pred = float(model.predict(feat_row)[0])
        preds.append(pred)
        next_date = work["date"].iloc[-1] + pd.Timedelta(days=1)
        work = pd.concat([work, pd.DataFrame([{
            "date": next_date, "price": pred, "rain_30d": last_rain30, "report_count": last_reports
        }])], ignore_index=True)
    return preds

# backtest the XGBoost recursive approach the same way as ARIMA, for a fair comparison
bt_train_feat = build_features(train_full).dropna(subset=FEATURE_COLS + ["price"])
xgb_bt = xgb.XGBRegressor(n_estimators=200, max_depth=3, learning_rate=0.06, subsample=0.9, random_state=42)
xgb_bt.fit(bt_train_feat[FEATURE_COLS], bt_train_feat["price"])
xgb_bt_preds = recursive_forecast(train_full[["date", "price", "rain_30d", "report_count"]], xgb_bt, HOLDOUT, FEATURE_COLS)
mape = float(np.mean(np.abs((test_full["price"].values - np.array(xgb_bt_preds)) / test_full["price"].values)) * 100)
print(f"XGBoost recursive MAPE ({HOLDOUT}d holdout): {mape:.2f}%")

# residual std from this backtest becomes our confidence band
resid_std = float(np.std(test_full["price"].values - np.array(xgb_bt_preds)))

# ---------------- 5. Final model on all available data, forecast HORIZON days ahead ----------------
full_feat = build_features(df).dropna(subset=FEATURE_COLS + ["price"])
xgb_final = xgb.XGBRegressor(n_estimators=250, max_depth=3, learning_rate=0.06, subsample=0.9, random_state=42)
xgb_final.fit(full_feat[FEATURE_COLS], full_feat["price"])

forecast_vals = recursive_forecast(df[["date", "price", "rain_30d", "report_count"]], xgb_final, HORIZON, FEATURE_COLS)
band = round(resid_std, 0) if resid_std > 0 else float(df["price"].std() * 0.1)

last_price = df["price"].iloc[-1]
spike_pct = round((forecast_vals[-1] - last_price) / last_price * 100, 1)
risk = int(min(95, max(5, abs(spike_pct) * 3.5)))
risk_label = "High risk" if risk >= 65 else "Moderate" if risk >= 40 else "Low risk"

# ---------------- 6. SHAP on the same XGBoost model that produced the forecast ----------------
import shap

explainer = shap.TreeExplainer(xgb_final)
shap_values = explainer.shap_values(full_feat[FEATURE_COLS])
mean_abs_shap = np.abs(shap_values).mean(axis=0)
contributions = (mean_abs_shap / mean_abs_shap.sum() * 100).round(1)

label_map = {
    "dow": ("Day-of-week pattern", "Weekly trading cycle effect"),
    "lag_1": ("Previous day price", "Short-term momentum"),
    "lag_3": ("3-day price trend", "Short-term momentum"),
    "lag_7": ("Weekly price trend", "Medium-term momentum"),
    "lag_14": ("Two-week price trend", "Medium-term momentum"),
    "rolling_mean_7": ("7-day rolling average", "Underlying price level"),
    "rain_30d_lag": ("Rainfall (30d, Nashik)", "Cumulative rainfall in growing belt"),
    "report_count_lag": ("Market activity", "Number of mandi reports (arrivals proxy)"),
}

# recent trend direction as a simple heuristic for push up/down
recent_trend = full_feat["price"].iloc[-1] - full_feat["price"].iloc[-7]
rain_trend = full_feat["rain_30d_lag"].iloc[-1] - full_feat["rain_30d_lag"].iloc[-30] if len(full_feat) > 30 else 0

ranked = sorted(zip(FEATURE_COLS, contributions), key=lambda t: -t[1])[:5]
factors = []
for fname, val in ranked:
    label, desc = label_map[fname]
    if fname == "rain_30d_lag":
        direction = "neg" if rain_trend > 0 else "pos"  # more rain -> typically eases price pressure
    elif fname == "report_count_lag":
        direction = "neg"  # more arrivals/activity -> downward price pressure
    else:
        direction = "pos" if recent_trend >= 0 else "neg"
    factors.append({"name": label, "desc": desc, "val": float(val), "dir": direction})

print("\nTop factors (real SHAP attribution):")
for f in factors:
    print(f"  {f['name']:30s} {f['val']:5.1f}%  ({f['dir']})")

# ---------------- 7. Assemble dashboard JSON ----------------
hist_tail_qtl = df["price"].tail(12).round(0).tolist()
# dashboard is styled as Rs/kg for onion; Agmarknet data is Rs/Quintal (1 Qtl = 100kg)
to_kg = lambda v: round(v / 100, 1)

out = {
    "label": "Onion",
    "unit": "₹/kg",
    "model": "XGBoost (recursive) + rainfall & arrivals features (Nashik)",
    "backtest_mape": round(mape, 1),
    "arima_baseline_mape": round(arima_mape, 1),
    "persistence_baseline_mape": round(persistence_mape, 1),
    "hist": [to_kg(v) for v in hist_tail_qtl],
    "forecast": [to_kg(last_price)] + [to_kg(v) for v in forecast_vals],
    "band": to_kg(band),
    "spikePct": spike_pct,
    "risk": risk,
    "riskLabel": risk_label,
    "alertHeadline": f'Forecast shows <strong>{"+" if spike_pct >= 0 else ""}{spike_pct}%</strong> move over {HORIZON} days',
    "alertBody": f"Model trained on {len(df)} days of Nashik mandi prices merged with real Nashik rainfall data. "
                 f"XGBoost backtest MAPE {mape:.1f}% vs ARIMA(2,1,2) baseline {arima_mape:.1f}% "
                 f"(the Dept.'s current method) and a naive persistence baseline of {persistence_mape:.1f}%.",
    "memoBody": (
        f"Nashik onion prices are forecast to {'rise' if spike_pct >= 0 else 'fall'} {abs(spike_pct)}% "
        f"over the next {HORIZON} days. "
        + ("Recommend preparing buffer stock release from Nashik-linked reserves." if spike_pct > 8
           else "No immediate intervention signal; continue routine monitoring.")
    ),
    "memoQty": "~4,000 T (indicative)" if spike_pct > 8 else "—",
    "memoWindow": f"Days 1–{HORIZON}",
    "factors": factors,
}

with open(f"{OUT_DIR}/onion-forecast.json", "w") as f:
    json.dump(out, f, indent=2)

print(f"\n✅ Wrote {OUT_DIR}/onion-forecast.json")
print(json.dumps(out, indent=2))
