"""Queries for artist analysis (pages/2_Analyse_par_artiste.py)."""

from src.utils.db import make_in_clause, run_query


def get_artists() -> any:
    """Get all available artists."""
    return run_query("SELECT artist_id, artist_name FROM dim_artist ORDER BY artist_name")


def get_artist_kpis(artist_id: int, date_range, country_ids: list[int]) -> any:
    """Get KPI statistics for a specific artist."""
    clause, in_params = make_in_clause(country_ids)
    sql = f"""
        SELECT
          SUM(fc.streams) AS total_streams,
          COUNT(DISTINCT fc.track_id) AS nb_tracks,
          COUNT(DISTINCT fc.country_id) AS nb_countries,
          MIN(fc.chart_rank) AS best_rank,
          COUNT(DISTINCT fc.chart_date) AS nb_dates
        FROM fact_chart fc
        JOIN dim_track dt ON dt.track_id = fc.track_id
        WHERE dt.artist_id = ?
          AND fc.chart_date BETWEEN ? AND ?
          AND fc.country_id IN {clause}
    """
    params = (int(artist_id), str(date_range[0]), str(date_range[1]), *in_params)
    return run_query(sql, params=params)


def get_top_tracks(artist_id: int, date_range, country_ids: list[int], limit: int = 20) -> any:
    """Get top tracks for a specific artist."""
    clause, in_params = make_in_clause(country_ids)
    sql = f"""
        SELECT dt.title AS titre,
               SUM(fc.streams) AS streams,
               MIN(fc.chart_rank) AS meilleur_rang
        FROM fact_chart fc
        JOIN dim_track dt ON dt.track_id = fc.track_id
        WHERE dt.artist_id = ?
          AND fc.chart_date BETWEEN ? AND ?
          AND fc.country_id IN {clause}
        GROUP BY dt.track_id, dt.title
        ORDER BY streams DESC
        LIMIT ?
    """
    params = (int(artist_id), str(date_range[0]), str(date_range[1]), *in_params, int(limit))
    return run_query(sql, params=params)


def get_country_breakdown(artist_id: int, date_range, country_ids: list[int]) -> any:
    """Get country breakdown for a specific artist."""
    clause, in_params = make_in_clause(country_ids)
    sql = f"""
        SELECT dc.country_name AS pays,
               dc.country_code AS code,
               SUM(fc.streams) AS streams
        FROM fact_chart fc
        JOIN dim_track dt ON dt.track_id = fc.track_id
        JOIN dim_country dc ON dc.country_id = fc.country_id
        WHERE dt.artist_id = ?
          AND fc.chart_date BETWEEN ? AND ?
          AND fc.country_id IN {clause}
        GROUP BY dc.country_id, dc.country_name, dc.country_code
        ORDER BY streams DESC
    """
    params = (int(artist_id), str(date_range[0]), str(date_range[1]), *in_params)
    return run_query(sql, params=params)


def get_artist_time_evolution(artist_id: int, date_range, country_ids: list[int]) -> any:
    """Get streams evolution over time for a specific artist."""
    clause, in_params = make_in_clause(country_ids)
    sql = f"""
        SELECT CAST(fc.chart_date AS DATE) AS chart_date,
               SUM(fc.streams) AS streams
        FROM fact_chart fc
        JOIN dim_track dt ON dt.track_id = fc.track_id
        WHERE dt.artist_id = ?
          AND fc.chart_date BETWEEN ? AND ?
          AND fc.country_id IN {clause}
        GROUP BY CAST(fc.chart_date AS DATE)
        ORDER BY CAST(fc.chart_date AS DATE)
    """
    params = (int(artist_id), str(date_range[0]), str(date_range[1]), *in_params)
    return run_query(sql, params=params)

