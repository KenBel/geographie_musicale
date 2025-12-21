"""Queries for track analysis (pages/4_Viralite_hits.py)."""

from src.queries.common import to_date_params
from src.utils.db import make_in_clause, run_query


def get_tracks() -> any:
    """Get all available tracks with artist information."""
    return run_query(
        """
        SELECT dt.track_id,
               dt.title,
               da.artist_name
        FROM dim_track dt
        JOIN dim_artist da ON da.artist_id = dt.artist_id
        ORDER BY dt.title
        """
    )


def get_track_rows(track_id: int, date_range, country_ids: list[int]) -> any:
    """Get detailed chart data for a specific track."""
    d = to_date_params(date_range)
    clause, in_params = make_in_clause(country_ids)
    sql = f"""
        SELECT dc.country_id,
               dc.country_name,
               dc.country_code,
               fc.chart_date,
               fc.streams,
               fc.chart_rank
        FROM fact_chart fc
        JOIN dim_country dc ON dc.country_id = fc.country_id
        WHERE fc.track_id = ?
          AND fc.chart_date BETWEEN ? AND ?
          AND fc.country_id IN {clause}
        ORDER BY fc.chart_date
    """
    params = (int(track_id), d.start, d.end, *in_params)
    return run_query(sql, params=params)


def get_track_kpis(track_id: int, date_range, country_ids: list[int]) -> any:
    """Get KPI statistics for a specific track."""
    d = to_date_params(date_range)
    clause, in_params = make_in_clause(country_ids)
    sql = f"""
        SELECT
          SUM(fc.streams) AS total_streams,
          COUNT(DISTINCT fc.country_id) AS nb_countries,
          COUNT(DISTINCT fc.chart_date) AS nb_dates,
          MIN(fc.chart_rank) AS best_rank,
          MIN(fc.chart_date) AS first_day,
          MAX(fc.chart_date) AS last_day
        FROM fact_chart fc
        WHERE fc.track_id = ?
          AND fc.chart_date BETWEEN ? AND ?
          AND fc.country_id IN {clause}
    """
    params = (int(track_id), d.start, d.end, *in_params)
    return run_query(sql, params=params)

