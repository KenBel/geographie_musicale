import plotly.express as px
import pycountry
import streamlit as st

from src.utils.db import run_query
from src.ml.tour_predict import recommend_countries_for_artist

# ---------------------------------------------------------
# CONFIG PAGE
# ---------------------------------------------------------
st.set_page_config(page_title="🎤 Tour Planner (ML)", page_icon="🎤", layout="wide")

# ---------------------------------------------------------
# SIDEBAR (même style que l'accueil / autres pages) — intégré ici
# ---------------------------------------------------------
st.markdown(
    """
    <style>
      /* Sidebar background */
      [data-testid="stSidebar"] {
        background: linear-gradient(180deg, rgba(14,18,30,1) 0%, rgba(10,12,22,1) 100%);
        border-right: 1px solid rgba(255,255,255,0.06);
      }

      /* Sidebar content spacing */
      [data-testid="stSidebarContent"] {
        padding-top: 10px;
      }

      /* Compact logo container */
      .vm-logo-wrap {
        display: flex;
        justify-content: center;
        align-items: center;
        padding: 10px 10px 6px 10px;
      }

      /* Limit logo height to avoid sidebar scroll */
      .vm-logo-wrap img {
        max-height: 110px;   /* ajuste ici (90–120) */
        object-fit: contain;
      }

      /* Brand text under logo */
      .vm-brand {
        text-align: center;
        margin-top: -4px;
        margin-bottom: 8px;
      }
      .vm-brand h1 {
        font-size: 16px;
        margin: 0;
        letter-spacing: 0.6px;
      }
      .vm-brand p {
        font-size: 11px;
        margin: 2px 0 0 0;
        opacity: 0.75;
      }

      /* Keep Streamlit multipage menu clean */
      [data-testid="stSidebarNav"] li a {
        border-radius: 12px;
      }

      /* Optional: hide Streamlit footer */
      footer { visibility: hidden; }
    </style>
    """,
    unsafe_allow_html=True,
)

with st.sidebar:
    st.markdown('<div class="vm-logo-wrap">', unsafe_allow_html=True)
    st.image("assets/logo.png", use_container_width=True)
    st.markdown("</div>", unsafe_allow_html=True)

    st.markdown(
        """
        <div class="vm-brand">
          <h1>VIEWMUSIC</h1>
          <p>Apple Music + Spotify Analytics</p>
        </div>
        """,
        unsafe_allow_html=True,
    )

    st.divider()
    st.caption("📌 Utilisez le menu pour naviguer")

# ---------------------------------------------------------
# PAGE CONTENT
# ---------------------------------------------------------
st.title("🎤 Tour Planner — Recommandation de pays (ML)")
st.write(
    "Cette page recommande les pays où organiser une tournée pour un artiste, "
    "en se basant sur une **prédiction de demande future (streams)** et une **tendance**."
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

artist_name = st.selectbox("Choisir un artiste :", df_artists["artist_name"].tolist())
artist_id = int(df_artists.loc[df_artists["artist_name"] == artist_name, "artist_id"].iloc[0])

top_n = st.slider("Nombre de pays affichés", 5, 30, 15)

df_rec = recommend_countries_for_artist(artist_id=artist_id, top_n=top_n)

if df_rec.empty:
    st.warning("Pas assez de données pour cet artiste.")
    st.stop()

# ---------------------------------------------------------
# KPIs
# ---------------------------------------------------------
c1, c2, c3, c4 = st.columns(4)
c1.metric("Pays recommandés", f"{len(df_rec)}")
c2.metric("Score max", f"{df_rec['tour_score'].max():,.0f}")
c3.metric("Streams futurs max (prédits)", f"{df_rec['pred_future_streams'].max():,.0f}")
c4.metric("Momentum max", f"{df_rec['momentum_7d'].max():,.0f}")

st.divider()

# ---------------------------------------------------------
# Table ranking
# ---------------------------------------------------------
st.subheader(f"🏆 Classement des pays — {artist_name}")

st.dataframe(
    df_rec,
    use_container_width=True,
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
    st.plotly_chart(fig_p, use_container_width=True)

with colB:
    df_t = df_rec["trend_class"].value_counts().reset_index()
    df_t.columns = ["trend_class", "count"]
    fig_t = px.pie(df_t, names="trend_class", values="count", title="Répartition des tendances (Growth/Stable/Decline)")
    st.plotly_chart(fig_t, use_container_width=True)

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
st.plotly_chart(fig_map, use_container_width=True)

