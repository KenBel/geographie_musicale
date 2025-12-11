import pandas as pd
import unicodedata

from src.utils.config import get_db_connection

APPLE_LONG_PATH = "data/processed/apple_music_long.csv"
ENRICHED_PATH = "data/processed/enriched_tracks.csv"


def load_dataframes():
    df_long = pd.read_csv(APPLE_LONG_PATH, parse_dates=["date"])
    df_enr = pd.read_csv(ENRICHED_PATH)

    # merge apple + spotify
    df = df_long.merge(
        df_enr,
        on="artist_title",
        how="left",
        suffixes=("", "_spot")
    )

    # colonnes nettoyées pour artiste / titre “propres”
    df["artist_clean"] = df["official_artist"].fillna(df["artist"])
    df["title_clean"] = df["official_track"].fillna(df["title"])

    return df


def insert_dim_country(conn, df):
    cur = conn.cursor()
    countries = sorted(df["country_code"].dropna().unique().tolist())

    cur.execute("SELECT country_id, country_code FROM dim_country;")
    existing = {code: cid for cid, code in cur.fetchall()}

    new_codes = [c for c in countries if c not in existing]

    for code in new_codes:
        cur.execute(
            "INSERT INTO dim_country (country_code, country_name) VALUES (%s, %s)",
            (code, None),
        )

    conn.commit()

    cur.execute("SELECT country_id, country_code FROM dim_country;")
    mapping = {code: cid for cid, code in cur.fetchall()}
    cur.close()
    return mapping


def normalize_name(name: str) -> str:
    if pd.isna(name):
        return None
    # Normalisation Unicode
    name = unicodedata.normalize("NFKC", name)
    # Remove leading / trailing spaces
    name = name.strip()
    # Fix multiple spaces
    name = " ".join(name.split())
    return name


def insert_dim_artist(conn, df):
    cur = conn.cursor()

    # NORMALISATION PROFESSIONNELLE
    artists = (
        df["artist_clean"]
        .dropna()
        .apply(normalize_name)
        .dropna()
        .unique()
        .tolist()
    )

    # artistes déjà existants
    cur.execute("SELECT artist_id, artist_name FROM dim_artist;")
    existing = {name: aid for aid, name in cur.fetchall()}

    new_artists = [a for a in artists if a not in existing]

    # UTILISER INSERT IGNORE POUR NE PLUS AVOIR D'ERREURS
    for name in new_artists:
        cur.execute(
            "INSERT IGNORE INTO dim_artist (artist_name) VALUES (%s)",
            (name,)
        )

    conn.commit()

    # récupérer mapping complet
    cur.execute("SELECT artist_id, artist_name FROM dim_artist;")
    mapping = {name: aid for aid, name in cur.fetchall()}

    cur.close()
    return mapping


def clean_value(v):
    """Convertit nan/NaN/None/'' → None pour MySQL."""
    if pd.isna(v):
        return None
    if isinstance(v, str) and v.strip().lower() == "nan":
        return None
    return v


def insert_dim_track(conn, df, artist_map):
    cur = conn.cursor()

    tracks_unique = (
        df[["artist_clean", "title_clean", "spotify_id", "popularity", "image_url", "preview_url"]]
        .drop_duplicates()
        .dropna(subset=["artist_clean", "title_clean"])
    )

    cur.execute("SELECT track_id, artist_id, title FROM dim_track;")
    existing_rows = cur.fetchall()
    existing = {(aid, title): tid for tid, aid, title in existing_rows}

    to_insert = []

    for _, row in tracks_unique.iterrows():
        a_name = row["artist_clean"]
        title = row["title_clean"]
        aid = artist_map.get(a_name)
        if not aid:
            continue

        key = (aid, title)
        if key in existing:
            continue

        spotify_id = clean_value(row.get("spotify_id"))
        popularity = clean_value(row.get("popularity"))
        image_url = clean_value(row.get("image_url"))
        preview_url = clean_value(row.get("preview_url"))

        to_insert.append((aid, title, spotify_id, popularity, image_url, preview_url))

    if to_insert:
        cur.executemany(
            """
            INSERT
            IGNORE INTO dim_track
            (artist_id, title, spotify_id, popularity, image_url, preview_url)
            VALUES (
            %s,
            %s,
            %s,
            %s,
            %s,
            %s
            )
            """,
            to_insert,
        )
        conn.commit()

    cur.execute("SELECT track_id, artist_id, title FROM dim_track;")
    mapping = {(aid, title): tid for tid, aid, title in cur.fetchall()}

    cur.close()
    return mapping


