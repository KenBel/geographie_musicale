import plotly.express as px
import streamlit as st

from src.queries.common import format_int, to_date_params
from src.ui.layout import kpi, render_global_filters, render_sidebar, setup_app
from src.utils.db import run_query

# ---------------------------------------------------------
# CONFIG PAGE
# ---------------------------------------------------------
setup_app(page_title="Explorer • Pays", page_icon="🌍")
render_sidebar()
filters = render_global_filters(default_all_countries=False)

# ---------------------------------------------------------
# PAGE CONTENT
# ---------------------------------------------------------
st.title("🌍 Explorer par pays")
st.caption("Comprendre un marché: les titres qui dominent, les artistes moteurs, les genres, et la tendance.")


@st.cache_data(ttl=3600)
def get_countries():
    return run_query(
        "SELECT country_id, country_code, country_name FROM dim_country ORDER BY country_name"
    )


df_countries = get_countries()
if df_countries.empty:
    st.error("Aucun pays disponible dans la base.")
    st.stop()

df_countries = df_countries.copy()
df_countries["label"] = df_countries["country_name"].fillna(df_countries["country_code"])

# si l'utilisateur utilise déjà les filtres globaux 'Pays', on se calque dessus
preselected = filters.country_labels[0] if filters.country_labels else None
if preselected and preselected in df_countries["label"].tolist():
    default_index = df_countries["label"].tolist().index(preselected)
else:
    default_index = 0

country_label = st.selectbox("Pays", df_countries["label"].tolist(), index=default_index)
country_row = df_countries[df_countries["label"] == country_label].iloc[0]
country_id = int(country_row["country_id"])

st.divider()


@st.cache_data(ttl=3600)
def get_country_kpis(country_id: int, date_range):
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
          AND date(fc.chart_date) BETWEEN date(?) AND date(?)
    """
    return run_query(sql, params=(int(country_id), d.start, d.end))


kpi_df = get_country_kpis(country_id, filters.date_range)
if not kpi_df.empty:
    row = kpi_df.iloc[0]
    c1, c2, c3, c4, c5 = st.columns([1, 1, 1, 1, 1])
    with c1:
        kpi("Streams estimés", format_int(row['total_streams'] or 0))
    with c2:
        kpi("Titres", format_int(row['nb_tracks'] or 0))
    with c3:
        kpi("Artistes", format_int(row['nb_artists'] or 0))
    with c4:
        kpi("Genres", format_int(row['nb_genres'] or 0))
    with c5:
        best_rank = row["best_rank"]
        kpi("Meilleur rang", "—" if best_rank is None else str(int(best_rank)))

st.subheader("Top titres")
st.caption("Top titres agrégés sur la période sélectionnée.")


@st.cache_data(ttl=3600)
def get_top_tracks(country_id: int, date_range, limit: int = 50):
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
          AND date(fc.chart_date) BETWEEN date(?) AND date(?)
        GROUP BY dt.track_id, dt.title, da.artist_id, da.artist_name, dt.image_url
        ORDER BY streams DESC
        LIMIT ?
    """
    return run_query(sql, params=(int(country_id), d.start, d.end, int(limit)))


df_top = get_top_tracks(country_id, filters.date_range, limit=50)
if df_top.empty:
    st.info("Pas de données pour ce pays / cette période.")
else:
    max_streams = int(df_top["streams"].max()) if not df_top.empty else 1
    st.dataframe(
        df_top,
        width='stretch',
        height=520,
        column_config={
            "cover": st.column_config.ImageColumn("Cover", width="small"),
            "titre": st.column_config.TextColumn("Titre", width="large"),
            "artiste": st.column_config.TextColumn("Artiste", width="medium"),
            "genre": st.column_config.TextColumn("Genre", width="small"),
            "streams": st.column_config.ProgressColumn(
                "Streams estimés",
                min_value=0,
                max_value=max_streams,
                format="%d",
            ),
        },
    )

st.divider()

col_a, col_b = st.columns(2)

