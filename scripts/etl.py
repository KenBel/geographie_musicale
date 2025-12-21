"""ETL orchestrator (single entrypoint).

Goals:
- Provide a *complete* pipeline runnable on demand.
- Keep each step runnable independently for debugging.

Pipeline order (all):
1) scrape (Kworb/Apple) -> raw csv
2) clean -> long csv + per-country csv + unique tracks
3) spotify -> enriched_tracks.csv (+ cache)
4) init-db -> create tables
5) load-db -> load processed csv into sqlite
6) artists -> enrich artist origins in sqlite (+ cache)

This script intentionally keeps side effects explicit and output paths configurable.

Windows PowerShell examples:
```powershell
py scripts/etl.py all --start-date 2025-01-01 --end-date 2025-01-31
py scripts/etl.py scrape --start-date 2025-01-01 --end-date 2025-01-07
py scripts/etl.py clean
py scripts/etl.py spotify
py scripts/etl.py init-db
py scripts/etl.py load-db
py scripts/etl.py artists
```
"""

from __future__ import annotations

import argparse
import os
import subprocess
import sys
from dataclasses import dataclass
from datetime import datetime

# Do not import duckdb here: allow commands like --help or pure scraping/cleaning to run
# even if DB deps are not installed yet. DB access will import lazily via config.get_db_connection.

# Make sure project root is importable when running this script directly.
PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

from init_db import create_tables
import load_data

from src.etl.clean_apple import run_cleaning_pipeline
from src.etl.enrich_spotify import enrich_spotify_pipeline
from src.etl.enrich_artist_origin import enrich_all_artists_auto
from src.utils import config


@dataclass(frozen=True)
class EtlPaths:
    raw_csv: str
    processed_dir: str
    pays_csv_dir: str
    unique_tracks_csv: str
    enriched_tracks_csv: str
    spotify_cache: str


def _paths() -> EtlPaths:
    return EtlPaths(
        raw_csv=config.RAW_APPLE_CSV_PATH,
        processed_dir=config.PROCESSED_DIR,
        pays_csv_dir=config.PAYS_CSV_DIR,
        unique_tracks_csv=config.UNIQUE_TRACKS_CSV_PATH,
        enriched_tracks_csv=config.ENRICHED_TRACKS_CSV_PATH,
        spotify_cache=config.SPOTIFY_CACHE_PATH,
    )


def _parse_iso_date(s: str) -> datetime:
    return datetime.strptime(s, "%Y-%m-%d")


def _validate_date_range(start_date: str, end_date: str, *, max_days: int, force: bool) -> None:
    start = _parse_iso_date(start_date)
    end = _parse_iso_date(end_date)
    if end < start:
        raise ValueError("end-date must be >= start-date")

    days = (end - start).days + 1
    if days > max_days and not force:
        raise ValueError(
            f"Date range too large ({days} days). Use --force to run anyway, or split into chunks."
        )


def step_scrape(*, start_date: str, end_date: str, output: str | None = None, force: bool = False, max_days: int = 400) -> None:
    """Run Scrapy spider for a date range and write the raw csv."""
    p = _paths()
    out = output or p.raw_csv

    _validate_date_range(start_date, end_date, max_days=max_days, force=force)

    os.makedirs(os.path.dirname(out), exist_ok=True)

    env = os.environ.copy()
    env["KWORB_START_DATE"] = start_date
    env["KWORB_END_DATE"] = end_date

    # Scrapy runspider output format is specified by suffix ":csv".
    cmd = [
        sys.executable,
        "-m",
        "scrapy",
        "runspider",
        "scripts/scrapy_apple_music_spider.py",
        "-O",
        f"{out}:csv",
    ]

    print(f"🕷️  Scraping Kworb Apple Music: {start_date} → {end_date}")
    print(f"➡️  Output: {out}")
    subprocess.check_call(cmd, env=env)


def step_clean(*, input_file: str | None = None) -> None:
    p = _paths()
    run_cleaning_pipeline(
        input_file=input_file or p.raw_csv,
        output_dir=p.pays_csv_dir,
        unique_tracks_file=p.unique_tracks_csv,
        long_output_path=config.APPLE_LONG_CSV_PATH,
    )


