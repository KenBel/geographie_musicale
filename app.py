import streamlit as st

from src.queries import dashboard as dashboard_queries
from src.ui.layout import hero, kpi, render_global_filters, render_sidebar, setup_app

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
    return dashboard_queries.get_global_stats(country_ids, date_range)


@st.cache_data(ttl=3600)
def get_streams_over_time(country_ids: list[int], date_range):
    return dashboard_queries.get_streams_over_time(country_ids, date_range)


@st.cache_data(ttl=3600)
def get_top_countries(date_range, limit: int = 12):
    return dashboard_queries.get_top_countries(date_range, limit)


@st.cache_data(ttl=3600)
def get_top_genres(country_ids: list[int], date_range, limit: int = 12):
    return dashboard_queries.get_top_genres(country_ids, date_range, limit)


@st.cache_data(ttl=3600)
def get_last_date_top_tracks(country_ids: list[int], date_range, limit: int = 10):
    return dashboard_queries.get_last_date_top_tracks(country_ids, date_range, limit)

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
