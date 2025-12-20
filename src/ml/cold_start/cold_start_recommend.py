import joblib
import pandas as pd
from src.utils.config import get_db_connection

MODEL_PATH = "models/cold_start_knn.joblib"


def read_sql(sql: str, params=None) -> pd.DataFrame:
    conn = get_db_connection()
    try:
        return pd.read_sql(sql, conn, params=params)
    finally:
        conn.close()


def recommend_countries_for_artists(artist_ids: list[int], top_n: int = 10) -> pd.DataFrame:
    """
    Agrège les streams par pays pour un ensemble d'artistes proches (KNN).
    """
    if not artist_ids:
        return pd.DataFrame()

    placeholders = ",".join(["?"] * len(artist_ids))

    df = read_sql(f"""
        SELECT
            dc.country_id,
            dc.country_code,
            dc.country_name,
            SUM(fc.streams) AS total_streams,
            COUNT(DISTINCT dt.artist_id) AS artists_used
        FROM fact_chart fc
        JOIN dim_track dt ON dt.track_id = fc.track_id
        JOIN dim_country dc ON dc.country_id = fc.country_id
        WHERE dt.artist_id IN ({placeholders})
        GROUP BY dc.country_id, dc.country_code, dc.country_name
        ORDER BY total_streams DESC
        LIMIT {top_n}
    """, params=tuple(int(x) for x in artist_ids))

    return df


def cold_start_predict(
    artist_name: str,
    genres_list: list[str],
    popularity: float,
    top_n: int = 10,
    k_similar: int = 20,
) -> dict:
    """
    1) transforme l'artiste (genres+pop) en vecteur
    2) cherche les K artistes les + proches (KNN)
    3) recommande les pays via leurs streams
    """
    pack = joblib.load(MODEL_PATH)
    preprocessor = pack["preprocessor"]
    knn = pack["knn"]
    artists_df = pack["artists_df"].copy()

    # ligne artiste "fictif"
    fake = pd.DataFrame([{
        "genres_text": " ".join([g.strip().lower() for g in genres_list if g.strip()]),
        "avg_popularity": float(popularity),
    }])

    X_fake = preprocessor.transform(fake)

    # indices des voisins
    distances, indices = knn.kneighbors(X_fake, n_neighbors=k_similar)

    idx_list = indices[0].tolist()
    dist_list = distances[0].tolist()

    neighbors = artists_df.iloc[idx_list].copy()
    neighbors["similarity"] = [1.0 - d for d in dist_list]  # cosine similarity

    # artistes similaires affichés
    similar_artists = neighbors[[
        "artist_id", "artist_name", "avg_popularity", "total_streams",
        "n_countries", "n_tracks", "similarity"
    ]].sort_values("similarity", ascending=False)

    # pays recommandés (uniquement sur ces K artistes)
    artist_ids = similar_artists["artist_id"].astype(int).tolist()
    countries = recommend_countries_for_artists(artist_ids, top_n=top_n)

    # classes High/Medium/Low
    if not countries.empty:
        q25 = float(countries["total_streams"].quantile(0.25))
        q75 = float(countries["total_streams"].quantile(0.75))

        def label(x):
            if x >= q75:
                return "🔴 High Priority"
            if x <= q25:
                return "🟢 Low Priority"
            return "🟠 Medium Priority"

        countries["priority_class"] = countries["total_streams"].apply(label)

    return {
        "input_artist": artist_name,
        "k_similar": k_similar,
        "similar_artists": similar_artists.head(20),
        "recommended_countries": countries,
    }
