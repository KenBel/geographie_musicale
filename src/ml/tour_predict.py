import joblib
import pandas as pd

from src.ml.tour_config import TourConfig


def _priority_label(p: float) -> str:
    if p == 2:
        return "🔴 High Priority"
    if p == 1:
        return "🟠 Medium Priority"
    return "🟢 Low Priority"


def _trend_label(t: int) -> str:
    if t > 0:
        return "📈 Growth"
    if t < 0:
        return "📉 Decline"
    return "➖ Stable"


def recommend_countries_for_artist(
    artist_id: int,
    top_n: int = 10,
    cfg: TourConfig = TourConfig(),
) -> pd.DataFrame:
    """
    Recommande des pays pour un artiste :
    - pred_future_streams : prédiction de streams futurs
    - tour_score : score de tournée (prediction + bonus momentum)
    - priority_class : High / Medium / Low
    - trend_class : Growth / Stable / Decline
    """
    pack = joblib.load(cfg.MODEL_PATH)
    model = pack["model"]
    features = pack["features"]

    df = pd.read_csv(cfg.DATASET_PATH)
    df["anchor_date"] = pd.to_datetime(df["anchor_date"])

    sub = df[df["artist_id"] == artist_id].copy()
    if sub.empty:
        return pd.DataFrame()

    # Dernière date disponible par pays pour l'artiste
    last_rows = (
        sub.sort_values("anchor_date")
        .groupby("country_id", as_index=False)
        .tail(1)
    )

    X = last_rows[features]
    last_rows["pred_future_streams"] = model.predict(X)

    # Score : prediction + bonus momentum (si positif)
    last_rows["tour_score"] = last_rows["pred_future_streams"] + 0.25 * last_rows["momentum_7d"].clip(lower=0)

    # -------------------------
    # Trend class (Growth/Stable/Decline)
    # -------------------------
    # On utilise le momentum_7d :
    # - au-dessus du 60e percentile : Growth
    # - en dessous du 40e percentile : Decline
    # - sinon Stable
    m = last_rows["momentum_7d"].fillna(0.0)
    q40 = float(m.quantile(0.40))
    q60 = float(m.quantile(0.60))

    def trend_bucket(x: float) -> int:
        if x > q60:
            return 1
        if x < q40:
            return -1
        return 0

    last_rows["trend_bucket"] = m.apply(trend_bucket)
    last_rows["trend_class"] = last_rows["trend_bucket"].apply(_trend_label)

    # -------------------------
    # Priority class (High/Medium/Low)
    # -------------------------
    # On classe selon tour_score :
    # - Top 25% : High
    # - Middle 50% : Medium
    # - Bottom 25% : Low
    s = last_rows["tour_score"]
    q25 = float(s.quantile(0.25))
    q75 = float(s.quantile(0.75))

    def priority_bucket(x: float) -> int:
        if x >= q75:
            return 2
        if x <= q25:
            return 0
        return 1

    last_rows["priority_bucket"] = s.apply(priority_bucket)
    last_rows["priority_class"] = last_rows["priority_bucket"].apply(_priority_label)

    cols = [
        "country_id", "country_code", "country_name",
        "priority_class", "trend_class",
        "pred_future_streams", "tour_score", "momentum_7d",
        "lb_streams_sum", "lb_best_rank_min", "lb_tracks_mean",
        "anchor_date",
    ]

    out = (
        last_rows[cols]
        .sort_values("tour_score", ascending=False)
        .head(top_n)
        .reset_index(drop=True)
    )
    return out
