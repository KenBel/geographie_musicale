import os
import joblib
import pandas as pd
from sklearn.metrics import mean_absolute_error
from sklearn.ensemble import HistGradientBoostingRegressor

from src.ml.tour_config import TourConfig


FEATURES = [
    "lb_streams_sum", "lb_streams_mean", "lb_streams_max", "lb_streams_std",
    "lb_tracks_sum", "lb_tracks_mean",
    "lb_best_rank_min", "lb_best_rank_mean",
    "momentum_7d",
]


def temporal_split(df: pd.DataFrame, cfg: TourConfig):
    df = df.sort_values("anchor_date").reset_index(drop=True)
    cut = int(len(df) * cfg.TRAIN_RATIO)
    return df.iloc[:cut], df.iloc[cut:]


def train_and_save(cfg: TourConfig = TourConfig()) -> None:
    df = pd.read_csv(cfg.DATASET_PATH)
    df["anchor_date"] = pd.to_datetime(df["anchor_date"])

    train, test = temporal_split(df, cfg)

    X_train, y_train = train[FEATURES], train["target_future_streams"]
    X_test, y_test = test[FEATURES], test["target_future_streams"]

    model = HistGradientBoostingRegressor(
        max_depth=6,
        learning_rate=0.05,
        max_iter=600,
    )
    model.fit(X_train, y_train)

    pred = model.predict(X_test)
    mae = mean_absolute_error(y_test, pred)
    print("✅ Tour Planner MAE (test):", mae)

    os.makedirs("models", exist_ok=True)
    joblib.dump({"model": model, "features": FEATURES, "cfg": cfg.__dict__}, cfg.MODEL_PATH)
    print(f"💾 Modèle sauvegardé : {cfg.MODEL_PATH}")


if __name__ == "__main__":
    train_and_save()
