"""Queries for genre analysis (pages/3_Analyse_des_genres.py)."""

from src.queries.common import to_date_params
from src.utils.db import make_in_clause, run_query


def get_top_genres(date_range, country_ids: list[int]) -> any:
    """Get top genres by total streams."""
    d = to_date_params(date_range)
    clause, in_params = make_in_clause(country_ids)
    sql = f"""
        SELECT g.name AS genre,
               SUM(fc.streams) AS streams
        FROM track_genre tg
        JOIN dim_genre g ON g.genre_id = tg.genre_id
        JOIN fact_chart fc ON fc.track_id = tg.track_id
        WHERE fc.chart_date BETWEEN ? AND ?
          AND fc.country_id IN {clause}
        GROUP BY g.genre_id, g.name
        ORDER BY streams DESC
    """
    return run_query(sql, params=(d.start, d.end, *in_params))


def get_genres_over_time(date_range, country_ids: list[int], top_n: int = 6) -> any:
    """Get genre evolution over time for top N genres."""
    d = to_date_params(date_range)
    clause, in_params = make_in_clause(country_ids)
    sql = f"""
        WITH top AS (
          SELECT g.genre_id, g.name, SUM(fc.streams) AS total_streams
          FROM track_genre tg
          JOIN dim_genre g ON g.genre_id = tg.genre_id
          JOIN fact_chart fc ON fc.track_id = tg.track_id
          WHERE fc.chart_date BETWEEN ? AND ?
            AND fc.country_id IN {clause}
          GROUP BY g.genre_id, g.name
          ORDER BY total_streams DESC
          LIMIT ?
        )
        SELECT fc.chart_date,
               top.name AS genre,
               SUM(fc.streams) AS streams
        FROM top
        JOIN track_genre tg ON tg.genre_id = top.genre_id
        JOIN fact_chart fc ON fc.track_id = tg.track_id
        WHERE fc.chart_date BETWEEN ? AND ?
          AND fc.country_id IN {clause}
        GROUP BY fc.chart_date, top.genre_id, top.name
        ORDER BY fc.chart_date DESC, streams DESC
    """
    params = (d.start, d.end, *in_params, int(top_n), d.start, d.end, *in_params)
    return run_query(sql, params=params)


def get_genre_kpis(genre: str, date_range, country_ids: list[int]) -> any:
    """Get KPI statistics for a specific genre."""
    d = to_date_params(date_range)
    clause, in_params = make_in_clause(country_ids)
    sql = f"""
        SELECT
          SUM(fc.streams) AS total_streams,
          COUNT(DISTINCT fc.track_id) AS nb_tracks,
          COUNT(DISTINCT dt.artist_id) AS nb_artists,
          COUNT(DISTINCT fc.country_id) AS nb_countries
        FROM dim_genre dg
        JOIN track_genre tg ON tg.genre_id = dg.genre_id
        JOIN fact_chart fc ON fc.track_id = tg.track_id
        JOIN dim_track dt ON dt.track_id = fc.track_id
        WHERE dg.name = ?
          AND fc.chart_date BETWEEN ? AND ?
          AND fc.country_id IN {clause}
    """
    return run_query(sql, params=(genre, d.start, d.end, *in_params))


def get_top_artists_for_genre(genre_name: str, date_range, country_ids: list[int], limit: int = 20) -> any:
    """Get top artists for a specific genre."""
    d = to_date_params(date_range)
    clause, in_params = make_in_clause(country_ids)
    sql = f"""
        SELECT da.artist_name AS artiste,
               SUM(fc.streams) AS streams
        FROM dim_genre dg
        JOIN track_genre tg ON dg.genre_id = tg.genre_id
        JOIN dim_track dt ON dt.track_id = tg.track_id
        JOIN dim_artist da ON da.artist_id = dt.artist_id
        JOIN fact_chart fc ON fc.track_id = dt.track_id
        WHERE dg.name = ?
          AND fc.chart_date BETWEEN ? AND ?
          AND fc.country_id IN {clause}
        GROUP BY da.artist_id, da.artist_name
        ORDER BY streams DESC
        LIMIT ?
    """
    return run_query(sql, params=(genre_name, d.start, d.end, *in_params, int(limit)))


def get_top_tracks_for_genre(genre_name: str, date_range, country_ids: list[int], limit: int = 20) -> any:
    """Get top tracks for a specific genre."""
    d = to_date_params(date_range)
    clause, in_params = make_in_clause(country_ids)
    sql = f"""
        SELECT dt.title AS titre,
               da.artist_name AS artiste,
               SUM(fc.streams) AS streams
        FROM dim_genre dg
        JOIN track_genre tg ON dg.genre_id = tg.genre_id
        JOIN dim_track dt ON dt.track_id = tg.track_id
        JOIN dim_artist da ON da.artist_id = dt.artist_id
        JOIN fact_chart fc ON fc.track_id = dt.track_id
        WHERE dg.name = ?
          AND fc.chart_date BETWEEN ? AND ?
          AND fc.country_id IN {clause}
        GROUP BY dt.track_id, dt.title, da.artist_id, da.artist_name
        ORDER BY streams DESC
        LIMIT ?
    """
    return run_query(sql, params=(genre_name, d.start, d.end, *in_params, int(limit)))


def get_genre_by_country(genre_name: str, date_range, country_ids: list[int]) -> any:
    """Get country breakdown for a specific genre."""
    d = to_date_params(date_range)
    clause, in_params = make_in_clause(country_ids)
    sql = f"""
        SELECT dc.country_code,
               dc.country_name,
               SUM(fc.streams) AS streams
        FROM dim_genre dg
        JOIN track_genre tg ON dg.genre_id = tg.genre_id
        JOIN fact_chart fc ON fc.track_id = tg.track_id
        JOIN dim_country dc ON dc.country_id = fc.country_id
        WHERE dg.name = ?
          AND fc.chart_date BETWEEN ? AND ?
          AND fc.country_id IN {clause}
        GROUP BY dc.country_id, dc.country_code, dc.country_name
    """
    return run_query(sql, params=(genre_name, d.start, d.end, *in_params))

