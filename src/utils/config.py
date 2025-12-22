import os
# DuckDB is imported lazily inside get_db_connection to allow non-DB commands (e.g., --help) to run
# even if the dependency is not yet installed.

from dotenv import load_dotenv

load_dotenv()

# --- Runtime DB ---
DB_PATH = os.getenv("DB_PATH", "data/geographie_musicale.duckdb")

# --- ETL paths (defaults) ---
RAW_APPLE_CSV_PATH = os.getenv("RAW_APPLE_CSV_PATH", "data/raw/apple_music_data.csv")
PROCESSED_DIR = os.getenv("PROCESSED_DIR", "data/processed")
APPLE_LONG_CSV_PATH = os.getenv("APPLE_LONG_CSV_PATH", os.path.join(PROCESSED_DIR, "apple_music_long.csv"))
UNIQUE_TRACKS_CSV_PATH = os.getenv(
    "UNIQUE_TRACKS_CSV_PATH",
    os.path.join(PROCESSED_DIR, "unique_tracks_to_enrich.csv"),
)
ENRICHED_TRACKS_CSV_PATH = os.getenv(
    "ENRICHED_TRACKS_CSV_PATH",
    os.path.join(PROCESSED_DIR, "enriched_tracks.csv"),
)
SPOTIFY_CACHE_PATH = os.getenv("SPOTIFY_CACHE_PATH", "data/interim/spotify_cache.json")
ARTIST_ORIGIN_CACHE_PATH = os.getenv("ARTIST_ORIGIN_CACHE_PATH", "data/interim/artist_origin_cache.json")
PAYS_CSV_DIR = os.getenv("PAYS_CSV_DIR", os.path.join(PROCESSED_DIR, "pays_csv"))

# --- Reference geo data (kept in repo) ---
GEO_COUNTRIES_GEOJSON_PATH = os.getenv(
    "GEO_COUNTRIES_GEOJSON_PATH",
    "data/geo/ne_110m_admin_0_countries.geojson",
)


def get_spotify_credentials() -> tuple[str, str]:
    client_id = os.getenv("SPOTIFY_CLIENT_ID")
    client_secret = os.getenv("SPOTIFY_CLIENT_SECRET")

    if not client_id or not client_secret:
        raise ValueError(
            "❌ ERREUR : SPOTIFY_CLIENT_ID ou SPOTIFY_CLIENT_SECRET est manquant dans .env"
        )

    return client_id, client_secret


def get_db_connection():
    # DuckDB is embedded/serverless; path persists data, ':memory:' would be ephemeral
    try:
        import duckdb
    except ImportError as exc:
        raise ImportError("duckdb n'est pas installé. Exécutez `pip install -r requirements.txt`. ") from exc

    conn = duckdb.connect(DB_PATH)
    return conn