with col_a:
    st.subheader("Artistes moteurs")
    st.caption("Nombre d'apparitions dans le chart (proxy de présence).")

    @st.cache_data(ttl=3600)
    def get_top_artists(country_id: int, date_range, limit: int = 15):
        d = to_date_params(date_range)
        sql = """
            SELECT da.artist_name AS artiste,
                   COUNT(*) AS apparitions
            FROM fact_chart fc
            JOIN dim_track dt ON dt.track_id = fc.track_id
            JOIN dim_artist da ON da.artist_id = dt.artist_id
            WHERE fc.country_id = ?
              AND date(fc.chart_date) BETWEEN date(?) AND date(?)
            GROUP BY da.artist_id, da.artist_name
            ORDER BY apparitions DESC
            LIMIT ?
        """
        return run_query(sql, params=(int(country_id), d.start, d.end, int(limit)))

    df_art = get_top_artists(country_id, filters.date_range)
    if df_art.empty:
        st.info("Pas de données.")
    else:
        fig1 = px.bar(
            df_art.sort_values("apparitions"),
            x="apparitions",
            y="artiste",
            orientation="h",
            template="plotly_dark",
        )
        fig1.update_layout(margin=dict(l=10, r=10, t=10, b=10), height=380)
        fig1.update_xaxes(title="Apparitions")
        fig1.update_yaxes(title=None)
        st.plotly_chart(fig1, width='stretch')

with col_b:
    st.subheader("Genres dominants")
    st.caption("Nombre d'occurrences dans le chart.")

    @st.cache_data(ttl=3600)
    def get_top_genres(country_id: int, date_range, limit: int = 15):
        d = to_date_params(date_range)
        sql = """
            SELECT dg.name  AS genre,
                   COUNT(*) AS occurrences
            FROM fact_chart fc
            JOIN track_genre tg ON tg.track_id = fc.track_id
            JOIN dim_genre dg ON dg.genre_id = tg.genre_id
            WHERE fc.country_id = ?
              AND date(fc.chart_date) BETWEEN date(?) AND date(?)
            GROUP BY dg.genre_id, dg.name
            ORDER BY occurrences DESC
            LIMIT ?
        """
        return run_query(sql, params=(int(country_id), d.start, d.end, int(limit)))

    df_gen = get_top_genres(country_id, filters.date_range)
    if df_gen.empty:
        st.info("Pas de données.")
    else:
        fig2 = px.bar(
            df_gen.sort_values("occurrences"),
            x="occurrences",
            y="genre",
            orientation="h",
            template="plotly_dark",
        )
        fig2.update_layout(margin=dict(l=10, r=10, t=10, b=10), height=380)
        fig2.update_xaxes(title="Occurrences")
        fig2.update_yaxes(title=None)
        st.plotly_chart(fig2, width='stretch')

st.divider()

st.subheader("Tendance dans le temps")
st.caption("Évolution des streams estimés (tous titres confondus).")


@st.cache_data(ttl=3600)
def get_time_evolution(country_id: int, date_range):
    d = to_date_params(date_range)
    sql = """
        SELECT date(fc.chart_date) AS chart_date,
               SUM(fc.streams) AS total_streams
        FROM fact_chart fc
        WHERE fc.country_id = ?
          AND date(fc.chart_date) BETWEEN date(?) AND date(?)
        GROUP BY date(fc.chart_date)
        ORDER BY date(fc.chart_date)
    """
    return run_query(sql, params=(int(country_id), d.start, d.end))


df_time = get_time_evolution(country_id, filters.date_range)
if df_time.empty:
    st.info("Pas de données temporelles.")
else:
    fig3 = px.area(df_time, x="chart_date", y="total_streams", template="plotly_dark")
    fig3.update_layout(margin=dict(l=10, r=10, t=10, b=10), height=360)
    fig3.update_xaxes(title="Date")
    fig3.update_yaxes(title="Streams estimés")
    st.plotly_chart(fig3, width='stretch')
