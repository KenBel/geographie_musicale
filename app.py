import streamlit as st

from src.utils.db import run_query

# Configuration de la page
st.set_page_config(
    page_title="Géographie Musicale 🌍🎵",
    page_icon="🎶",
    layout="wide"
)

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
st.markdown('<p class="big-title">🌍 Géographie Musicale — Tableau de Bord</p>', unsafe_allow_html=True)
st.markdown('<p class="sub-title">Analyse mondiale des tendances musicales via Apple Music + Spotify</p>',
            unsafe_allow_html=True)

st.write("---")

# --- STATISTIQUES GLOBALES ---
col1, col2, col3, col4 = st.columns(4)

df_stats = run_query("""
                     SELECT (SELECT COUNT(*) FROM dim_track)                                     AS nb_tracks,
                            (SELECT COUNT(*) FROM dim_artist)                                    AS nb_artists,
                            (SELECT COUNT(*) FROM dim_country)                                   AS nb_countries,
                            (SELECT AVG(popularity) FROM dim_track WHERE popularity IS NOT NULL) AS avg_popularity
                     """)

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
