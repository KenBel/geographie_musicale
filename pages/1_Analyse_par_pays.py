import plotly.express as px
import streamlit as st

from src.utils.db import run_query

# ---------------------------------------------------------
# CONFIG PAGE
# ---------------------------------------------------------
st.set_page_config(page_title="🌍 Pays", page_icon="🌍", layout="wide")

# ---------------------------------------------------------
# SIDEBAR (même style que l'accueil) — intégré ici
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
st.title("🌍 Analyse par Pays")
st.write("Explore les tendances musicales d'un pays spécifique.")


# ---------------------------------------------------------
# LISTE DES PAYS
# ---------------------------------------------------------
@st.cache_data(ttl=3600)
def get_countries():
    return run_query(
        "SELECT country_id, country_code, country_name FROM dim_country ORDER BY country_name"
    )


df_countries = get_countries()

if df_countries.empty:
    st.error("Aucun pays disponible dans la base.")
    st.stop()

df_countries["display_name"] = df_countries["country_name"].fillna(df_countries["country_code"])

country_display = st.selectbox("🌍 Sélectionne un pays :", df_countries["display_name"].tolist())
country_row = df_countries[df_countries["display_name"] == country_display].iloc[0]
country_id = int(country_row["country_id"])
country_name = country_row["display_name"]

st.divider()

# ---------------------------------------------------------
# TOP 50 DU PAYS — TABLEAU ENRICHI
# ---------------------------------------------------------
st.subheader(f"🎵 Top 50 — {country_name}")


@st.cache_data(ttl=3600)
def get_top_50(country_id):
    return run_query("""
                     SELECT dt.title,
                            da.artist_name,
                            dg.name AS genre,
                            dt.image_url,
                            fc.streams
                     FROM fact_chart fc
                              INNER JOIN dim_track dt ON dt.track_id = fc.track_id
                              INNER JOIN dim_artist da ON da.artist_id = dt.artist_id
                              LEFT JOIN track_genre tg ON tg.track_id = dt.track_id
                              LEFT JOIN dim_genre dg ON dg.genre_id = tg.genre_id
                     WHERE fc.country_id = %s
                     GROUP BY dt.track_id
                     ORDER BY fc.streams DESC
                     LIMIT 50
                     """, params=(country_id,))


df_top = get_top_50(country_id)

if df_top.empty:
    st.warning("Aucune donnée pour ce pays.")
else:
    max_streams = int(df_top["streams"].max())

    st.dataframe(
        df_top,
        width='stretch',
        height=600,
        column_config={
            "image_url": st.column_config.ImageColumn(
                "Cover",
                help="Image Spotify",
                width="small",
            ),
            "title": st.column_config.TextColumn(
                "Titre",
                width="medium",
            ),
            "artist_name": st.column_config.TextColumn(
                "Artiste",
                width="medium",
            ),
            "genre": st.column_config.TextColumn(
                "Genre",
                width="small",
            ),
            "streams": st.column_config.ProgressColumn(
                "Streams",
                help="Nombre de streams estimés",
                min_value=0,
                max_value=max_streams,
                format="%d",
            ),
        },
    )

# ---------------------------------------------------------
# TOP ARTISTES
# ---------------------------------------------------------
st.subheader(f"🎤 Artistes les plus populaires — {country_name}")


@st.cache_data(ttl=3600)
def get_top_artists(country_id):
    return run_query("""
                     SELECT da.artist_name,
                            COUNT(*) AS appearances
                     FROM fact_chart fc
                              INNER JOIN dim_track dt ON dt.track_id = fc.track_id
                              INNER JOIN dim_artist da ON da.artist_id = dt.artist_id
                     WHERE fc.country_id = %s
                     GROUP BY da.artist_id, da.artist_name
                     ORDER BY appearances DESC
                     LIMIT 15
                     """, params=(country_id,))


df_artists = get_top_artists(country_id)

if not df_artists.empty:
    fig1 = px.bar(df_artists, x="artist_name", y="appearances", title="Top artistes", text_auto=True)
    fig1.update_layout(xaxis_tickangle=-45)
    st.plotly_chart(fig1, width='stretch')
else:
    st.info("Aucun artiste trouvé.")

# ---------------------------------------------------------
# TOP GENRES
# ---------------------------------------------------------
st.subheader(f"🎶 Genres les plus populaires — {country_name}")


@st.cache_data(ttl=3600)
def get_top_genres(country_id):
    return run_query("""
                     SELECT dg.name  AS genre,
                            COUNT(*) AS count_genre
                     FROM fact_chart fc
                              INNER JOIN dim_track dt ON dt.track_id = fc.track_id
                              INNER JOIN track_genre tg ON tg.track_id = dt.track_id
                              INNER JOIN dim_genre dg ON dg.genre_id = tg.genre_id
                     WHERE fc.country_id = %s
                     GROUP BY dg.genre_id, dg.name
                     ORDER BY count_genre DESC
                     LIMIT 15
                     """, params=(country_id,))


df_genres = get_top_genres(country_id)

if not df_genres.empty:
    fig2 = px.pie(df_genres, names="genre", values="count_genre", title="Répartition des genres")
    st.plotly_chart(fig2, width='stretch')
else:
    st.info("Aucun genre associé pour ce pays.")

# ---------------------------------------------------------
# ÉVOLUTION TEMPORELLE
# ---------------------------------------------------------
st.subheader(f"📈 Évolution des streams — {country_name}")


@st.cache_data(ttl=3600)
def get_time_evolution(country_id):
    return run_query("""
                     SELECT fc.chart_date,
                            SUM(fc.streams) AS total_streams
                     FROM fact_chart fc
                     WHERE fc.country_id = %s
                     GROUP BY fc.chart_date
                     ORDER BY fc.chart_date
                     """, params=(country_id,))


df_time = get_time_evolution(country_id)

if not df_time.empty:
    fig3 = px.line(df_time, x="chart_date", y="total_streams", title="Évolution des streams")
    st.plotly_chart(fig3, width='stretch')
else:
    st.info("Pas assez de données temporelles pour ce pays.")
