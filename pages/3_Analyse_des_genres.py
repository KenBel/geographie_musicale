import plotly.express as px
import pycountry
import streamlit as st
import pandas as pd

from src.queries.common import format_int, to_date_params
from src.ui.layout import kpi, render_global_filters, render_sidebar, setup_app
from src.utils.db import make_in_clause, run_query

# ---------------------------------------------------------
# CONFIG PAGE
# ---------------------------------------------------------
setup_app(page_title="Explorer • Genres", page_icon="🎼")
render_sidebar()
filters = render_global_filters(default_all_countries=True)

st.title("🎼 Explorer par genre")
st.caption("Comprendre les genres dominants, leur évolution, et leurs marchés clés.")


def iso2_to_iso3(code: str):
    try:
        return pycountry.countries.get(alpha_2=str(code).upper()).alpha_3
    except Exception:
        return None


# ---------------------------------------------------------
# 1) OVERVIEW: Top genres + évolution
# ---------------------------------------------------------

@st.cache_data(ttl=3600)
def get_top_genres(date_range, country_ids: list[int]):
    d = to_date_params(date_range)
    clause, in_params = make_in_clause(country_ids)
    sql = f"""
        SELECT g.name AS genre,
               SUM(fc.streams) AS streams
        FROM track_genre tg
        JOIN dim_genre g ON g.genre_id = tg.genre_id
        JOIN fact_chart fc ON fc.track_id = tg.track_id
        WHERE date(fc.chart_date) BETWEEN date(?) AND date(?)
          AND fc.country_id IN {clause}
        GROUP BY g.genre_id, g.name
        ORDER BY streams DESC
    """
    return run_query(sql, params=(d.start, d.end, *in_params))


@st.cache_data(ttl=3600)
def get_genres_over_time(date_range, country_ids: list[int], top_n: int = 6):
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


df_genres = get_top_genres(filters.date_range, filters.countries)

col_a, col_b = st.columns([1, 1.2])
with col_a:
    st.subheader("Genres dominants")
    st.caption("Top genres par streams sur la période.")
    if df_genres.empty:
        st.info("Pas de données.")
    else:
        fig = px.bar(
            df_genres.head(15).sort_values("streams"),
            x="streams",
            y="genre",
            orientation="h",
            template="plotly_dark",
        )
        fig.update_layout(margin=dict(l=10, r=10, t=10, b=10), height=420)
        fig.update_xaxes(title="Streams estimés")
        fig.update_yaxes(title=None)
        st.plotly_chart(fig, width='stretch')

with col_b:
    st.subheader("Évolution des genres")
    top_n = st.slider("Nombre de genres à afficher", min_value=3, max_value=12, value=6)
    df_t = get_genres_over_time(filters.date_range, filters.countries, top_n=top_n)
    if df_t.empty:
        st.info("Pas de données.")
    else:
        # 1) Compute genre order by total streams (descending) over the selected period
        genre_order = (
            df_t.groupby("genre", as_index=False)["streams"].sum()
            .sort_values("streams", ascending=False)["genre"]
            .tolist()
        )

        # 2) Enforce this order in the dataframe (helps Plotly keep stable trace ordering)
        df_t = df_t.copy()
        df_t["genre"] = pd.Categorical(df_t["genre"], categories=genre_order, ordered=True)
        df_t = df_t.sort_values(["chart_date", "genre"])

        fig_t = px.area(
            df_t,
            x="chart_date",
            y="streams",
            color="genre",
            category_orders={"genre": genre_order},
            template="plotly_dark",
        )
        fig_t.update_layout(
            margin=dict(l=10, r=10, t=10, b=10),
            height=420,
            legend_title_text="Genre",
            legend=dict(traceorder="normal"),
        )
        fig_t.update_xaxes(title="Date")
        fig_t.update_yaxes(title="Streams estimés")
        st.plotly_chart(fig_t, width='stretch')

st.divider()

# ---------------------------------------------------------
# 2) Drill-down sur un genre
# ---------------------------------------------------------
st.subheader("🔎 Zoom sur un genre")

if df_genres.empty:
    st.info("Aucun genre disponible.")
    st.stop()

selected_genre = st.selectbox("Genre", df_genres["genre"].tolist())