def step_spotify(
    *,
    max_tracks: int | None = None,
    sleep_between_requests: float = 0.25,
    max_wait: int = 10,
    stop_on_rate_limit: bool = True,
    fetch_artist_genres: bool = True,
) -> None:
    p = _paths()
    enrich_spotify_pipeline(
        input_file=p.unique_tracks_csv,
        output_file=p.enriched_tracks_csv,
        cache_file=p.spotify_cache,
        max_tracks=max_tracks,
        sleep_between_requests=sleep_between_requests,
        max_wait=max_wait,
        stop_on_rate_limit=stop_on_rate_limit,
        fetch_artist_genres=fetch_artist_genres,
    )


def step_init_db() -> None:
    create_tables()


def step_artists() -> None:
    enrich_all_artists_auto()


def step_load_db(*, mode: str = "append", start_date: str | None = None, end_date: str | None = None) -> None:
    load_data.main(mode=mode, date_start=start_date, date_end=end_date)


def step_db_reset() -> None:
    """Drop all tables/indexes and recreate the schema."""
    conn = config.get_db_connection()
    cur = conn.cursor()
    try:
        # Drop tables in dependency order
        cur.execute("DROP TABLE IF EXISTS fact_chart")
        cur.execute("DROP TABLE IF EXISTS track_genre")
        cur.execute("DROP TABLE IF EXISTS dim_genre")
        cur.execute("DROP TABLE IF EXISTS dim_track")
        cur.execute("DROP TABLE IF EXISTS dim_artist")
        cur.execute("DROP TABLE IF EXISTS dim_country")
        conn.commit()
    finally:
        cur.close()
        conn.close()

    # Recreate schema + indexes
    create_tables()


def step_db_vacuum() -> None:
    """Optimize DuckDB file (equivalent of VACUUM/ANALYZE)."""
    conn = config.get_db_connection()
    try:
        conn.execute("PRAGMA optimize")
        conn.commit()
    finally:
        conn.close()


def step_update(
    *,
    start_date: str,
    end_date: str,
    max_tracks: int | None = None,
    force: bool = False,
    max_days: int = 400,
) -> None:
    """Backfill/update only a missing period.

    Note: Spotify enrichment is best-effort. If Spotify rate-limits hard, we save progress
    and continue the pipeline so you're not blocked.
    """
    step_scrape(start_date=start_date, end_date=end_date, force=force, max_days=max_days)
    step_clean()

    # Spotify enrichment (best-effort): enrich_spotify_pipeline is resilient and returns early on rate limit.
    step_spotify(max_tracks=max_tracks)

    step_init_db()
    step_load_db(mode="append", start_date=start_date, end_date=end_date)
    step_artists()


