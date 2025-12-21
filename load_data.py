from typing import Optional

import pandas as pd
import pycountry
import unicodedata

from src.utils.config import (
    APPLE_LONG_CSV_PATH,
    ENRICHED_TRACKS_CSV_PATH,
    get_db_connection,
)

APPLE_LONG_PATH = APPLE_LONG_CSV_PATH
ENRICHED_PATH = ENRICHED_TRACKS_CSV_PATH


def resolve_country_name(code: str) -> Optional[str]:
    if not code:
        return None
    key = str(code).upper()
    c = pycountry.countries.get(alpha_2=key)
    if c:
        return c.name
    alt_map = {"UK": "GB"}
    if key in alt_map:
        c = pycountry.countries.get(alpha_2=alt_map[key])
        if c:
            return c.name
    return None


def normalize_name(name: Optional[str]) -> Optional[str]:
    if pd.isna(name) or name is None:
        return None
    name = unicodedata.normalize("NFKC", str(name))
    name = name.strip()
    if not name:
        return None
    name = " ".join(name.split())
    return name


def clean_value(v):
    if pd.isna(v):
        return None
    if isinstance(v, str) and v.strip().lower() == "nan":
        return None
    return v


def load_and_prepare_data(
    apple_long_path: str | None = None,
    enriched_path: str | None = None,
    date_start: str | None = None,
    date_end: str | None = None,
) -> pd.DataFrame:
    """Charge et prépare les données en une seule passe."""
    print("📥 Chargement des CSVs...")

    df_long = pd.read_csv(apple_long_path or APPLE_LONG_PATH, parse_dates=["date"])
    df_enr = pd.read_csv(enriched_path or ENRICHED_PATH)

    print(f"   → apple_long: {len(df_long):,} lignes")
    print(f"   → enriched: {len(df_enr):,} lignes")

    # Filtrer par date AVANT le merge
    if date_start:
        df_long = df_long[df_long["date"] >= pd.to_datetime(date_start)]
    if date_end:
        df_long = df_long[df_long["date"] <= pd.to_datetime(date_end)]

    print(f"   → Après filtre date: {len(df_long):,} lignes")

    # Merge
    df = df_long.merge(df_enr, on="artist_title", how="left", suffixes=("", "_spot"))

    # Colonnes nettoyées
    df["artist_clean"] = df["official_artist"].fillna(df["artist"]).apply(normalize_name)
    df["title_clean"] = df["official_track"].fillna(df["title"])

    # Nettoyer les valeurs
    for col in ["spotify_id", "popularity", "image_url", "genres"]:
        if col in df.columns:
            df[col] = df[col].apply(clean_value)

    # Convertir date en DATE
    df["chart_date"] = df["date"].dt.date

    print(f"   → DataFrame préparé: {len(df):,} lignes")
    return df


def get_next_id(conn, table: str, id_col: str) -> int:
    """Récupère le prochain ID disponible."""
    result = conn.execute(f"SELECT COALESCE(MAX({id_col}), 0) + 1 FROM {table}").fetchone()
    return result[0]


def insert_dim_country(conn, df: pd.DataFrame) -> dict:
    """Insère les pays et retourne le mapping code -> id."""
    print("➡️ Insertion dim_country...")

    # Pays uniques
    codes = df["country_code"].dropna().unique().tolist()

    # Existants
    existing = dict(conn.execute("SELECT country_code, country_id FROM dim_country").fetchall())

    # Nouveaux
    new_codes = [c for c in codes if c not in existing]

    if new_codes:
        next_id = get_next_id(conn, "dim_country", "country_id")
        rows = []
        for i, code in enumerate(new_codes):
            rows.append((next_id + i, code, resolve_country_name(code)))

        df_new = pd.DataFrame(rows, columns=["country_id", "country_code", "country_name"])
        conn.register("tmp_countries", df_new)
        conn.execute("INSERT INTO dim_country SELECT * FROM tmp_countries")
        conn.unregister("tmp_countries")
        conn.commit()

    # Mapping final
    country_map = dict(conn.execute("SELECT country_code, country_id FROM dim_country").fetchall())
    print(f"   → {len(country_map)} pays")
    return country_map


def insert_dim_artist(conn, df: pd.DataFrame) -> dict:
    """Insère les artistes et retourne le mapping name -> id."""
    print("➡️ Insertion dim_artist...")

    # Artistes uniques
    artists = df["artist_clean"].dropna().unique().tolist()

    # Existants
    existing = dict(conn.execute("SELECT artist_name, artist_id FROM dim_artist").fetchall())

    # Nouveaux
    new_artists = [a for a in artists if a not in existing]

    if new_artists:
        next_id = get_next_id(conn, "dim_artist", "artist_id")
        rows = [(next_id + i, name, None, None) for i, name in enumerate(new_artists)]

        df_new = pd.DataFrame(rows, columns=["artist_id", "artist_name", "origin_country_code", "origin_country_name"])
        conn.register("tmp_artists", df_new)
        conn.execute("INSERT INTO dim_artist SELECT * FROM tmp_artists")
        conn.unregister("tmp_artists")
        conn.commit()

    # Mapping final
    artist_map = dict(conn.execute("SELECT artist_name, artist_id FROM dim_artist").fetchall())
    print(f"   → {len(artist_map)} artistes")
    return artist_map