def insert_dim_genre_and_track_genre(conn, df, track_map, artist_map):
    cur = conn.cursor()

    # construire table (artist_clean, title_clean, genres)
    tmp = df[["artist_clean", "title_clean", "genres"]].drop_duplicates()

    # genres existants
    cur.execute("SELECT genre_id, name FROM dim_genre;")
    existing = {name: gid for gid, name in cur.fetchall()}

    # nouveaux genres
    all_genres = set()
    for g in tmp["genres"].dropna():
        for part in str(g).split(";"):
            name = part.strip()
            if name:
                all_genres.add(name)

    new_genres = [g for g in all_genres if g not in existing]
    for g in new_genres:
        cur.execute("INSERT INTO dim_genre (name) VALUES (%s)", (g,))
    conn.commit()

    cur.execute("SELECT genre_id, name FROM dim_genre;")
    genre_map = {name: gid for gid, name in cur.fetchall()}

    # remplir track_genre
    pairs = set()
    for _, row in tmp.iterrows():
        a = row["artist_clean"]
        t = row["title_clean"]
        genres = row["genres"]

        aid = artist_map.get(a)
        if not aid:
            continue
        tid = track_map.get((aid, t))
        if not tid:
            continue

        if pd.isna(genres):
            continue

        for g in str(genres).split(";"):
            name = g.strip()
            if not name:
                continue
            gid = genre_map.get(name)
            if not gid:
                continue
            pairs.add((tid, gid))

    if pairs:
        cur.executemany(
            "INSERT IGNORE INTO track_genre (track_id, genre_id) VALUES (%s, %s)",
            list(pairs),
        )
        conn.commit()

    cur.close()


def insert_fact_chart(conn, df, country_map, artist_map, track_map):
    cur = conn.cursor()

    df2 = df.copy()
    df2["artist_id"] = df2["artist_clean"].map(artist_map)
    df2["country_id"] = df2["country_code"].map(country_map)
    df2["track_id"] = df2.apply(
        lambda r: track_map.get((r["artist_id"], r["title_clean"])), axis=1
    )

    # enlever lignes invalides
    df2 = df2.dropna(subset=["track_id", "country_id", "date", "rank"])

    rows = []
    for _, r in df2.iterrows():
        rows.append((
            int(r["track_id"]),
            int(r["country_id"]),
            r["date"].date(),  # chart_date
            int(r["rank"]),  # chart_rank
            int(r["streams"]),  # streams
        ))

    cur.executemany(
        """
        INSERT INTO fact_chart
            (track_id, country_id, chart_date, chart_rank, streams)
        VALUES (%s, %s, %s, %s, %s)
        """,
        rows,
    )

    conn.commit()
    cur.close()


def main():
    print("📥 Chargement des DataFrames...")
    df = load_dataframes()

    conn = get_db_connection()

    print("➡️ Insertion dim_country...")
    country_map = insert_dim_country(conn, df)

    print("➡️ Insertion dim_artist...")
    artist_map = insert_dim_artist(conn, df)

    print("➡️ Insertion dim_track...")
    track_map = insert_dim_track(conn, df, artist_map)

    print("➡️ Insertion dim_genre & track_genre...")
    insert_dim_genre_and_track_genre(conn, df, track_map, artist_map)

    print("➡️ Insertion fact_chart...")
    insert_fact_chart(conn, df, country_map, artist_map, track_map)

    conn.close()
    print("🎉 Chargement terminé.")


if __name__ == "__main__":
    main()
