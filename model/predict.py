"""
Standalone inference script — loads the ALREADY TRAINED onion model and generates
a fresh forecast on demand. This is what you'd run live in front of judges to show
the model actually works, rather than re-running the full training pipeline.

USAGE:
    python predict.py                  # forecast next 21 days
    python predict.py --days 7         # forecast next 7 days
    python predict.py --model-dir /mnt/user-data/outputs
"""
import argparse
import json
import numpy as np
import pandas as pd
import joblib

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


def recursive_forecast(history_df, model, steps):
    """Step forward one day at a time, feeding each prediction back in as the new lag_1.
    Note: this model is tree-based, so predictions are naturally bounded within the range
    of prices it was trained on — it can't run away to implausible values like a linear
    trend extrapolation could."""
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


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--days", type=int, default=21, help="Forecast horizon in days")
    ap.add_argument("--model-dir", default="/mnt/user-data/outputs")
    args = ap.parse_args()

    print(f"Loading trained model from {args.model_dir}/onion_model.pkl ...")
    model = joblib.load(f"{args.model_dir}/onion_model.pkl")

    print(f"Loading recent price history from {args.model_dir}/onion_history.csv ...")
    history = pd.read_csv(f"{args.model_dir}/onion_history.csv", parse_dates=["date"])
    print(f"History: {len(history)} days, last known price {history['price'].iloc[-1]:.0f} Rs/Qtl "
          f"on {history['date'].iloc[-1].date()}")

    print(f"\nRunning inference for the next {args.days} days...")
    forecast = recursive_forecast(history, model, args.days)

    last_price = history["price"].iloc[-1]
    spike_pct = round((forecast[-1] - last_price) / last_price * 100, 1)

    result = {
        "last_known_price_rs_per_qtl": round(float(last_price), 1),
        "last_known_date": str(history["date"].iloc[-1].date()),
        "forecast_horizon_days": args.days,
        "forecast_rs_per_qtl": forecast,
        "forecast_rs_per_kg": [round(v / 100, 1) for v in forecast],
        "projected_change_pct": spike_pct,
    }

    print("\n" + json.dumps(result, indent=2))
    return result


if __name__ == "__main__":
    main()
