import streamlit as st
from src.utils.db import run_query

# ---------------------------------------------------------
# CONFIGURATION DE LA PAGE
# ---------------------------------------------------------
st.set_page_config(
    page_title="Géographie Musicale 🌍🎵",
    page_icon="🎶",
    layout="wide"
)

# ---------------------------------------------------------
# CSS — SIDEBAR UNIQUEMENT (logo + style)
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
        max-height: 110px;   /* 👈 ajuste ici (90–120) */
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

# ---------------------------------------------------------
# SIDEBAR (LOGO + MENU STREAMLIT)
# ---------------------------------------------------------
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
# ✅ CONTENU CENTRAL — INCHANGÉ
# ---------------------------------------------------------

# --- CSS Custom ---
st.markdown("""
    <style>
        .big-title {
            font-size: 40px !important;
            font-weight: bold;
        }
        .sub-title {
            font-size: 22px !important;
            color: #555;
        }
    </style>
""", unsafe_allow_html=True)

# --- TITRE ---
st.markdown(
    '<p class="big-title">🌍 Géographie Musicale — Tableau de Bord</p>',
    unsafe_allow_html=True
)
st.markdown(
    '<p class="sub-title">Analyse mondiale des tendances musicales via Apple Music + Spotify</p>',
    unsafe_allow_html=True
)

st.write("---")

# --- STATISTIQUES GLOBALES ---
col1, col2, col3, col4 = st.columns(4)

@st.cache_data(ttl=3600)
def get_global_stats():
    return run_query("""
        SELECT (SELECT COUNT(*) FROM dim_track) AS nb_tracks,
               (SELECT COUNT(*) FROM dim_artist) AS nb_artists,
               (SELECT COUNT(*) FROM dim_country) AS nb_countries,
               (SELECT AVG(popularity) FROM dim_track WHERE popularity IS NOT NULL) AS avg_popularity
    """)

df_stats = get_global_stats()

if not df_stats.empty:
    stats = df_stats.iloc[0]

    col1.metric("🎵 Nombre de titres", f"{stats['nb_tracks']:,}")
    col2.metric("🎤 Nombre d'artistes", f"{stats['nb_artists']:,}")
    col3.metric("🌍 Nombre de pays suivis", f"{stats['nb_countries']:,}")
    col4.metric("🔥 Popularité Spotify moyenne", f"{stats['avg_popularity']:.1f}")
else:
    st.error("Impossible de récupérer les statistiques globales.")

st.write("---")

st.subheader("📌 Navigation")
st.write("Utilisez le menu à gauche pour explorer les analyses :")
st.markdown("""
- 🌍 Analyse par Pays  
- 🎤 Profil Artistes  
- 🎶 Analyse des Genres  
- 🚀 Viralité & Hits  
- 🤖 Clustering (Machine Learning)  
- 🔗 Réseaux d'artistes  
""")
