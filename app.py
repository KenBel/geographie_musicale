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
# ✅ CONTENU CENTRAL — INCHANGÉ
# ---------------------------------------------------------

# --- CSS Custom ---
st.markdown("""
    <style>
        .hero-section {
            text-align: center;
            padding: 2rem 0;
            background: linear-gradient(135deg, rgba(30,58,138,0.1) 0%, rgba(79,70,229,0.1) 100%);
            border-radius: 15px;
            margin-bottom: 2rem;
        }
        .big-title {
            font-size: 48px !important;
            font-weight: 800;
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            -webkit-background-clip: text;
            -webkit-text-fill-color: transparent;
            margin-bottom: 0.5rem;
        }
        .sub-title {
            font-size: 20px !important;
            color: #94a3b8;
            margin-top: 0;
        }
        .metric-card {
            background: linear-gradient(135deg, rgba(30,58,138,0.05) 0%, rgba(79,70,229,0.05) 100%);
            padding: 1.5rem;
            border-radius: 12px;
            border: 1px solid rgba(148, 163, 184, 0.1);
            text-align: center;
            transition: transform 0.2s;
        }
        .metric-card:hover {
            transform: translateY(-5px);
            border-color: rgba(102, 126, 234, 0.3);
        }
        .metric-value {
            font-size: 32px;
            font-weight: bold;
            color: #667eea;
            margin: 0.5rem 0;
        }
        .metric-label {
            font-size: 14px;
            color: #94a3b8;
            text-transform: uppercase;
            letter-spacing: 0.5px;
        }
        .date-badge {
            display: inline-block;
            background: rgba(34, 197, 94, 0.1);
            color: #22c55e;
            padding: 0.5rem 1rem;
            border-radius: 20px;
            font-size: 14px;
            font-weight: 600;
            border: 1px solid rgba(34, 197, 94, 0.2);
        }
        .navigation-card {
            background: rgba(255,255,255,0.02);
            padding: 1.5rem;
            border-radius: 12px;
            border: 1px solid rgba(255,255,255,0.05);
            margin-bottom: 1rem;
        }
        .nav-item {
            display: flex;
            align-items: center;
            padding: 0.75rem;
            border-radius: 8px;
            transition: background 0.2s;
            margin: 0.5rem 0;
        }
        .nav-item:hover {
            background: rgba(102, 126, 234, 0.1);
        }
    </style>
""", unsafe_allow_html=True)

# --- HERO SECTION ---
st.markdown("""
    <div class="hero-section">
        <h1 class="big-title">🌍 Géographie Musicale</h1>
        <p class="sub-title">Explorez les tendances musicales mondiales avec Apple Music & Spotify</p>
    </div>
""", unsafe_allow_html=True)


# --- RÉCUPÉRATION DES STATISTIQUES COMPLÈTES ---
@st.cache_data(ttl=3600)
def get_global_stats():
    return run_query("""
                     SELECT (SELECT COUNT(*) FROM dim_track)                                     AS nb_tracks,
                            (SELECT COUNT(*) FROM dim_artist)                                    AS nb_artists,
                            (SELECT COUNT(*) FROM dim_country)                                   AS nb_countries,
                            (SELECT COUNT(*) FROM dim_genre)                                     AS nb_genres,
                            (SELECT MIN(chart_date) FROM fact_chart)                             AS date_min,
                            (SELECT MAX(chart_date) FROM fact_chart)                             AS date_max,
                            (SELECT SUM(streams) FROM fact_chart)                                AS total_streams,
                            (SELECT AVG(popularity) FROM dim_track WHERE popularity IS NOT NULL) AS avg_popularity
                     """)


df_stats = get_global_stats()

if df_stats.empty:
    st.error("Impossible de récupérer les statistiques globales.")
    st.stop()

stats = df_stats.iloc[0]

# --- PÉRIODE DU DATASET ---
if stats['date_min'] and stats['date_max']:
    # Convertir les dates en format lisible
    from datetime import datetime

    # Parser les dates (elles peuvent être en string ou datetime)
    if isinstance(stats['date_min'], str):
        date_min_obj = datetime.fromisoformat(stats['date_min'].replace('T00:00:00', ''))
        date_max_obj = datetime.fromisoformat(stats['date_max'].replace('T00:00:00', ''))
    else:
        date_min_obj = stats['date_min']
        date_max_obj = stats['date_max']

    # Formater en français : JJ/MM/AAAA
    date_min = date_min_obj.strftime('%d/%m/%Y')
    date_max = date_max_obj.strftime('%d/%m/%Y')

    st.markdown(f"""
        <div style="text-align: center; margin-bottom: 2rem;">
            <span class="date-badge">📅 Données du {date_min} au {date_max}</span>
        </div>
    """, unsafe_allow_html=True)

# --- STATISTIQUES PRINCIPALES (2 lignes de 4 colonnes) ---
col1, col2, col3, col4 = st.columns(4)

