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


def load_dataframes(apple_long_path: str | None = None, enriched_path: str | None = None):
    df_long = pd.read_csv(apple_long_path or APPLE_LONG_PATH, parse_dates=["date"])
    df_enr = pd.read_csv(enriched_path or ENRICHED_PATH)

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


def resolve_country_name(code: str):
    if not code:
        return None
    key = str(code).upper()
    # try direct
    c = pycountry.countries.get(alpha_2=key)
    if c:
        return c.name
    # special-case
    alt_map = {"UK": "GB"}
    if key in alt_map:
        c = pycountry.countries.get(alpha_2=alt_map[key])
        if c:
            return c.name
    return None


def insert_dim_country(conn, df):
    cur = conn.cursor()
    countries = sorted(df["country_code"].dropna().unique().tolist())

    cur.execute("SELECT country_id, country_code FROM dim_country;")
    existing = {code: cid for cid, code in cur.fetchall()}

    new_codes = [c for c in countries if c not in existing]

    for code in new_codes:
        try:
            cur.execute(
                "INSERT INTO dim_country (country_code, country_name) VALUES (?, ?)",
                (code, resolve_country_name(code)),
            )
        except Exception as e:
            print(f"❌ Erreur insertion pays '{code}': {e}")

    conn.commit()

    cur.execute("SELECT country_id, country_code FROM dim_country;")
    mapping = {code: cid for cid, code in cur.fetchall()}
    cur.close()
    return mapping


def normalize_name(name: Optional[str]) -> Optional[str]:
    if pd.isna(name) or name is None:
        return None
    name = unicodedata.normalize("NFKC", str(name))
    name = name.strip()
    if not name:
        return None
    name = " ".join(name.split())
    return name


def insert_dim_artist(conn, df):
    cur = conn.cursor()

    artists = (
        df["artist_clean"]
        .dropna()
        .apply(normalize_name)
        .dropna()
        .unique()
        .tolist()
    )

    cur.execute("SELECT artist_id, artist_name FROM dim_artist;")
    existing = {name: aid for aid, name in cur.fetchall()}

    new_artists = [a for a in artists if a not in existing]

    for name in new_artists:
        try:
            cur.execute(
                "INSERT OR IGNORE INTO dim_artist (artist_name) VALUES (?)",
                (name,)
            )
        except Exception as e:
            print(f"❌ Erreur insertion artiste '{name}': {e}")

    conn.commit()

    cur.execute("SELECT artist_id, artist_name FROM dim_artist;")
    mapping = {name: aid for aid, name in cur.fetchall()}

    cur.close()
    return mapping


