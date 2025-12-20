import streamlit as st

from src.ui.layout import hero, kpi, render_global_filters, render_sidebar, setup_app
from src.utils.db import make_in_clause, run_query

# ---------------------------------------------------------
# CONFIGURATION DE LA PAGE
# ---------------------------------------------------------
setup_app(page_title="Géographie Musicale", page_icon="🌍")
render_sidebar()
filters = render_global_filters(default_all_countries=True)

# ---------------------------------------------------------
# HERO
# ---------------------------------------------------------
hero(
    "Géographie Musicale",
    "Une lecture simple et visuelle des hits: où ça marche, quand ça monte, et comment ça se propage.",
)


@st.cache_data(ttl=3600)
def get_global_stats(country_ids: list[int], date_range):
    """Global KPI stats.

    Notes:
    - total_streams/date_min/date_max are read from aggregates (fast)
    - distinct counts still need base tables, but we restrict them tightly by day+country to leverage indexes
    """
    clause, in_params = make_in_clause(country_ids)

    # Fast totals from aggregates
    sql = f"""
        WITH day_scope AS (
          SELECT chart_day
          FROM fact_day_country
          WHERE chart_day BETWEEN ? AND ?
            AND country_id IN {clause}
          GROUP BY chart_day
        ),
        totals AS (
          SELECT
            (SELECT MIN(chart_day) FROM day_scope) AS date_min,
            (SELECT MAX(chart_day) FROM day_scope) AS date_max,
            (SELECT SUM(total_streams)
             FROM fact_day_country
             WHERE chart_day BETWEEN ? AND ?
               AND country_id IN {clause}) AS total_streams
        ),
        scoped_fact AS (
          SELECT track_id, country_id
          FROM fact_chart
          WHERE substr(chart_date,1,10) BETWEEN ? AND ?
            AND country_id IN {clause}
        )
        SELECT
          (SELECT COUNT(DISTINCT track_id) FROM scoped_fact) AS nb_tracks,
          (SELECT COUNT(DISTINCT dt.artist_id)
           FROM scoped_fact sf
           JOIN dim_track dt ON dt.track_id = sf.track_id) AS nb_artists,
          (SELECT COUNT(DISTINCT country_id) FROM scoped_fact) AS nb_countries,
          (SELECT COUNT(DISTINCT tg.genre_id)
           FROM scoped_fact sf
           JOIN track_genre tg ON tg.track_id = sf.track_id) AS nb_genres,
          (SELECT date_min FROM totals) AS date_min,
          (SELECT date_max FROM totals) AS date_max,
          (SELECT total_streams FROM totals) AS total_streams,
          (SELECT AVG(popularity) FROM dim_track WHERE popularity IS NOT NULL) AS avg_popularity
    """

    params = (
        # day_scope
        str(date_range[0]), str(date_range[1]), *in_params,
        # totals
        str(date_range[0]), str(date_range[1]), *in_params,
        # scoped_fact
        str(date_range[0]), str(date_range[1]), *in_params,
    )

    return run_query(sql, params=params)


@st.cache_data(ttl=3600)
def get_streams_over_time(country_ids: list[int], date_range):
    clause, in_params = make_in_clause(country_ids)

    # Fast path via aggregates (fact_day_country)
    sql = f"""
        SELECT chart_day AS chart_date, SUM(total_streams) AS total_streams
        FROM fact_day_country
        WHERE chart_day BETWEEN ? AND ?
          AND country_id IN {clause}
        GROUP BY chart_day
        ORDER BY chart_day
    """
    params = (str(date_range[0]), str(date_range[1]), *in_params)
    return run_query(sql, params=params)


@st.cache_data(ttl=3600)
def get_top_countries(date_range, limit: int = 12):
    # Fast path via aggregates (fact_day_country)
    sql = """
        SELECT dc.country_name AS pays, SUM(fdc.total_streams) AS streams
        FROM fact_day_country fdc
        JOIN dim_country dc ON dc.country_id = fdc.country_id
        WHERE fdc.chart_day BETWEEN ? AND ?
        GROUP BY dc.country_id, dc.country_name
        ORDER BY streams DESC
        LIMIT ?
    """
    params = (str(date_range[0]), str(date_range[1]), int(limit))
    return run_query(sql, params=params)


@st.cache_data(ttl=3600)
def get_top_genres(country_ids: list[int], date_range, limit: int = 12):
    clause, in_params = make_in_clause(country_ids)

    # Fast path via aggregates (fact_day_country_genre)
    sql = f"""
        SELECT dg.name AS genre, SUM(fdg.total_streams) AS streams
        FROM fact_day_country_genre fdg
        JOIN dim_genre dg ON dg.genre_id = fdg.genre_id
        WHERE fdg.chart_day BETWEEN ? AND ?
          AND fdg.country_id IN {clause}
        GROUP BY dg.genre_id, dg.name
        ORDER BY streams DESC
        LIMIT ?
    """
    params = (str(date_range[0]), str(date_range[1]), *in_params, int(limit))
    return run_query(sql, params=params)