with col1:
    st.markdown(f"""
        <div class="metric-card">
            <div style="font-size: 28px;">🎵</div>
            <div class="metric-value">{stats['nb_tracks']:,}</div>
            <div class="metric-label">Titres</div>
        </div>
    """, unsafe_allow_html=True)

with col2:
    st.markdown(f"""
        <div class="metric-card">
            <div style="font-size: 28px;">🎤</div>
            <div class="metric-value">{stats['nb_artists']:,}</div>
            <div class="metric-label">Artistes</div>
        </div>
    """, unsafe_allow_html=True)

with col3:
    st.markdown(f"""
        <div class="metric-card">
            <div style="font-size: 28px;">🌍</div>
            <div class="metric-value">{stats['nb_countries']}</div>
            <div class="metric-label">Pays</div>
        </div>
    """, unsafe_allow_html=True)

with col4:
    st.markdown(f"""
        <div class="metric-card">
            <div style="font-size: 28px;">🎶</div>
            <div class="metric-value">{stats['nb_genres']}</div>
            <div class="metric-label">Genres musicaux</div>
        </div>
    """, unsafe_allow_html=True)

st.markdown("<br>", unsafe_allow_html=True)

# Deuxième ligne de stats
col5, col6, col7, col8 = st.columns(4)

with col5:
    total_streams_billions = stats['total_streams'] / 1_000_000_000
    st.markdown(f"""
        <div class="metric-card">
            <div style="font-size: 28px;">📊</div>
            <div class="metric-value">{total_streams_billions:.2f}B</div>
            <div class="metric-label">Streams totaux</div>
        </div>
    """, unsafe_allow_html=True)

with col6:
    st.markdown(f"""
        <div class="metric-card">
            <div style="font-size: 28px;">🔥</div>
            <div class="metric-value">{stats['avg_popularity']:.0f}/100</div>
            <div class="metric-label">Popularité moyenne</div>
        </div>
    """, unsafe_allow_html=True)

with col7:
    avg_per_country = stats['nb_tracks'] / stats['nb_countries'] if stats['nb_countries'] > 0 else 0
    st.markdown(f"""
        <div class="metric-card">
            <div style="font-size: 28px;">📈</div>
            <div class="metric-value">{avg_per_country:.0f}</div>
            <div class="metric-label">Titres / Pays</div>
        </div>
    """, unsafe_allow_html=True)

with col8:
    avg_tracks_per_artist = stats['nb_tracks'] / stats['nb_artists'] if stats['nb_artists'] > 0 else 0
    st.markdown(f"""
        <div class="metric-card">
            <div style="font-size: 28px;">🎼</div>
            <div class="metric-value">{avg_tracks_per_artist:.1f}</div>
            <div class="metric-label">Titres / Artiste</div>
        </div>
    """, unsafe_allow_html=True)

st.markdown("---")

# --- NAVIGATION RAPIDE ---
st.markdown("### 🚀 Explorez les analyses")

col_nav1, col_nav2 = st.columns(2)

with col_nav1:
    st.markdown("""
        <div class="navigation-card">
            <div class="nav-item">
                <span style="font-size: 24px; margin-right: 1rem;">🌍</span>
                <div>
                    <div style="font-weight: 600; font-size: 16px;">Analyse par Pays</div>
                    <div style="font-size: 13px; color: #94a3b8;">Top titres, artistes et genres par pays</div>
                </div>
            </div>
            <div class="nav-item">
                <span style="font-size: 24px; margin-right: 1rem;">🎤</span>
                <div>
                    <div style="font-weight: 600; font-size: 16px;">Analyse par Artiste</div>
                    <div style="font-size: 13px; color: #94a3b8;">Performance et popularité des artistes</div>
                </div>
            </div>
            <div class="nav-item">
                <span style="font-size: 24px; margin-right: 1rem;">🎶</span>
                <div>
                    <div style="font-weight: 600; font-size: 16px;">Analyse des Genres</div>
                    <div style="font-size: 13px; color: #94a3b8;">Tendances et répartition des genres musicaux</div>
                </div>
            </div>
        </div>
    """, unsafe_allow_html=True)

with col_nav2:
    st.markdown("""
        <div class="navigation-card">
            <div class="nav-item">
                <span style="font-size: 24px; margin-right: 1rem;">📈</span>
                <div>
                    <div style="font-weight: 600; font-size: 16px;">Viralité & Hits</div>
                    <div style="font-size: 13px; color: #94a3b8;">Évolution et diffusion des hits mondiaux</div>
                </div>
            </div>
            <div class="nav-item">
                <span style="font-size: 24px; margin-right: 1rem;">🌐</span>
                <div>
                    <div style="font-weight: 600; font-size: 16px;">Globe 3D Propagation</div>
                    <div style="font-size: 13px; color: #94a3b8;">Visualisation interactive de la propagation musicale</div>
                </div>
            </div>
        </div>
    """, unsafe_allow_html=True)
