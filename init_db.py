from src.utils.config import get_db_connection


def create_tables():
    conn = get_db_connection()

    try:
        # === DIMENSIONS ===

        conn.execute("""
                     CREATE TABLE IF NOT EXISTS dim_country
                     (
                         country_id   USMALLINT PRIMARY KEY,
                         country_code CHAR(2) NOT NULL UNIQUE,
                         country_name VARCHAR(100)
                     )
                     """)

        conn.execute("""
                     CREATE TABLE IF NOT EXISTS dim_artist
                     (
                         artist_id           UINTEGER PRIMARY KEY,
                         artist_name         VARCHAR(255) NOT NULL UNIQUE,
                         origin_country_code CHAR(2),
                         origin_country_name VARCHAR(100)
                     )
                     """)

        conn.execute("""
                     CREATE TABLE IF NOT EXISTS dim_track
                     (
                         track_id   UINTEGER PRIMARY KEY,
                         artist_id  UINTEGER     NOT NULL,
                         title      VARCHAR(255) NOT NULL,
                         spotify_id CHAR(22),
                         popularity UTINYINT,
                         image_url  VARCHAR(300),
                         UNIQUE (artist_id, title)
                     )
                     """)

        conn.execute("""
                     CREATE TABLE IF NOT EXISTS dim_genre
                     (
                         genre_id USMALLINT PRIMARY KEY,
                         name     VARCHAR(100) NOT NULL UNIQUE
                     )
                     """)

        # === BRIDGE ===

        conn.execute("""
                     CREATE TABLE IF NOT EXISTS track_genre
                     (
                         track_id UINTEGER  NOT NULL,
                         genre_id USMALLINT NOT NULL,
                         PRIMARY KEY (track_id, genre_id)
                     )
                     """)

        # === FACT ===

        conn.execute("""
                     CREATE TABLE IF NOT EXISTS fact_chart
                     (
                         track_id   UINTEGER  NOT NULL,
                         country_id USMALLINT NOT NULL,
                         chart_date DATE      NOT NULL,
                         chart_rank UTINYINT,
                         streams    UINTEGER,
                         PRIMARY KEY (track_id, country_id, chart_date)
                     )
                     """)

        # Un seul index pour les requêtes temporelles
        conn.execute("""
                     CREATE INDEX IF NOT EXISTS idx_fact_chart_date
                         ON fact_chart (chart_date)
                     """)

        # Index composite pour les filtres les plus fréquents(date + country)
        conn.execute("""
                     CREATE INDEX IF NOT EXISTS idx_fact_chart_date_country
                         ON fact_chart (chart_date, country_id);
                     """)

        # Index composite incluant streams pour éviter les lookups (covering index)
        conn.execute("""
                     CREATE INDEX IF NOT EXISTS idx_fact_chart_date_country_streams
                         ON fact_chart (chart_date, country_id, streams);
                     """)

        # Index composite pour les jointures track + date + country
        conn.execute("""
                     CREATE INDEX IF NOT EXISTS idx_fact_chart_track_date_country
                         ON fact_chart (track_id, chart_date, country_id, streams);
                     """)


        conn.commit()
        print("Tables créées avec succès.")

    finally:
        conn.close()


if __name__ == "__main__":
    create_tables()
