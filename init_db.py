from src.utils.config import get_db_connection


def create_tables():
    conn = get_db_connection()
    cur = conn.cursor()

    # Dim Country
    cur.execute("""
                CREATE TABLE IF NOT EXISTS dim_country
                (
                    country_id
                    INT
                    AUTO_INCREMENT
                    PRIMARY
                    KEY,
                    country_code
                    VARCHAR
                (
                    2
                ) NOT NULL UNIQUE,
                    country_name VARCHAR
                (
                    100
                )
                    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
                """)

    # Dim Artist
    cur.execute("""
                CREATE TABLE IF NOT EXISTS dim_artist
                (
                    artist_id
                    INT
                    AUTO_INCREMENT
                    PRIMARY
                    KEY,
                    artist_name
                    VARCHAR
                (
                    255
                ) NOT NULL,
                    UNIQUE KEY uq_artist_name
                (
                    artist_name
                )
                    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
                """)

    # Dim Track
    cur.execute("""
                CREATE TABLE IF NOT EXISTS dim_track
                (
                    track_id
                    INT
                    AUTO_INCREMENT
                    PRIMARY
                    KEY,
                    artist_id
                    INT
                    NOT
                    NULL,
                    title
                    VARCHAR
                (
                    255
                ) NOT NULL,
                    spotify_id VARCHAR
                (
                    50
                ),
                    popularity INT,
                    image_url TEXT,
                    preview_url TEXT,
                    CONSTRAINT fk_track_artist
                    FOREIGN KEY
                (
                    artist_id
                ) REFERENCES dim_artist
                (
                    artist_id
                )
                    ON DELETE RESTRICT
                    ON UPDATE CASCADE,
                    UNIQUE KEY uq_track_artist_title
                (
                    artist_id,
                    title
                )
                    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
                """)

    # Dim Genre
    cur.execute("""
                CREATE TABLE IF NOT EXISTS dim_genre
                (
                    genre_id
                    INT
                    AUTO_INCREMENT
                    PRIMARY
                    KEY,
                    name
                    VARCHAR
                (
                    100
                ) NOT NULL UNIQUE
                    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
                """)

    # Track-Genre (N-N)
    cur.execute("""
                CREATE TABLE IF NOT EXISTS track_genre
                (
                    track_id
                    INT
                    NOT
                    NULL,
                    genre_id
                    INT
                    NOT
                    NULL,
                    PRIMARY
                    KEY
                (
                    track_id,
                    genre_id
                ),
                    CONSTRAINT fk_tg_track
                    FOREIGN KEY
                (
                    track_id
                ) REFERENCES dim_track
                (
                    track_id
                )
                    ON DELETE CASCADE
                    ON UPDATE CASCADE,
                    CONSTRAINT fk_tg_genre
                    FOREIGN KEY
                (
                    genre_id
                ) REFERENCES dim_genre
                (
                    genre_id
                )
                    ON DELETE CASCADE
                    ON UPDATE CASCADE
                    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
                """)

    # Fact Chart
    cur.execute("""
                CREATE TABLE IF NOT EXISTS fact_chart
                (
                    id
                    INT
                    AUTO_INCREMENT
                    PRIMARY
                    KEY,
                    track_id
                    INT,
                    country_id
                    INT,
                    chart_date
                    DATE,
                    chart_rank
                    INT,
                    streams
                    BIGINT,
                    CONSTRAINT
                    fk_fact_track
                    FOREIGN
                    KEY
                (
                    track_id
                ) REFERENCES dim_track
                (
                    track_id
                ),
                    CONSTRAINT fk_fact_country FOREIGN KEY
                (
                    country_id
                ) REFERENCES dim_country
                (
                    country_id
                )
                    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
                """)

    conn.commit()
    cur.close()
    conn.close()
    print("✅ Tables créées avec succès.")


if __name__ == "__main__":
    create_tables()