def step_all(
    *,
    start_date: str,
    end_date: str,
    max_tracks: int | None = None,
    force: bool = False,
    max_days: int = 400,
) -> None:
    """Full rebuild.

    Note: Spotify enrichment is best-effort. If Spotify rate-limits hard, we save progress
    and continue the pipeline (DB reload + artists) without blocking.
    """
    step_scrape(start_date=start_date, end_date=end_date, force=force, max_days=max_days)
    step_clean()

    # Spotify enrichment (best-effort): enrich_spotify_pipeline is resilient and returns early on rate limit.
    step_spotify(max_tracks=max_tracks)

    step_init_db()
    step_load_db(mode="replace")
    step_artists()


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="etl", description="Run the ETL pipeline (full or per-step).")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_scrape = sub.add_parser("scrape", help="Scrape Kworb Apple Music archives into a raw CSV")
    p_scrape.add_argument("--start-date", required=True, help="YYYY-MM-DD")
    p_scrape.add_argument("--end-date", required=True, help="YYYY-MM-DD")
    p_scrape.add_argument("--output", default=None, help="Output CSV path (default from config)")
    p_scrape.add_argument("--force", action="store_true", help="Allow very large date ranges")
    p_scrape.add_argument("--max-days", type=int, default=400, help="Max days allowed without --force")

    p_clean = sub.add_parser("clean", help="Clean raw CSV and generate processed outputs")
    p_clean.add_argument("--input", default=None, help="Input CSV path (default from config)")

    p_spotify = sub.add_parser("spotify", help="Enrich tracks via Spotify API")
    p_spotify.add_argument("--max-tracks", type=int, default=None, help="Process only N tracks (debug)")
    p_spotify.add_argument("--sleep", type=float, default=0.15, help="Sleep (seconds) between Spotify requests")
    p_spotify.add_argument("--max-wait", type=int, default=600, help="Max Retry-After (seconds) to wait before stopping")
    p_spotify.add_argument("--wait", action="store_true", help="Actually wait on rate limit instead of stopping")
    p_spotify.add_argument("--skip-genres", action="store_true", help="Skip artist genre lookup (fewer API calls)")

    sub.add_parser("init-db", help="Create DuckDB schema (tables + indexes)")

    p_load = sub.add_parser("load-db", help="Load processed CSV into DuckDB")
    p_load.add_argument("--mode", choices=["append", "replace"], default="append", help="append = incremental, replace = full reload")
    p_load.add_argument("--start-date", default=None, help="YYYY-MM-DD (optional filter, for backfills)")
    p_load.add_argument("--end-date", default=None, help="YYYY-MM-DD (optional filter, for backfills)")

    sub.add_parser("artists", help="Enrich artist origins and update DuckDB")

    sub.add_parser("db-reset", help="Drop all tables and recreate the DuckDB schema")
    sub.add_parser("db-vacuum", help="Optimize the DuckDB database file")

    p_update = sub.add_parser("update", help="Backfill/update only a missing date range (incremental)")
    p_update.add_argument("--start-date", required=True, help="YYYY-MM-DD")
    p_update.add_argument("--end-date", required=True, help="YYYY-MM-DD")
    p_update.add_argument("--max-tracks", type=int, default=None, help="Process only N tracks on Spotify step")
    p_update.add_argument("--force", action="store_true", help="Allow very large date ranges")
    p_update.add_argument("--max-days", type=int, default=400, help="Max days allowed without --force")

    p_all = sub.add_parser("all", help="Run full pipeline (rebuild)")
    p_all.add_argument("--start-date", required=True, help="YYYY-MM-DD")
    p_all.add_argument("--end-date", required=True, help="YYYY-MM-DD")
    p_all.add_argument("--max-tracks", type=int, default=None, help="Process only N tracks on Spotify step")
    p_all.add_argument("--force", action="store_true", help="Allow very large date ranges")
    p_all.add_argument("--max-days", type=int, default=400, help="Max days allowed without --force")

    return parser


def main() -> None:
    parser = _build_parser()
    args = parser.parse_args()

    if args.cmd == "scrape":
        step_scrape(
            start_date=args.start_date,
            end_date=args.end_date,
            output=args.output,
            force=args.force,
            max_days=args.max_days,
        )
    elif args.cmd == "clean":
        step_clean(input_file=args.input)
    elif args.cmd == "spotify":
        step_spotify(
            max_tracks=args.max_tracks,
            sleep_between_requests=args.sleep,
            max_wait=args.max_wait,
            stop_on_rate_limit=(not args.wait),
            fetch_artist_genres=(not args.skip_genres),
        )
    elif args.cmd == "init-db":
        step_init_db()
    elif args.cmd == "load-db":
        step_load_db(mode=args.mode, start_date=args.start_date, end_date=args.end_date)
    elif args.cmd == "artists":
        step_artists()
    elif args.cmd == "db-reset":
        step_db_reset()
    elif args.cmd == "db-vacuum":
        step_db_vacuum()
    elif args.cmd == "update":
        step_update(
            start_date=args.start_date,
            end_date=args.end_date,
            max_tracks=args.max_tracks,
            force=args.force,
            max_days=args.max_days,
        )
    elif args.cmd == "all":
        step_all(
            start_date=args.start_date,
            end_date=args.end_date,
            max_tracks=args.max_tracks,
            force=args.force,
            max_days=args.max_days,
        )
    else:
        raise SystemExit(f"Unknown cmd: {args.cmd}")


if __name__ == "__main__":
    main()
