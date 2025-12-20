import os
import sqlite3

from dotenv import load_dotenv

load_dotenv()

# --- Runtime DB ---
DB_PATH = os.getenv("DB_PATH", "data/geographie_musicale.sqlite")

# --- ETL paths (defaults) ---
RAW_APPLE_CSV_PATH = os.getenv("RAW_APPLE_CSV_PATH", "data/raw/apple_music_datal.csv")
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
    conn = sqlite3.connect(DB_PATH, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn
