import plotly.express as px
import streamlit as st

from src.ui.layout import kpi, render_global_filters, render_sidebar, setup_app
from src.utils.db import make_in_clause, run_query

# ---------------------------------------------------------
# CONFIG PAGE
# ---------------------------------------------------------
setup_app(page_title="Explorer • Artistes", page_icon="🎤")
render_sidebar()
filters = render_global_filters(default_all_countries=True)

# ---------------------------------------------------------
# PAGE CONTENT
# ---------------------------------------------------------
st.title("🎤 Explorer par artiste")
st.caption("Voir les titres moteurs, les marchés clés et la dynamique dans le temps.")


@st.cache_data(ttl=3600)
def get_artists():
    return run_query("SELECT artist_id, artist_name FROM dim_artist ORDER BY artist_name")


df_artists = get_artists()
if df_artists.empty:
    st.error("Aucun artiste dans la base.")
    st.stop()

artist_name = st.selectbox("Artiste", df_artists["artist_name"].tolist())
artist_id = int(df_artists.loc[df_artists["artist_name"] == artist_name, "artist_id"].iloc[0])

@st.cache_data(ttl=3600)
def get_artist_kpis(artist_id: int, date_range, country_ids: list[int]):
    clause, in_params = make_in_clause(country_ids)
    sql = f"""
        SELECT
          SUM(fc.streams) AS total_streams,
          COUNT(DISTINCT fc.track_id) AS nb_tracks,
          COUNT(DISTINCT fc.country_id) AS nb_countries,
          MIN(fc.chart_rank) AS best_rank,
          COUNT(DISTINCT date(fc.chart_date)) AS nb_dates
        FROM fact_chart fc
        JOIN dim_track dt ON dt.track_id = fc.track_id
        WHERE dt.artist_id = ?
          AND date(fc.chart_date) BETWEEN date(?) AND date(?)
          AND fc.country_id IN {clause}
    """
    params = (int(artist_id), str(date_range[0]), str(date_range[1]), *in_params)
    return run_query(sql, params=params)


kpi_df = get_artist_kpis(artist_id, filters.date_range, filters.countries)
if not kpi_df.empty:
    row = kpi_df.iloc[0]
    c1, c2, c3, c4, c5 = st.columns(5)
    with c1:
        kpi("Streams estimés", f"{int(row['total_streams'] or 0):,}".replace(",", " "))
    with c2:
        kpi("Titres", f"{int(row['nb_tracks'] or 0):,}".replace(",", " "))
    with c3:
        kpi("Pays couverts", f"{int(row['nb_countries'] or 0):,}".replace(",", " "))
    with c4:
        best_rank = row["best_rank"]
        kpi("Meilleur rang", "—" if best_rank is None else str(int(best_rank)), hint="1 = meilleur")
    with c5:
        kpi("Jours chartés", f"{int(row['nb_dates'] or 0):,}".replace(",", " "))

st.divider()


@st.cache_data(ttl=3600)
def get_top_tracks(artist_id: int, date_range, country_ids: list[int], limit: int = 20):
    clause, in_params = make_in_clause(country_ids)
    sql = f"""
        SELECT dt.title AS titre,
               SUM(fc.streams) AS streams,
               MIN(fc.chart_rank) AS meilleur_rang
        FROM fact_chart fc
        JOIN dim_track dt ON dt.track_id = fc.track_id
        WHERE dt.artist_id = ?
          AND date(fc.chart_date) BETWEEN date(?) AND date(?)
          AND fc.country_id IN {clause}
        GROUP BY dt.track_id, dt.title
        ORDER BY streams DESC
        LIMIT ?
    """
    params = (int(artist_id), str(date_range[0]), str(date_range[1]), *in_params, int(limit))
    return run_query(sql, params=params)


df_tracks = get_top_tracks(artist_id, filters.date_range, filters.countries)

col_l, col_r = st.columns([1, 1.2])

with col_l:
    st.subheader("Titres moteurs")
    st.caption("Les titres qui génèrent le plus de streams sur la période.")
    if df_tracks.empty:
        st.info("Pas de données.")
    else:
        fig_tracks = px.bar(
            df_tracks.sort_values("streams"),
            x="streams",
            y="titre",
            orientation="h",
            template="plotly_dark",
        )
        fig_tracks.update_layout(margin=dict(l=10, r=10, t=10, b=10), height=420)
        fig_tracks.update_xaxes(title="Streams estimés")
        fig_tracks.update_yaxes(title=None)
        st.plotly_chart(fig_tracks, width='stretch')

with col_r:
    st.subheader("Détail")
    st.caption("Table pour trier / filtrer.")
    if df_tracks.empty:
        st.info("Pas de données.")
    else:
        st.dataframe(df_tracks, width='stretch', height=420)

st.divider()


@st.cache_data(ttl=3600)
def get_country_breakdown(artist_id: int, date_range, country_ids: list[int]):
    clause, in_params = make_in_clause(country_ids)
    sql = f"""
        SELECT dc.country_name AS pays,
               dc.country_code AS code,
               SUM(fc.streams) AS streams
        FROM fact_chart fc
        JOIN dim_track dt ON dt.track_id = fc.track_id
        JOIN dim_country dc ON dc.country_id = fc.country_id
        WHERE dt.artist_id = ?
          AND date(fc.chart_date) BETWEEN date(?) AND date(?)
          AND fc.country_id IN {clause}
        GROUP BY dc.country_id, dc.country_name, dc.country_code
        ORDER BY streams DESC
    """
    params = (int(artist_id), str(date_range[0]), str(date_range[1]), *in_params)
    return run_query(sql, params=params)


df_countries = get_country_breakdown(artist_id, filters.date_range, filters.countries)

col_a, col_b = st.columns([1, 1.2])

with col_a:
    st.subheader("Marchés clés")
    st.caption("Dans quels pays l'artiste performe le plus.")
    if df_countries.empty:
        st.info("Pas de données.")
    else:
        fig_country = px.bar(
            df_countries.sort_values("streams"),
            x="streams",
            y="pays",
            orientation="h",
            template="plotly_dark",
        )
        fig_country.update_layout(margin=dict(l=10, r=10, t=10, b=10), height=420)
        fig_country.update_xaxes(title="Streams estimés")
        fig_country.update_yaxes(title=None)
        st.plotly_chart(fig_country, width='stretch')

with col_b:
    st.subheader("Dynamique")
    st.caption("Streams estimés (tous titres confondus) au fil du temps.")

    @st.cache_data(ttl=3600)
    def get_artist_time_evolution(artist_id: int, date_range, country_ids: list[int]):
        clause, in_params = make_in_clause(country_ids)
        sql = f"""
            SELECT date(fc.chart_date) AS chart_date,
                   SUM(fc.streams) AS streams
            FROM fact_chart fc
            JOIN dim_track dt ON dt.track_id = fc.track_id
            WHERE dt.artist_id = ?
              AND date(fc.chart_date) BETWEEN date(?) AND date(?)
              AND fc.country_id IN {clause}
            GROUP BY date(fc.chart_date)
            ORDER BY date(fc.chart_date)
        """
        params = (int(artist_id), str(date_range[0]), str(date_range[1]), *in_params)
        return run_query(sql, params=params)

    df_time = get_artist_time_evolution(artist_id, filters.date_range, filters.countries)
    if df_time.empty:
        st.info("Pas assez de données temporelles.")
    else:
        fig_time = px.area(df_time, x="chart_date", y="streams", template="plotly_dark")
        fig_time.update_layout(margin=dict(l=10, r=10, t=10, b=10), height=420)
        fig_time.update_xaxes(title="Date")
        fig_time.update_yaxes(title="Streams estimés")
        st.plotly_chart(fig_time, width='stretch')