def insert_dim_track(conn, df: pd.DataFrame, artist_map: dict) -> dict:
    """Insère les tracks et retourne le mapping (artist_id, title) -> track_id."""
    print("➡️ Insertion dim_track...")

    # Tracks uniques
    df_tracks = (
        df[["artist_clean", "title_clean", "spotify_id", "popularity", "image_url"]]
        .drop_duplicates(subset=["artist_clean", "title_clean"])
        .dropna(subset=["artist_clean", "title_clean"])
        .copy()
    )
    df_tracks["artist_id"] = df_tracks["artist_clean"].map(artist_map)
    df_tracks = df_tracks.dropna(subset=["artist_id"])
    df_tracks["artist_id"] = df_tracks["artist_id"].astype(int)

    # Existants
    existing = {
        (aid, title): tid
        for aid, title, tid in conn.execute(
            "SELECT artist_id, title, track_id FROM dim_track"
        ).fetchall()
    }

    # Filtrer les nouveaux
    new_tracks = []
    for _, row in df_tracks.iterrows():
        key = (row["artist_id"], row["title_clean"])
        if key not in existing:
            new_tracks.append(row)

    if new_tracks:
        next_id = get_next_id(conn, "dim_track", "track_id")
        rows = []
        for i, row in enumerate(new_tracks):
            popularity = int(row["popularity"]) if pd.notna(row["popularity"]) else None
            # Tronquer spotify_id à 22 chars si nécessaire
            spotify_id = str(row["spotify_id"])[:22] if pd.notna(row["spotify_id"]) else None
            # Tronquer image_url à 300 chars
            image_url = str(row["image_url"])[:300] if pd.notna(row["image_url"]) else None

            rows.append((
                next_id + i,
                int(row["artist_id"]),
                row["title_clean"],
                spotify_id,
                popularity,
                image_url,
            ))

        df_new = pd.DataFrame(rows, columns=["track_id", "artist_id", "title", "spotify_id", "popularity", "image_url"])
        conn.register("tmp_tracks", df_new)
        conn.execute("INSERT INTO dim_track SELECT * FROM tmp_tracks")
        conn.unregister("tmp_tracks")
        conn.commit()

    # Mapping final
    track_map = {
        (aid, title): tid
        for aid, title, tid in conn.execute(
            "SELECT artist_id, title, track_id FROM dim_track"
        ).fetchall()
    }
    print(f"   → {len(track_map)} tracks")
    return track_map


def insert_dim_genre(conn, df: pd.DataFrame) -> dict:
    """Insère les genres et retourne le mapping name -> id."""
    print("➡️ Insertion dim_genre...")

    # Extraire tous les genres uniques
    all_genres = set()
    for g in df["genres"].dropna():
        for part in str(g).split(";"):
            name = part.strip()
            if name:
                all_genres.add(name)

    # Existants
    existing = dict(conn.execute("SELECT name, genre_id FROM dim_genre").fetchall())

    # Nouveaux
    new_genres = [g for g in all_genres if g not in existing]

    if new_genres:
        next_id = get_next_id(conn, "dim_genre", "genre_id")
        rows = [(next_id + i, name) for i, name in enumerate(new_genres)]

        df_new = pd.DataFrame(rows, columns=["genre_id", "name"])
        conn.register("tmp_genres", df_new)
        conn.execute("INSERT INTO dim_genre SELECT * FROM tmp_genres")
        conn.unregister("tmp_genres")
        conn.commit()

    # Mapping final
    genre_map = dict(conn.execute("SELECT name, genre_id FROM dim_genre").fetchall())
    print(f"   → {len(genre_map)} genres")
    return genre_map


def insert_track_genre(conn, df: pd.DataFrame, track_map: dict, artist_map: dict, genre_map: dict):
    """Insère les associations track-genre."""
    print("➡️ Insertion track_genre...")

    tmp = df[["artist_clean", "title_clean", "genres"]].drop_duplicates()

    pairs = set()
    for _, row in tmp.iterrows():
        aid = artist_map.get(row["artist_clean"])
        if not aid:
            continue
        tid = track_map.get((aid, row["title_clean"]))
        if not tid:
            continue
        genres = row["genres"]
        if pd.isna(genres):
            continue
        for g in str(genres).split(";"):
            name = g.strip()
            gid = genre_map.get(name)
            if gid:
                pairs.add((tid, gid))

    if pairs:
        df_tg = pd.DataFrame(list(pairs), columns=["track_id", "genre_id"])
        conn.register("tmp_track_genre", df_tg)
        conn.execute("""
            INSERT OR IGNORE INTO track_genre 
            SELECT * FROM tmp_track_genre
        """)
        conn.unregister("tmp_track_genre")
        conn.commit()

    print(f"   → {len(pairs)} associations track-genre")


