import os

import pandas as pd

from src.ml.tour_config import TourConfig
from src.utils.config import get_db_connection


def _read_sql(sql: str, params=None) -> pd.DataFrame:
    conn = get_db_connection()
    try:
        return pd.read_sql(sql, conn, params=params)
    finally:
        conn.close()


def build_daily_artist_country() -> pd.DataFrame:
    """
    Données journalières par (artist_id, country_id, chart_date).
    On agrège tous les titres de l'artiste dans un pays un jour donné.
    """
    df = _read_sql("""
                   SELECT dt.artist_id,
                          fc.country_id,
                          fc.chart_date               AS chart_date,
                          SUM(fc.streams)             AS streams_day,
                          MIN(fc.chart_rank)          AS best_rank_day,
                          COUNT(DISTINCT fc.track_id) AS n_tracks_day
                   FROM fact_chart fc
                            JOIN dim_track dt ON dt.track_id = fc.track_id
                   GROUP BY dt.artist_id, fc.country_id, fc.chart_date
                   ORDER BY dt.artist_id, fc.country_id, fc.chart_date
                   """)
    df["chart_date"] = pd.to_datetime(df["chart_date"])
    return df


def add_names(df: pd.DataFrame) -> pd.DataFrame:
    artists = _read_sql("SELECT artist_id, artist_name FROM dim_artist")
    countries = _read_sql("SELECT country_id, country_code, country_name FROM dim_country")

    df = df.merge(artists, on="artist_id", how="left")
    df = df.merge(countries, on="country_id", how="left")
    return df


def rolling_features_for_group(g: pd.DataFrame, cfg: TourConfig) -> pd.DataFrame:
    """
    Pour un couple (artist_id, country_id), on calcule des features sur le passé
    et une target future.
    """
    g = g.sort_values("chart_date").copy().set_index("chart_date")

    # Rolling lookback
    win = f"{cfg.LOOKBACK_DAYS}D"

    g["lb_streams_sum"] = g["streams_day"].rolling(win).sum()
    g["lb_streams_mean"] = g["streams_day"].rolling(win).mean()
    g["lb_streams_max"] = g["streams_day"].rolling(win).max()
    g["lb_streams_std"] = g["streams_day"].rolling(win).std().fillna(0.0)

    g["lb_tracks_sum"] = g["n_tracks_day"].rolling(win).sum()
    g["lb_tracks_mean"] = g["n_tracks_day"].rolling(win).mean()

    # Rank (plus petit = meilleur)
    g["lb_best_rank_min"] = g["best_rank_day"].rolling(win).min()
    g["lb_best_rank_mean"] = g["best_rank_day"].rolling(win).mean()

    # Momentum : moyenne 7j - moyenne 7j il y a 7j
    g["ma7"] = g["streams_day"].rolling("7D").mean()
    g["ma7_prev"] = g["ma7"].shift(7)
    g["momentum_7d"] = (g["ma7"] - g["ma7_prev"]).fillna(0.0)

    # Target future = somme des streams sur les HORIZON jours suivants
    g["target_future_streams"] = (
        g["streams_day"]
        .shift(-1)  # demain
        .rolling(f"{cfg.HORIZON_DAYS}D")
        .sum()
    )

    g = g.reset_index().rename(columns={"chart_date": "anchor_date"})
    return g


def build_tour_dataset(cfg: TourConfig = TourConfig()) -> pd.DataFrame:
    base = build_daily_artist_country()
    base = add_names(base)

    out = []
    for (_, _), g in base.groupby(["artist_id", "country_id"]):
        out.append(rolling_features_for_group(g, cfg))

    df = pd.concat(out, ignore_index=True)

    # colonnes features
    FEATURES = [
        "lb_streams_sum", "lb_streams_mean", "lb_streams_max", "lb_streams_std",
        "lb_tracks_sum", "lb_tracks_mean",
        "lb_best_rank_min", "lb_best_rank_mean",
        "momentum_7d",
    ]

    # enlever lignes invalides
    df = df.dropna(subset=FEATURES + ["target_future_streams"])

    # ranks manquants -> valeurs par défaut
    df["lb_best_rank_min"] = df["lb_best_rank_min"].fillna(200.0)
    df["lb_best_rank_mean"] = df["lb_best_rank_mean"].fillna(200.0)

    return df


def save_tour_dataset(cfg: TourConfig = TourConfig()) -> None:
    df = build_tour_dataset(cfg)


    df.to_csv(cfg.DATASET_PATH, index=False)
    print(f"✅ Dataset ML Tour Planner sauvegardé : {cfg.DATASET_PATH}")
    print(f"   Lignes : {len(df)} | Colonnes : {len(df.columns)}")


if __name__ == "__main__":
    # dossier processed
    os.makedirs("data/processed", exist_ok=True)

    save_tour_dataset()
