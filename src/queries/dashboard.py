"""Queries for the main dashboard (app.py) - OPTIMIZED."""

from src.utils.db import make_in_clause, run_query


def get_global_stats(country_ids: list[int], date_range):
    """Global KPI stats - optimisé avec une seule passe sur fact_chart."""
    clause, in_params = make_in_clause(country_ids)

    sql = f"""
        WITH base_agg AS (
            SELECT 
                MIN(chart_date) AS date_min,
                MAX(chart_date) AS date_max,
                SUM(streams) AS total_streams,
                COUNT(DISTINCT track_id) AS nb_tracks,
                COUNT(DISTINCT country_id) AS nb_countries
            FROM fact_chart
            WHERE chart_date BETWEEN ? AND ?
              AND country_id IN {clause}
        ),
        artist_count AS (
            SELECT COUNT(DISTINCT dt.artist_id) AS nb_artists
            FROM (
                SELECT DISTINCT track_id 
                FROM fact_chart 
                WHERE chart_date BETWEEN ? AND ?
                  AND country_id IN {clause}
            ) fc
            JOIN dim_track dt ON dt.track_id = fc.track_id
        ),
        genre_count AS (
            SELECT COUNT(DISTINCT tg.genre_id) AS nb_genres
            FROM (
                SELECT DISTINCT track_id 
                FROM fact_chart 
                WHERE chart_date BETWEEN ? AND ?
                  AND country_id IN {clause}
            ) fc
            JOIN track_genre tg ON tg.track_id = fc.track_id
        )
        SELECT 
            ba.nb_tracks,
            ac.nb_artists,
            ba.nb_countries,
            gc.nb_genres,
            ba.date_min,
            ba.date_max,
            ba.total_streams,
            (SELECT AVG(popularity) FROM dim_track WHERE popularity IS NOT NULL) AS avg_popularity
        FROM base_agg ba, artist_count ac, genre_count gc
    """

    params = (
        str(date_range[0]), str(date_range[1]), *in_params,
        str(date_range[0]), str(date_range[1]), *in_params,
        str(date_range[0]), str(date_range[1]), *in_params,
    )

    return run_query(sql, params=params)


def get_streams_over_time(country_ids: list[int], date_range):
    """Get streams evolution - déjà optimale, l'index fera le travail."""
    clause, in_params = make_in_clause(country_ids)

    sql = f"""
        SELECT chart_date, SUM(streams) AS total_streams
        FROM fact_chart
        WHERE chart_date BETWEEN ? AND ?
          AND country_id IN {clause}
        GROUP BY chart_date
        ORDER BY chart_date
    """
    params = (str(date_range[0]), str(date_range[1]), *in_params)
    return run_query(sql, params=params)


def get_top_countries(date_range, limit: int = 12):
    """Get top countries - optimisé."""
    sql = """
        SELECT dc.country_name AS pays, fc_agg.streams
        FROM (
            SELECT country_id, SUM(streams) AS streams
            FROM fact_chart
            WHERE chart_date BETWEEN ? AND ?
            GROUP BY country_id
            ORDER BY streams DESC
            LIMIT ?
        ) fc_agg
        JOIN dim_country dc ON dc.country_id = fc_agg.country_id
        ORDER BY fc_agg.streams DESC
    """
    params = (str(date_range[0]), str(date_range[1]), int(limit))
    return run_query(sql, params=params)


def get_top_genres(country_ids: list[int], date_range, limit: int = 12):
    """Get top genres - optimisé avec pré-agrégation."""
    clause, in_params = make_in_clause(country_ids)

    sql = f"""
        WITH track_streams AS (
            SELECT track_id, SUM(streams) AS streams
            FROM fact_chart
            WHERE chart_date BETWEEN ? AND ?
              AND country_id IN {clause}
            GROUP BY track_id
        )
        SELECT dg.name AS genre, SUM(ts.streams) AS streams
        FROM track_streams ts
        JOIN track_genre tg ON tg.track_id = ts.track_id
        JOIN dim_genre dg ON dg.genre_id = tg.genre_id
        GROUP BY dg.genre_id, dg.name
        ORDER BY streams DESC
        LIMIT ?
    """
    params = (str(date_range[0]), str(date_range[1]), *in_params, int(limit))
    return run_query(sql, params=params)


def get_last_date_top_tracks(country_ids: list[int], date_range, limit: int = 10):
    """Get top tracks on last date - optimisé."""
    clause, in_params = make_in_clause(country_ids)

    sql = f"""
        WITH last_day AS (
            SELECT MAX(chart_date) AS d
            FROM fact_chart
            WHERE chart_date BETWEEN ? AND ?
              AND country_id IN {clause}
        ),
        track_agg AS (
            SELECT fc.track_id, SUM(fc.streams) AS streams
            FROM fact_chart fc, last_day ld
            WHERE fc.chart_date = ld.d
              AND fc.country_id IN {clause}
            GROUP BY fc.track_id
            ORDER BY streams DESC
            LIMIT ?
        )
        SELECT dt.title AS titre,
               da.artist_name AS artiste,
               ta.streams
        FROM track_agg ta
        JOIN dim_track dt ON dt.track_id = ta.track_id
        JOIN dim_artist da ON da.artist_id = dt.artist_id
        ORDER BY ta.streams DESC
    """

    params = (
        str(date_range[0]), str(date_range[1]), *in_params,
        *in_params,
        int(limit),
    )
    return run_query(sql, params=params)