def insert_fact_chart(conn, df: pd.DataFrame, country_map: dict, artist_map: dict, track_map: dict):
    """Insère fact_chart en bulk."""
    print("➡️ Insertion fact_chart...")

    # Préparer le DataFrame
    df_fact = df[["artist_clean", "title_clean", "country_code", "chart_date", "rank", "streams"]].copy()

    # Mapper les IDs
    df_fact["artist_id"] = df_fact["artist_clean"].map(artist_map)
    df_fact["country_id"] = df_fact["country_code"].map(country_map)

    # Mapper track_id
    df_fact["track_id"] = df_fact.apply(
        lambda r: track_map.get((r["artist_id"], r["title_clean"])) if pd.notna(r["artist_id"]) else None,
        axis=1,
    )

    # Filtrer les lignes valides
    df_fact = df_fact.dropna(subset=["track_id", "country_id", "chart_date", "rank"])

    # Convertir en types corrects (compacts)
    df_fact["track_id"] = df_fact["track_id"].astype("uint32")
    df_fact["country_id"] = df_fact["country_id"].astype("uint16")
    df_fact["chart_rank"] = df_fact["rank"].astype("uint8")
    df_fact["streams"] = pd.to_numeric(df_fact["streams"], errors="coerce").fillna(0).astype("uint32")

    # Sélectionner et dédupliquer
    df_insert = df_fact[["track_id", "country_id", "chart_date", "chart_rank", "streams"]]
    df_insert = df_insert.drop_duplicates(subset=["track_id", "country_id", "chart_date"], keep="last")

    print(f"   → {len(df_insert):,} lignes à insérer (après dédup)")

    # Insertion bulk
    conn.register("tmp_fact", df_insert)
    conn.execute("""
        INSERT OR IGNORE INTO fact_chart (track_id, country_id, chart_date, chart_rank, streams)
        SELECT track_id, country_id, chart_date, chart_rank, streams
        FROM tmp_fact
    """)
    conn.unregister("tmp_fact")
    conn.commit()

    count = conn.execute("SELECT COUNT(*) FROM fact_chart").fetchone()[0]
    print(f"   → fact_chart contient maintenant {count:,} lignes")


def optimize_database(conn):
    """Optimise et compacte la base."""
    print("🗜️ Optimisation de la base...")
    conn.execute("CHECKPOINT")
    print("   → Base optimisée")


def _delete_all_rows(conn) -> None:
    """Supprime toutes les données."""
    print("🧹 Suppression des données existantes...")
    conn.execute("DELETE FROM fact_chart")
    conn.execute("DELETE FROM track_genre")
    conn.execute("DELETE FROM dim_genre")
    conn.execute("DELETE FROM dim_track")
    conn.execute("DELETE FROM dim_artist")
    conn.execute("DELETE FROM dim_country")
    conn.commit()


def main(
    *,
    mode: str = "append",
    date_start: str | None = None,
    date_end: str | None = None,
    apple_long_path: str | None = None,
    enriched_path: str | None = None,
):
    """Load processed CSVs into DuckDB.

    mode:
      - append: insert new rows, keep existing
      - replace: wipe tables then insert (full reload)
    """
    conn = get_db_connection()

    try:
        if mode not in {"append", "replace"}:
            raise ValueError("mode must be 'append' or 'replace'")

        if mode == "replace":
            _delete_all_rows(conn)

        # Charger et préparer les données
        df = load_and_prepare_data(
            apple_long_path=apple_long_path,
            enriched_path=enriched_path,
            date_start=date_start,
            date_end=date_end,
        )

        # Insérer les dimensions
        country_map = insert_dim_country(conn, df)
        artist_map = insert_dim_artist(conn, df)
        track_map = insert_dim_track(conn, df, artist_map)
        genre_map = insert_dim_genre(conn, df)

        # Insérer bridge
        insert_track_genre(conn, df, track_map, artist_map, genre_map)

        # Insérer facts
        insert_fact_chart(conn, df, country_map, artist_map, track_map)

        # Optimiser
        optimize_database(conn)

        print("🎉 Chargement terminé.")

    except Exception as e:
        print(f"❌ Erreur durant le chargement: {e}")
        try:
            conn.rollback()
        except Exception:
            pass
        raise
    finally:
        conn.close()


if __name__ == "__main__":
    main(mode="replace")