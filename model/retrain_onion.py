"""
Re-fits the onion XGBoost model from onion_history.csv (the already-merged
price + rainfall + arrivals daily frame build_onion.py produced) and overwrites
onion_model.pkl with a joblib dump made by the XGBoost version actually
installed in this environment.

Why this exists: the original onion_model.pkl was pickled by whatever XGBoost
version build_onion.py ran under originally. XGBoost's internal Booster
serialization format isn't guaranteed stable across major versions, so loading
an old pickle with a newer xgboost raises "input stream corrupted". Re-fitting
from the same 121-day history with the locally installed xgboost sidesteps
that entirely, using the exact same features/hyperparameters as build_onion.py's
final fit (no raw source CSVs needed — onion_history.csv already has everything).

USAGE:
    python retrain_onion.py
"""
import joblib
import pandas as pd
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


def main():
    df = pd.read_csv("onion_history.csv", parse_dates=["date"])
    print(f"Loaded {len(df)} days of history, {df['date'].min().date()} to {df['date'].max().date()}")

    full_feat = build_features(df).dropna(subset=FEATURE_COLS + ["price"])
    model = xgb.XGBRegressor(n_estimators=250, max_depth=3, learning_rate=0.06, subsample=0.9, random_state=42)
    model.fit(full_feat[FEATURE_COLS], full_feat["price"])

    joblib.dump(model, "onion_model.pkl")
    print(f"Wrote onion_model.pkl (xgboost {xgb.__version__}), trained on {len(full_feat)} feature rows.")


if __name__ == "__main__":
    main()