def clean_value(v):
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
        try:
            cur.executemany(
                """
                INSERT
                OR IGNORE INTO dim_track
                (artist_id, title, spotify_id, popularity, image_url, preview_url)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                to_insert,
            )
            conn.commit()
        except Exception as e:
            print(f"❌ Erreur insertion tracks: {e}")
            conn.rollback()

    cur.execute("SELECT track_id, artist_id, title FROM dim_track;")
    mapping = {(aid, title): tid for tid, aid, title in cur.fetchall()}

    cur.close()
    return mapping


def insert_dim_genre_and_track_genre(conn, df, track_map, artist_map):
    cur = conn.cursor()

    tmp = df[["artist_clean", "title_clean", "genres"]].drop_duplicates()

    cur.execute("SELECT genre_id, name FROM dim_genre;")
    existing = {name: gid for gid, name in cur.fetchall()}

    all_genres = set()
    for g in tmp["genres"].dropna():
        for part in str(g).split(";"):
            name = part.strip()
            if name:
                all_genres.add(name)

    new_genres = [g for g in all_genres if g not in existing]
    for g in new_genres:
        cur.execute("INSERT INTO dim_genre (name) VALUES (?)", (g,))
    conn.commit()

    cur.execute("SELECT genre_id, name FROM dim_genre;")
    genre_map = {name: gid for gid, name in cur.fetchall()}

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
        try:
            cur.executemany(
                "INSERT OR IGNORE INTO track_genre (track_id, genre_id) VALUES (?, ?)",
                list(pairs),
            )
            conn.commit()
        except Exception as e:
            print(f"❌ Erreur insertion track_genre: {e}")
            conn.rollback()

    cur.close()


def insert_fact_chart(conn, df, country_map, artist_map, track_map):
    cur = conn.cursor()

    df2 = df.copy()
    df2["artist_id"] = df2["artist_clean"].map(artist_map)
    df2["country_id"] = df2["country_code"].map(country_map)
    df2["track_id"] = df2.apply(
        lambda r: track_map.get((r["artist_id"], r["title_clean"])), axis=1
    )

    df2 = df2.dropna(subset=["track_id", "country_id", "date", "rank"])

    rows = []
    for _, r in df2.iterrows():
        try:
            rows.append((
                int(r["track_id"]),
                int(r["country_id"]),
                r["date"].isoformat(),
                int(r["rank"]),
                int(r["streams"]),
            ))
        except Exception as e:
            print(f"❌ Erreur conversion ligne fact_chart: {e}")
            continue

    if rows:
        try:
            cur.executemany(
                """
                INSERT OR IGNORE INTO fact_chart
                    (track_id, country_id, chart_date, chart_rank, streams)
                VALUES (?, ?, ?, ?, ?)
                """,
                rows,
            )
            conn.commit()
        except Exception as e:
            print(f"❌ Erreur insertion fact_chart: {e}")
            conn.rollback()
    cur.close()


def refresh_aggregates(conn, date_start: str | None = None, date_end: str | None = None) -> None:
    """Refresh materialized aggregates used by the UI.

    Uses substr(chart_date,1,10) as the day key (YYYY-MM-DD).
    If a date range is provided, only that slice is refreshed.
    """
    cur = conn.cursor()
    try:
        where = ""
        params: list = []
        if date_start and date_end:
            where = "WHERE substr(chart_date,1,10) BETWEEN ? AND ?"
            params = [date_start, date_end]

            # Delete slice first (idempotent)
            cur.execute(
                "DELETE FROM fact_day WHERE chart_day BETWEEN ? AND ?",
                (date_start, date_end),
            )
            cur.execute(
                "DELETE FROM fact_day_country WHERE chart_day BETWEEN ? AND ?",
                (date_start, date_end),
            )
            cur.execute(
                "DELETE FROM fact_day_country_track WHERE chart_day BETWEEN ? AND ?",
                (date_start, date_end),
            )
            cur.execute(
                "DELETE FROM fact_day_country_genre WHERE chart_day BETWEEN ? AND ?",
                (date_start, date_end),
            )
        else:
            # Full rebuild
            cur.execute("DELETE FROM fact_day")
            cur.execute("DELETE FROM fact_day_country")
            cur.execute("DELETE FROM fact_day_country_track")
            cur.execute("DELETE FROM fact_day_country_genre")

        cur.execute(
            f"""
            INSERT INTO fact_day (chart_day, total_streams)
            SELECT substr(chart_date,1,10) AS chart_day, SUM(streams) AS total_streams
            FROM fact_chart
            {where}
            GROUP BY substr(chart_date,1,10)
            """,
            params,
        )

        cur.execute(
            f"""
            INSERT INTO fact_day_country (chart_day, country_id, total_streams)
            SELECT substr(chart_date,1,10) AS chart_day, country_id, SUM(streams) AS total_streams
            FROM fact_chart
            {where}
            GROUP BY substr(chart_date,1,10), country_id
            """,
            params,
        )

        cur.execute(
            f"""
            INSERT INTO fact_day_country_track (chart_day, country_id, track_id, total_streams)
            SELECT substr(chart_date,1,10) AS chart_day, country_id, track_id, SUM(streams) AS total_streams
            FROM fact_chart
            {where}
            GROUP BY substr(chart_date,1,10), country_id, track_id
            """,
            params,
        )

        # Genres aggregate: join track_genre once during refresh instead of at query time
        cur.execute(
            f"""
            INSERT INTO fact_day_country_genre (chart_day, country_id, genre_id, total_streams)
            SELECT substr(fc.chart_date,1,10) AS chart_day,
                   fc.country_id,
                   tg.genre_id,
                   SUM(fc.streams) AS total_streams
            FROM fact_chart fc
            JOIN track_genre tg ON tg.track_id = fc.track_id
            {where.replace('chart_date', 'fc.chart_date')}
            GROUP BY substr(fc.chart_date,1,10), fc.country_id, tg.genre_id
            """,
            params,
        )

        conn.commit()
    finally:
        cur.close()


def _delete_all_rows(conn) -> None:
    """Delete all data (keep schema). Order matters because of FK constraints."""
    cur = conn.cursor()
    try:
        cur.execute("DELETE FROM fact_chart")
        cur.execute("DELETE FROM track_genre")
        cur.execute("DELETE FROM dim_genre")
        cur.execute("DELETE FROM dim_track")
        cur.execute("DELETE FROM dim_artist")
        cur.execute("DELETE FROM dim_country")
        conn.commit()
    finally:
        cur.close()


def main(
    *,
    mode: str = "append",
    date_start: str | None = None,
    date_end: str | None = None,
    apple_long_path: str | None = None,
    enriched_path: str | None = None,
):
    """Load processed CSVs into SQLite.

    mode:
      - append: insert new rows, keep existing
      - replace: wipe tables then insert (full reload)

    date_start/date_end: optional ISO dates (YYYY-MM-DD) to restrict fact rows.
    """

    print("📥 Chargement des DataFrames...")
    df = load_dataframes(apple_long_path=apple_long_path, enriched_path=enriched_path)

    if date_start:
        df = df[df["date"] >= pd.to_datetime(date_start)]
    if date_end:
        df = df[df["date"] <= pd.to_datetime(date_end)]

    conn = get_db_connection()

    try:
        if mode not in {"append", "replace"}:
            raise ValueError("mode must be 'append' or 'replace'")

        if mode == "replace":
            print("🧹 Mode replace: suppression des données existantes...")
            _delete_all_rows(conn)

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

        print("➡️ Refresh aggregates...")
        refresh_aggregates(conn, date_start=date_start, date_end=date_end)

        print("🎉 Chargement terminé.")
    except Exception as e:
        print(f"❌ Erreur durant le chargement: {e}")
        conn.rollback()
        raise
    finally:
        conn.close()


if __name__ == "__main__":
    main(mode="append")
