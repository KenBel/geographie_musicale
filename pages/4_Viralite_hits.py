import plotly.express as px
import pycountry
import streamlit as st

from src.utils.db import run_query

# ---------------------------------------------------------
# CONFIG PAGE
# ---------------------------------------------------------
st.set_page_config(page_title="Viralité & Hits", page_icon="📈", layout="wide")

# ---------------------------------------------------------
# SIDEBAR (IDENTIQUE À L'ACCUEIL / PAYS / ARTISTE / GENRES)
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

      /* Prevent logo from creating sidebar scroll */
      .vm-logo-wrap img {
        max-height: 110px;
        object-fit: contain;
      }

      /* Brand text */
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

      /* Multipage menu */
      [data-testid="stSidebarNav"] li a {
        border-radius: 12px;
      }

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
st.title("📈 Viralité & Hits")

# ---------------------------------------------------------
# 1. Sélection du titre (track)
# ---------------------------------------------------------
@st.cache_data(ttl=3600)
def get_tracks():
    return run_query("SELECT track_id, title FROM dim_track ORDER BY title ASC")

tracks = get_tracks()

if tracks.empty:
    st.error("Aucun titre disponible dans la base.")
    st.stop()

track_selected = st.selectbox(
    "🎵 Sélectionnez un titre :",
    tracks["title"].tolist()
)

track_id = int(tracks.loc[tracks["title"] == track_selected, "track_id"].values[0])
track_name = track_selected

st.write(f"Vous analysez : **{track_name}**")

# ---------------------------------------------------------
# 2. Données principales du titre (toutes dates, tous pays)
# ---------------------------------------------------------
@st.cache_data(ttl=3600)
def get_track_data(track_id):
    return run_query("""
        SELECT fc.country_id,
               dc.country_name,
               dc.country_code,
               fc.chart_date,
               fc.streams,
               fc.chart_rank
        FROM fact_chart fc
        INNER JOIN dim_country dc ON dc.country_id = fc.country_id
        WHERE fc.track_id = %s
        ORDER BY fc.chart_date ASC
    """, params=(track_id,))

df = get_track_data(track_id)

if df.empty:
    st.error("Aucune donnée trouvée pour ce titre.")
    st.stop()

# ---------------------------------------------------------
# 3. Graphique – Évolution des streams
# ---------------------------------------------------------
st.subheader("📊 Évolution des streams dans le temps")

fig_streams = px.line(
    df,
    x="chart_date",
    y="streams",
    title=f"Évolution des streams — {track_name}",
    labels={"chart_date": "Date", "streams": "Streams"}
)
st.plotly_chart(fig_streams, use_container_width=True)

# ---------------------------------------------------------
# 4. Graphique – Classement dans les charts
# ---------------------------------------------------------
st.subheader("📉 Classement dans les charts")

fig_rank = px.line(
    df,
    x="chart_date",
    y="chart_rank",
    title=f"Classement dans les charts — {track_name}",
)
fig_rank.update_yaxes(autorange="reversed")  # 1 = meilleur classement
st.plotly_chart(fig_rank, use_container_width=True)

# ---------------------------------------------------------
# 5. Carte : diffusion géographique
# ---------------------------------------------------------
st.subheader("🌍 Diffusion géographique du hit")

def iso2_to_iso3(code):
    try:
        return pycountry.countries.get(alpha_2=code.upper()).alpha_3
    except Exception:
        return None

df["iso_alpha"] = df["country_code"].apply(iso2_to_iso3)

missing = df[df["iso_alpha"].isna()]
if not missing.empty:
    st.warning("⚠ Certains codes pays sont inconnus et ne seront pas affichés :")
    st.dataframe(missing[["country_code", "country_name"]], use_container_width=True)

df_map = df.dropna(subset=["iso_alpha"])

if df_map.empty:
    st.error("❌ Aucun pays valide trouvé pour tracer la carte.")
else:
    fig_map = px.choropleth(
        df_map,
        locations="iso_alpha",
        color="streams",
        hover_name="country_name",
        color_continuous_scale="Viridis",
        title=f"Carte des streams par pays — {track_name}",
    )
    st.plotly_chart(fig_map, use_container_width=True)

# ---------------------------------------------------------
# 6. Animation géographique
# ---------------------------------------------------------
st.subheader("🎞 Animation : diffusion au fil du temps")

df_sorted = df.sort_values("chart_date")

fig_anim = px.choropleth(
    df_sorted,
    locations="iso_alpha",
    color="streams",
    hover_name="country_name",
    animation_frame="chart_date",
    color_continuous_scale="Plasma",
    title=f"Diffusion dans le temps — {track_name}",
)

st.plotly_chart(fig_anim, use_container_width=True)
