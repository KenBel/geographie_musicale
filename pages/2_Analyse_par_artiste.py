import plotly.express as px
import streamlit as st

from src.utils.db import run_query

# ---------------------------------------------------------
# CONFIG PAGE
# ---------------------------------------------------------
st.set_page_config(page_title="🎤 Artistes", page_icon="🎤", layout="wide")

# ---------------------------------------------------------
# SIDEBAR (IDENTIQUE À L'ACCUEIL ET ANALYSE PAR PAYS)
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

      /* Multipage menu style */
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
    st.image("assets/logo.png", width='stretch')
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
st.title("🎤 Analyse par artiste")
st.write("Explore la popularité d’un artiste à travers ses titres, les pays et le temps.")


# ---------------------------------------------------------
# LISTE DES ARTISTES
# ---------------------------------------------------------
@st.cache_data(ttl=3600)
def get_artists():
    return run_query(
        "SELECT artist_id, artist_name FROM dim_artist ORDER BY artist_name"
    )


df_artists = get_artists()

if df_artists.empty:
    st.error("Aucun artiste dans la base.")
    st.stop()

artist_name = st.selectbox(
    "Choisir un artiste :",
    df_artists["artist_name"]
)

artist_id = int(
    df_artists.loc[df_artists["artist_name"] == artist_name, "artist_id"].iloc[0]
)

st.write("---")

# =========================================================
# 1) TOP TITRES DE L'ARTISTE
# =========================================================
st.subheader(f"🎵 Titres les plus écoutés — {artist_name}")


@st.cache_data(ttl=3600)
def get_top_tracks(artist_id):
    return run_query("""
                     SELECT dt.title,
                            SUM(fc.streams)    AS total_streams,
                            MIN(fc.chart_rank) AS best_rank
                     FROM fact_chart fc
                              INNER JOIN dim_track dt ON dt.track_id = fc.track_id
                     WHERE dt.artist_id = %s
                     GROUP BY dt.track_id, dt.title
                     ORDER BY total_streams DESC
                     LIMIT 20
                     """, params=(artist_id,))


df_tracks = get_top_tracks(artist_id)

if not df_tracks.empty:
    st.dataframe(df_tracks, width='stretch')
    fig_tracks = px.bar(
        df_tracks,
        x="title",
        y="total_streams",
        title="Top titres par streams",
        text_auto=True
    )
    fig_tracks.update_layout(xaxis_tickangle=-45)
    st.plotly_chart(fig_tracks, width='stretch')
else:
    st.info("Pas de titres trouvés pour cet artiste.")

st.write("---")

# =========================================================
# 2) PAYS OÙ L'ARTISTE EST LE PLUS POPULAIRE
# =========================================================
st.subheader(f"🌍 Pays où {artist_name} est le plus écouté")


@st.cache_data(ttl=3600)
def get_artist_countries(artist_id):
    return run_query("""
                     SELECT dc.country_code,
                            SUM(fc.streams) AS total_streams
                     FROM fact_chart fc
                              INNER JOIN dim_track dt ON dt.track_id = fc.track_id
                              INNER JOIN dim_country dc ON dc.country_id = fc.country_id
                     WHERE dt.artist_id = %s
                     GROUP BY dc.country_id, dc.country_code
                     ORDER BY total_streams DESC
                     """, params=(artist_id,))


df_countries = get_artist_countries(artist_id)

if not df_countries.empty:
    fig_country = px.bar(
        df_countries.head(20),
        x="country_code",
        y="total_streams",
        title=f"Streams par pays pour {artist_name}",
        text_auto=True
    )
    st.plotly_chart(fig_country, width='stretch')
else:
    st.info("Pas assez de données pour calculer les pays principaux.")

st.write("---")

# =========================================================
# 3) ÉVOLUTION TEMPORELLE DES STREAMS
# =========================================================
st.subheader(f"📈 Évolution des streams dans le temps — {artist_name}")


@st.cache_data(ttl=3600)
def get_artist_time_evolution(artist_id):
    return run_query("""
                     SELECT fc.chart_date,
                            SUM(fc.streams) AS total_streams
                     FROM fact_chart fc
                              INNER JOIN dim_track dt ON dt.track_id = fc.track_id
                     WHERE dt.artist_id = %s
                     GROUP BY fc.chart_date
                     ORDER BY fc.chart_date ASC
                     """, params=(artist_id,))


df_time = get_artist_time_evolution(artist_id)

if not df_time.empty:
    fig_time = px.line(
        df_time,
        x="chart_date",
        y="total_streams",
        title=f"Évolution des streams pour {artist_name}"
    )
    st.plotly_chart(fig_time, width='stretch')
else:
    st.info("Pas assez de données temporelles pour cet artiste.")
