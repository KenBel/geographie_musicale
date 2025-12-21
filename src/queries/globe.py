"""Queries for globe 3D visualization (pages/5_Globe_3D_Propagation.py)."""

from src.utils.db import make_in_clause, run_query


def get_all_tracks() -> any:
    """Get all tracks that exist in fact_chart for globe visualization."""
    return run_query(
        """
        SELECT dt.track_id,
               dt.title,
               da.artist_name
        FROM fact_chart fc
        JOIN dim_track dt  ON dt.track_id = fc.track_id
        JOIN dim_artist da ON da.artist_id = dt.artist_id
        GROUP BY dt.track_id, dt.title, da.artist_id, da.artist_name
        ORDER BY dt.title
        """
    )


def get_track_info(track_id: int) -> any:
    """Get track information including artist origin."""
    return run_query(
        """
        SELECT dt.title,
               da.artist_name,
               da.origin_country_code
        FROM dim_track dt
        JOIN dim_artist da ON da.artist_id = dt.artist_id
        WHERE dt.track_id = ?
        """,
        params=(int(track_id),),
    )


def get_track_top_countries(track_id: int, date_range, country_ids: list[int], limit: int) -> any:
    """Find top countries by total streams for this track within the filter range.

    We use this to cap payload and keep client smooth.
    """
    clause, in_params = make_in_clause(country_ids)
    sql = f"""
        SELECT fc.country_id,
               dc.country_code,
               dc.country_name,
               SUM(fc.streams) AS total_streams
        FROM fact_chart fc
        JOIN dim_country dc ON dc.country_id = fc.country_id
        WHERE fc.track_id = ?
          AND fc.chart_date BETWEEN ? AND ?
          AND fc.country_id IN {clause}
        GROUP BY fc.country_id, dc.country_code, dc.country_name
        ORDER BY total_streams DESC
        LIMIT ?
    """
    params = (int(track_id), str(date_range[0]), str(date_range[1]), *in_params, int(limit))
    return run_query(sql, params=params)


def get_track_timeline_lite(track_id: int, date_range, country_ids: list[int]) -> any:
    """Daily timeline for the track, aggregated by day+country.

    This is the heaviest query. We keep it strict on:
    - only selected countries (already capped to top countries)
    - only selected date range
    """
    clause, in_params = make_in_clause(country_ids)
    sql = f"""
        SELECT CAST(fc.chart_date AS DATE) AS chart_date,
               dc.country_code,
               SUM(fc.streams) AS streams
        FROM fact_chart fc
        JOIN dim_country dc ON dc.country_id = fc.country_id
        WHERE fc.track_id = ?
          AND fc.chart_date BETWEEN ? AND ?
          AND fc.country_id IN {clause}
        GROUP BY CAST(fc.chart_date AS DATE), dc.country_id, dc.country_code
        ORDER BY CAST(fc.chart_date AS DATE)
    """
    params = (int(track_id), str(date_range[0]), str(date_range[1]), *in_params)
    return run_query(sql, params=params)