# Replace KPI formatting with format_int
@st.cache_data(ttl=3600)
def get_genre_kpis(genre: str, date_range, country_ids: list[int]):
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
          AND date(fc.chart_date) BETWEEN date(?) AND date(?)
          AND fc.country_id IN {clause}
    """
    return run_query(sql, params=(genre, d.start, d.end, *in_params))


kpi_df = get_genre_kpis(selected_genre, filters.date_range, filters.countries)
if not kpi_df.empty:
    row = kpi_df.iloc[0]
    c1, c2, c3, c4 = st.columns(4)
    with c1:
        kpi("Streams estimés", format_int(row['total_streams'] or 0))
    with c2:
        kpi("Titres", format_int(row['nb_tracks'] or 0))
    with c3:
        kpi("Artistes", format_int(row['nb_artists'] or 0))
    with c4:
        kpi("Pays", format_int(row['nb_countries'] or 0))


@st.cache_data(ttl=3600)
def get_top_artists_for_genre(genre_name: str, date_range, country_ids: list[int], limit: int = 20):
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
          AND date(fc.chart_date) BETWEEN date(?) AND date(?)
          AND fc.country_id IN {clause}
        GROUP BY da.artist_id, da.artist_name
        ORDER BY streams DESC
        LIMIT ?
    """
    return run_query(sql, params=(genre_name, d.start, d.end, *in_params, int(limit)))


@st.cache_data(ttl=3600)
def get_top_tracks_for_genre(genre_name: str, date_range, country_ids: list[int], limit: int = 20):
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
          AND date(fc.chart_date) BETWEEN date(?) AND date(?)
          AND fc.country_id IN {clause}
        GROUP BY dt.track_id, dt.title, da.artist_id, da.artist_name
        ORDER BY streams DESC
        LIMIT ?
    """
    return run_query(sql, params=(genre_name, d.start, d.end, *in_params, int(limit)))


@st.cache_data(ttl=3600)
def get_genre_by_country(genre_name: str, date_range, country_ids: list[int]):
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
          AND date(fc.chart_date) BETWEEN date(?) AND date(?)
          AND fc.country_id IN {clause}
        GROUP BY dc.country_id, dc.country_code, dc.country_name
    """
    return run_query(sql, params=(genre_name, d.start, d.end, *in_params))


col1, col2 = st.columns(2)
with col1:
    st.subheader("Top artistes")
    df_a = get_top_artists_for_genre(selected_genre, filters.date_range, filters.countries)
    if df_a.empty:
        st.info("Pas de données.")
    else:
        fig_a = px.bar(
            df_a.sort_values("streams"),
            x="streams",
            y="artiste",
            orientation="h",
            template="plotly_dark",
        )
        fig_a.update_layout(margin=dict(l=10, r=10, t=10, b=10), height=420)
        fig_a.update_xaxes(title="Streams estimés")
        fig_a.update_yaxes(title=None)
        st.plotly_chart(fig_a, width='stretch')

with col2:
    st.subheader("Top titres")
    df_titres = get_top_tracks_for_genre(selected_genre, filters.date_range, filters.countries)
    if df_titres.empty:
        st.info("Pas de données.")
    else:
        fig_tt = px.bar(
            df_titres.sort_values("streams"),
            x="streams",
            y="titre",
            orientation="h",
            template="plotly_dark",
        )
        fig_tt.update_layout(margin=dict(l=10, r=10, t=10, b=10), height=420)
        fig_tt.update_xaxes(title="Streams estimés")
        fig_tt.update_yaxes(title=None)
        st.plotly_chart(fig_tt, width='stretch')

st.subheader("Carte mondiale")
st.caption("Streams estimés du genre par pays (somme sur la période).")

df_map = get_genre_by_country(selected_genre, filters.date_range, filters.countries)
if df_map.empty:
    st.info("Pas assez de données par pays.")
else:
    df_map = df_map.copy()
    df_map["iso_alpha"] = df_map["country_code"].apply(iso2_to_iso3)
    df_map = df_map.dropna(subset=["iso_alpha"])

    if df_map.empty:
        st.warning("Impossible de convertir les codes pays en ISO3 pour la carte.")
    else:
        fig_map = px.choropleth(
            df_map,
            locations="iso_alpha",
            color="streams",
            hover_name="country_name",
            color_continuous_scale="Viridis",
            template="plotly_dark",
        )
        fig_map.update_layout(margin=dict(l=10, r=10, t=10, b=10), height=480)
        st.plotly_chart(fig_map, width='stretch')
