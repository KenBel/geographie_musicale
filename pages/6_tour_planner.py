import plotly.express as px
import pycountry
import streamlit as st

import warnings

from src.ml.tour_predict import recommend_countries_for_artist
from src.ui.layout import hero, kpi, render_global_filters, render_sidebar, setup_app
from src.utils.db import run_query

try:
    from sklearn.exceptions import InconsistentVersionWarning
except Exception:  # sklearn absent ou import impossible
    InconsistentVersionWarning = None

# ---------------------------------------------------------
# CONFIG PAGE
# ---------------------------------------------------------
setup_app(page_title="Tour Planner • ML", page_icon="🎤")
render_sidebar()
filters = render_global_filters(default_all_countries=True)

# ---------------------------------------------------------
# PAGE CONTENT
# ---------------------------------------------------------
hero(
    "Tour Planner • ML",
    "Recommandation de pays où organiser une tournée : prédiction de demande future + momentum.",
)

# ---------------------------------------------------------
# Liste artistes
# ---------------------------------------------------------
@st.cache_data(ttl=3600)
def get_artists():
    return run_query("SELECT artist_id, artist_name FROM dim_artist ORDER BY artist_name")


df_artists = get_artists()
if df_artists.empty:
    st.error("Aucun artiste dans la base.")
    st.stop()

artist_name = st.selectbox("Artiste", df_artists["artist_name"].tolist())
artist_id = int(df_artists.loc[df_artists["artist_name"] == artist_name, "artist_id"].iloc[0])

col_f1, col_f2 = st.columns([1, 1], vertical_alignment="center")
with col_f1:
    top_n = st.slider("Pays à afficher", 5, 30, 15)
with col_f2:
    st.caption("Utilise les filtres globaux à gauche (période/pays) pour cadrer l'analyse.", text_alignment="center")

# appel ML
with warnings.catch_warnings():
    if InconsistentVersionWarning is not None:
        warnings.filterwarnings("ignore", category=InconsistentVersionWarning)
    df_rec = recommend_countries_for_artist(artist_id=artist_id, top_n=top_n)

if df_rec.empty:
    st.warning("Pas assez de données pour cet artiste.")
    st.stop()

st.divider()

# ---------------------------------------------------------
# KPIs (aligned)
# ---------------------------------------------------------
c1, c2, c3, c4 = st.columns(4)
with c1:
    kpi("Pays recommandés", f"{len(df_rec):,}".replace(",", " "))
with c2:
    kpi("Score max", f"{float(df_rec['tour_score'].max()):,.0f}".replace(",", " "))
with c3:
    kpi("Streams futurs max", f"{float(df_rec['pred_future_streams'].max()):,.0f}".replace(",", " "))
with c4:
    kpi("Momentum max", f"{float(df_rec['momentum_7d'].max()):,.0f}".replace(",", " "))

st.divider()

# ---------------------------------------------------------
# Table ranking
# ---------------------------------------------------------
st.subheader(f"🏆 Classement des pays — {artist_name}")

st.dataframe(
    df_rec,
    width="stretch",
    height=460,
    column_config={
        "priority_class": st.column_config.TextColumn("Priorité"),
        "trend_class": st.column_config.TextColumn("Tendance"),
        "pred_future_streams": st.column_config.NumberColumn("Streams futurs prédits", format="%,d"),
        "tour_score": st.column_config.NumberColumn("Tour score", format="%,d"),
        "momentum_7d": st.column_config.NumberColumn("Momentum 7j", format="%,d"),
        "lb_streams_sum": st.column_config.NumberColumn("Streams (28j)", format="%,d"),
        "lb_best_rank_min": st.column_config.NumberColumn("Meilleur rang (28j)", format="%.0f"),
        "lb_tracks_mean": st.column_config.NumberColumn("Nb titres moyen", format="%.2f"),
        "anchor_date": st.column_config.DatetimeColumn("Date référence"),
    },
)

st.divider()

# ---------------------------------------------------------
# Charts : priorité + tendance
# ---------------------------------------------------------
st.subheader("📊 Synthèse : Priorité & Tendance")

colA, colB = st.columns(2)

with colA:
    df_p = df_rec["priority_class"].value_counts().reset_index()
    df_p.columns = ["priority_class", "count"]
    fig_p = px.pie(df_p, names="priority_class", values="count", title="Répartition des niveaux de priorité")
    st.plotly_chart(fig_p, width="stretch")

with colB:
    df_t = df_rec["trend_class"].value_counts().reset_index()
    df_t.columns = ["trend_class", "count"]
    fig_t = px.pie(df_t, names="trend_class", values="count", title="Répartition des tendances (Growth/Stable/Decline)")
    st.plotly_chart(fig_t, width="stretch")

st.divider()

# ---------------------------------------------------------
# Carte
# ---------------------------------------------------------
st.subheader("🗺️ Carte des pays recommandés (color = tour_score)")

def iso2_to_iso3(code: str):
    try:
        return pycountry.countries.get(alpha_2=code.upper()).alpha_3
    except:
        return None

df_map = df_rec.copy()
df_map["iso3"] = df_map["country_code"].apply(iso2_to_iso3)
df_map = df_map.dropna(subset=["iso3"])

fig_map = px.choropleth(
    df_map,
    locations="iso3",
    locationmode="ISO-3",
    color="tour_score",
    hover_name="country_name",
    hover_data=["priority_class", "trend_class", "pred_future_streams", "momentum_7d"],
    title=f"Tour score — {artist_name}",
)
st.plotly_chart(fig_map, width="stretch")
