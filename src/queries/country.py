"""Queries for country analysis (pages/1_Analyse_par_Pays.py)."""

from src.queries.common import to_date_params
from src.utils.db import run_query


def get_countries() -> any:
    """Get all available countries."""
    return run_query(
        "SELECT country_id, country_code, country_name FROM dim_country ORDER BY country_name"
    )


def get_country_kpis(country_id: int, date_range) -> any:
    """Get KPI statistics for a specific country."""
    d = to_date_params(date_range)
    sql = """
        SELECT
          SUM(fc.streams) AS total_streams,
          COUNT(DISTINCT fc.track_id) AS nb_tracks,
          COUNT(DISTINCT dt.artist_id) AS nb_artists,
          COUNT(DISTINCT tg.genre_id) AS nb_genres,
          MIN(fc.chart_rank) AS best_rank
        FROM fact_chart fc
        JOIN dim_track dt ON dt.track_id = fc.track_id
        LEFT JOIN track_genre tg ON tg.track_id = fc.track_id
        WHERE fc.country_id = ?
          AND fc.chart_date BETWEEN ? AND ?
    """
    return run_query(sql, params=(int(country_id), d.start, d.end))


def get_top_tracks(country_id: int, date_range, limit: int = 50) -> any:
    """Get top tracks for a specific country."""
    d = to_date_params(date_range)
    sql = """
        SELECT dt.title AS titre,
               da.artist_name AS artiste,
               MIN(dg.name) AS genre,
               dt.image_url AS cover,
               SUM(fc.streams) AS streams
        FROM fact_chart fc
        JOIN dim_track dt ON dt.track_id = fc.track_id
        JOIN dim_artist da ON da.artist_id = dt.artist_id
        LEFT JOIN track_genre tg ON tg.track_id = dt.track_id
        LEFT JOIN dim_genre dg ON dg.genre_id = tg.genre_id
        WHERE fc.country_id = ?
          AND fc.chart_date BETWEEN ? AND ?
        GROUP BY dt.track_id, dt.title, da.artist_id, da.artist_name, dt.image_url
        ORDER BY streams DESC
        LIMIT ?
    """
    return run_query(sql, params=(int(country_id), d.start, d.end, int(limit)))


def get_top_artists(country_id: int, date_range, limit: int = 15) -> any:
    """Get top artists by chart appearances for a specific country."""
    d = to_date_params(date_range)
    sql = """
        SELECT da.artist_name AS artiste,
               COUNT(*) AS apparitions
        FROM fact_chart fc
        JOIN dim_track dt ON dt.track_id = fc.track_id
        JOIN dim_artist da ON da.artist_id = dt.artist_id
        WHERE fc.country_id = ?
          AND fc.chart_date BETWEEN ? AND ?
        GROUP BY da.artist_id, da.artist_name
        ORDER BY apparitions DESC
        LIMIT ?
    """
    return run_query(sql, params=(int(country_id), d.start, d.end, int(limit)))


def get_top_genres(country_id: int, date_range, limit: int = 15) -> any:
    """Get top genres by chart occurrences for a specific country."""
    d = to_date_params(date_range)
    sql = """
        SELECT dg.name  AS genre,
               COUNT(*) AS occurrences
        FROM fact_chart fc
        JOIN track_genre tg ON tg.track_id = fc.track_id
        JOIN dim_genre dg ON dg.genre_id = tg.genre_id
        WHERE fc.country_id = ?
          AND fc.chart_date BETWEEN ? AND ?
        GROUP BY dg.genre_id, dg.name
        ORDER BY occurrences DESC
        LIMIT ?
    """
    return run_query(sql, params=(int(country_id), d.start, d.end, int(limit)))


def get_time_evolution(country_id: int, date_range) -> any:
    """Get streams evolution over time for a specific country."""
    d = to_date_params(date_range)
    sql = """
        SELECT fc.chart_date AS chart_date,
               SUM(fc.streams) AS total_streams
        FROM fact_chart fc
        WHERE fc.country_id = ?
          AND fc.chart_date BETWEEN ? AND ?
        GROUP BY fc.chart_date
        ORDER BY fc.chart_date
    """
    return run_query(sql, params=(int(country_id), d.start, d.end))

