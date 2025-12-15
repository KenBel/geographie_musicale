from src.utils.config import get_db_connection


def create_tables():
    conn = get_db_connection()
    cur = conn.cursor()

    try:
        cur.execute("""
                    CREATE TABLE IF NOT EXISTS dim_country
                    (
                        country_id   INTEGER PRIMARY KEY AUTOINCREMENT,
                        country_code VARCHAR(2) NOT NULL UNIQUE,
                        country_name VARCHAR(100)
                    )
                    """)

        cur.execute("""
                    CREATE TABLE IF NOT EXISTS dim_artist
                    (
                        artist_id   INTEGER PRIMARY KEY AUTOINCREMENT,
                        artist_name VARCHAR(255) NOT NULL UNIQUE
                    )
                    """)

        cur.execute("""
                    CREATE TABLE IF NOT EXISTS dim_track
                    (
                        track_id    INTEGER PRIMARY KEY AUTOINCREMENT,
                        artist_id   INTEGER      NOT NULL,
                        title       VARCHAR(255) NOT NULL,
                        spotify_id  VARCHAR(50),
                        popularity  INTEGER,
                        image_url   TEXT,
                        preview_url TEXT,
                        FOREIGN KEY (artist_id) REFERENCES dim_artist (artist_id) ON DELETE RESTRICT ON UPDATE CASCADE,
                        UNIQUE (artist_id, title)
                    )
                    """)

        cur.execute("""
                    CREATE TABLE IF NOT EXISTS dim_genre
                    (
                        genre_id INTEGER PRIMARY KEY AUTOINCREMENT,
                        name     VARCHAR(100) NOT NULL UNIQUE
                    )
                    """)

        cur.execute("""
                    CREATE TABLE IF NOT EXISTS track_genre
                    (
                        track_id INTEGER NOT NULL,
                        genre_id INTEGER NOT NULL,
                        PRIMARY KEY (track_id, genre_id),
                        FOREIGN KEY (track_id) REFERENCES dim_track (track_id) ON DELETE CASCADE ON UPDATE CASCADE,
                        FOREIGN KEY (genre_id) REFERENCES dim_genre (genre_id) ON DELETE CASCADE ON UPDATE CASCADE
                    )
                    """)

        cur.execute("""
                    CREATE TABLE IF NOT EXISTS fact_chart
                    (
                        id         INTEGER PRIMARY KEY AUTOINCREMENT,
                        track_id   INTEGER,
                        country_id INTEGER,
                        chart_date DATE,
                        chart_rank INTEGER,
                        streams    INTEGER,
                        FOREIGN KEY (track_id) REFERENCES dim_track (track_id) ON DELETE CASCADE ON UPDATE CASCADE,
                        FOREIGN KEY (country_id) REFERENCES dim_country (country_id) ON DELETE CASCADE ON UPDATE CASCADE
                    )
                    """)

        cur.execute("""
                    CREATE INDEX IF NOT EXISTS idx_fact_chart_track
                        ON fact_chart (track_id)
                    """)

        cur.execute("""
                    CREATE INDEX IF NOT EXISTS idx_fact_chart_country
                        ON fact_chart (country_id)
                    """)

        cur.execute("""
                    CREATE INDEX IF NOT EXISTS idx_fact_chart_date
                        ON fact_chart (chart_date)
                    """)

        cur.execute("""
                    CREATE INDEX IF NOT EXISTS idx_track_genre_track
                        ON track_genre (track_id)
                    """)

        cur.execute("""
                    CREATE INDEX IF NOT EXISTS idx_track_genre_genre
                        ON track_genre (genre_id)
                    """)

        cur.execute("""
                    CREATE INDEX IF NOT EXISTS idx_dim_track_artist
                        ON dim_track (artist_id)
                    """)

        # Additional indexes for genre queries optimization
        cur.execute("""
                    CREATE INDEX IF NOT EXISTS idx_fact_chart_track_country
                        ON fact_chart (track_id, country_id)
                    """)

        cur.execute("""
                    CREATE INDEX IF NOT EXISTS idx_dim_genre_name
                        ON dim_genre (name)
                    """)

        cur.execute("""
                    CREATE INDEX IF NOT EXISTS idx_track_genre_genre_track
                        ON track_genre (genre_id, track_id)
                    """)

        conn.commit()
        print("Tables créées avec succès.")
    except Exception as e:
        print(f"Erreur création tables: {e}")
        conn.rollback()
        raise
    finally:
        cur.close()
        conn.close()


if __name__ == "__main__":
    create_tables()
