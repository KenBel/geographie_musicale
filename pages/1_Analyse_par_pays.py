import plotly.express as px
import streamlit as st

from src.queries import country as country_queries
from src.queries.common import format_int
from src.ui.layout import kpi, render_global_filters, render_sidebar, setup_app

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


# ---------------------------------------------------------
# QUERY WRAPPERS
# ---------------------------------------------------------
@st.cache_data(ttl=3600)
def get_countries():
    return country_queries.get_countries()


@st.cache_data(ttl=3600)
def get_country_kpis(country_id: int, date_range):
    return country_queries.get_country_kpis(country_id, date_range)


@st.cache_data(ttl=3600)
def get_top_tracks(country_id: int, date_range, limit: int = 50):
    return country_queries.get_top_tracks(country_id, date_range, limit)


@st.cache_data(ttl=3600)
def get_top_artists(country_id: int, date_range, limit: int = 15):
    return country_queries.get_top_artists(country_id, date_range, limit)


@st.cache_data(ttl=3600)
def get_top_genres(country_id: int, date_range, limit: int = 15):
    return country_queries.get_top_genres(country_id, date_range, limit)


@st.cache_data(ttl=3600)
def get_time_evolution(country_id: int, date_range):
    return country_queries.get_time_evolution(country_id, date_range)


# ---------------------------------------------------------
# PAGE LOGIC
# ---------------------------------------------------------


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

df_time = get_time_evolution(country_id, filters.date_range)
if df_time.empty:
    st.info("Pas de données temporelles.")
else:
    fig3 = px.area(df_time, x="chart_date", y="total_streams", template="plotly_dark")
    fig3.update_layout(margin=dict(l=10, r=10, t=10, b=10), height=360)
    fig3.update_xaxes(title="Date")
    fig3.update_yaxes(title="Streams estimés")
    st.plotly_chart(fig3, width='stretch')