@st.cache_data(ttl=3600)
def get_last_date_top_tracks(country_ids: list[int], date_range, limit: int = 10):
    clause, in_params = make_in_clause(country_ids)

    # Fast path via aggregates (fact_day_country_track)
    sql = f"""
        WITH last_day AS (
          SELECT MAX(chart_day) AS d
          FROM fact_day_country
          WHERE chart_day BETWEEN ? AND ?
            AND country_id IN {clause}
        )
        SELECT dt.title AS titre,
               da.artist_name AS artiste,
               SUM(fdct.total_streams) AS streams
        FROM fact_day_country_track fdct
        JOIN last_day ld ON ld.d = fdct.chart_day
        JOIN dim_track dt ON dt.track_id = fdct.track_id
        JOIN dim_artist da ON da.artist_id = dt.artist_id
        WHERE fdct.country_id IN {clause}
        GROUP BY dt.track_id, dt.title, da.artist_id, da.artist_name
        ORDER BY streams DESC
        LIMIT ?
    """

    params = (
        str(date_range[0]), str(date_range[1]), *in_params,
        *in_params,
        int(limit),
    )
    return run_query(sql, params=params)

stats_df = get_global_stats(filters.countries, filters.date_range)
if stats_df.empty:
    st.error("Impossible de récupérer les statistiques. Vérifiez la base SQLite.")
    st.stop()

stats = stats_df.iloc[0]

if stats["date_min"] and stats["date_max"]:
    st.caption(f"Période analysée: **{stats['date_min']} → {stats['date_max']}**")

c1, c2, c3, c4 = st.columns(4)
with c1:
    kpi("Titres", f"{int(stats['nb_tracks']):,}".replace(",", " "))
with c2:
    kpi("Artistes", f"{int(stats['nb_artists']):,}".replace(",", " "))
with c3:
    kpi("Pays", f"{int(stats['nb_countries']):,}".replace(",", " "))
with c4:
    kpi("Genres", f"{int(stats['nb_genres']):,}".replace(",", " "))

st.divider()

import plotly.express as px

col_left, col_right = st.columns([1.25, 1])

with col_left:
    st.subheader("Tendance mondiale")
    st.caption("Total de streams estimés sur la période et la sélection de pays.")
    df_ts = get_streams_over_time(filters.countries, filters.date_range)
    if df_ts.empty:
        st.info("Pas de données sur cette période.")
    else:
        fig = px.area(df_ts, x="chart_date", y="total_streams", template="plotly_dark")
        fig.update_layout(margin=dict(l=10, r=10, t=10, b=10), height=320)
        fig.update_traces(line=dict(width=2), opacity=0.7)
        st.plotly_chart(fig, width='stretch')

with col_right:
    st.subheader("Le top du moment")
    st.caption("Top titres sur la dernière date disponible (dans la période).")
    df_top = get_last_date_top_tracks(filters.countries, filters.date_range, limit=10)
    if df_top.empty:
        st.info("Pas de données.")
    else:
        fig_top = px.bar(
            df_top.sort_values("streams"),
            x="streams",
            y="titre",
            orientation="h",
            color="streams",
            color_continuous_scale="Viridis",
            template="plotly_dark",
        )
        fig_top.update_layout(margin=dict(l=10, r=10, t=10, b=10), height=320)
        fig_top.update_yaxes(title=None)
        fig_top.update_xaxes(title="Streams estimés")
        st.plotly_chart(fig_top, width='stretch')

col_a, col_b = st.columns(2)
with col_a:
    st.subheader("Pays leaders")
    st.caption("Où la musique performe le plus sur la période.")
    df_c = get_top_countries(filters.date_range, limit=12)
    if df_c.empty:
        st.info("Pas de données.")
    else:
        fig_c = px.bar(
            df_c.sort_values("streams"),
            x="streams",
            y="pays",
            orientation="h",
            template="plotly_dark",
        )
        fig_c.update_layout(margin=dict(l=10, r=10, t=10, b=10), height=360)
        fig_c.update_xaxes(title="Streams estimés")
        fig_c.update_yaxes(title=None)
        st.plotly_chart(fig_c, width='stretch')

with col_b:
    st.subheader("Genres dominants")
    st.caption("Les genres qui pèsent le plus.")
    df_g = get_top_genres(filters.countries, filters.date_range, limit=12)
    if df_g.empty:
        st.info("Pas de données.")
    else:
        fig_g = px.bar(
            df_g.sort_values("streams"),
            x="streams",
            y="genre",
            orientation="h",
            template="plotly_dark",
        )
        fig_g.update_layout(margin=dict(l=10, r=10, t=10, b=10), height=360)
        fig_g.update_xaxes(title="Streams estimés")
        fig_g.update_yaxes(title=None)
        st.plotly_chart(fig_g, width='stretch')
