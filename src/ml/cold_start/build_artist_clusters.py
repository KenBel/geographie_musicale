import os
import joblib
import pandas as pd

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.preprocessing import StandardScaler
from sklearn.compose import ColumnTransformer
from sklearn.pipeline import Pipeline
from sklearn.neighbors import NearestNeighbors

from src.utils.config import get_db_connection


MODEL_PATH = "models/cold_start_knn.joblib"


def read_sql(sql: str, params=None) -> pd.DataFrame:
    conn = get_db_connection()
    try:
        return pd.read_sql(sql, conn, params=params)
    finally:
        conn.close()


def build_artist_table() -> pd.DataFrame:
    """
    Table artiste-level :
    - genres_text (agrégé)
    - avg_popularity
    - total_streams (pour affichage uniquement, pas comme feature principale)
    """
    df = read_sql("""
        SELECT
            da.artist_id,
            da.artist_name,
            COALESCE(GROUP_CONCAT(DISTINCT dg.name), '') AS genres_text,
            AVG(dt.popularity) AS avg_popularity,
            SUM(fc.streams) AS total_streams,
            COUNT(DISTINCT fc.country_id) AS n_countries,
            COUNT(DISTINCT dt.track_id) AS n_tracks
        FROM dim_artist da
        JOIN dim_track dt ON dt.artist_id = da.artist_id
        LEFT JOIN track_genre tg ON tg.track_id = dt.track_id
        LEFT JOIN dim_genre dg ON dg.genre_id = tg.genre_id
        LEFT JOIN fact_chart fc ON fc.track_id = dt.track_id
        GROUP BY da.artist_id, da.artist_name
    """)

    df["genres_text"] = df["genres_text"].fillna("").astype(str).str.replace(",", " ", regex=False)
    df["avg_popularity"] = df["avg_popularity"].fillna(0.0)

    # colonnes utiles pour affichage / agrégations
    df["total_streams"] = df["total_streams"].fillna(0.0)
    df["n_countries"] = df["n_countries"].fillna(0).astype(int)
    df["n_tracks"] = df["n_tracks"].fillna(0).astype(int)

    df["artist_name"] = df["artist_name"].fillna("").astype(str).str.strip()

    return df


def train_and_save(n_neighbors: int = 20) -> None:
    df = build_artist_table()
    if df.empty:
        raise ValueError("❌ Base vide : aucun artiste trouvé.")

    # IMPORTANT :
    # On fait la similarité sur (genres_text + avg_popularity)
    # => ça varie vraiment selon l'artiste Spotify !
    preprocessor = ColumnTransformer(
        transformers=[
            ("genres", TfidfVectorizer(max_features=500), "genres_text"),
            ("pop", Pipeline([("scaler", StandardScaler())]), ["avg_popularity"]),
        ],
        remainder="drop"
    )

    # On garde preprocessor séparé du KNN pour réutiliser facilement
    X = preprocessor.fit_transform(df)

    knn = NearestNeighbors(n_neighbors=n_neighbors, metric="cosine")
    knn.fit(X)

    os.makedirs("models", exist_ok=True)
    joblib.dump(
        {
            "preprocessor": preprocessor,
            "knn": knn,
            "artists_df": df,
        },
        MODEL_PATH
    )

    print(f"✅ Modèle KNN cold start sauvegardé : {MODEL_PATH}")
    print(df[["artist_id", "artist_name", "avg_popularity"]].head(10).to_string(index=False))


if __name__ == "__main__":
    train_and_save(n_neighbors=20)
