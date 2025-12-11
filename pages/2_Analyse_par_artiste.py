import plotly.express as px
import streamlit as st

from src.utils.db import run_query

st.set_page_config(page_title="Analyse par artiste", layout="wide")

st.title("🎤 Analyse par artiste")
st.write("Explore la popularité d’un artiste à travers ses titres, les pays et le temps.")

# --- LISTE DES ARTISTES ---
df_artists = run_query("SELECT artist_id, artist_name FROM dim_artist ORDER BY artist_name;")

if df_artists.empty:
    st.error("Aucun artiste dans la base.")
    st.stop()

artist_name = st.selectbox("Choisir un artiste :", df_artists["artist_name"])
artist_id = int(df_artists.loc[df_artists["artist_name"] == artist_name, "artist_id"].iloc[0])

st.write("---")

# ==============================
# 1) TOP TITRES DE L'ARTISTE
# ==============================
st.subheader(f"🎵 Titres les plus écoutés — {artist_name}")

df_tracks = run_query("""
                      SELECT dt.title,
                             SUM(fc.streams)    AS total_streams,
                             MIN(fc.chart_rank) AS best_rank
                      FROM fact_chart fc
                               JOIN dim_track dt ON dt.track_id = fc.track_id
                      WHERE dt.artist_id = %s
                      GROUP BY dt.track_id, dt.title
                      ORDER BY total_streams DESC LIMIT 20;
                      """, params=(artist_id,))

if not df_tracks.empty:
    st.dataframe(df_tracks)
    fig_tracks = px.bar(
        df_tracks,
        x="title",
        y="total_streams",
        title="Top titres par streams",
        text_auto=True
    )
    fig_tracks.update_layout(xaxis_tickangle=-45)
    st.plotly_chart(fig_tracks, use_container_width=True)
else:
    st.info("Pas de titres trouvés pour cet artiste.")

st.write("---")

# ==============================
# 2) PAYS OÙ L'ARTISTE EST LE PLUS POPULAIRE
# ==============================
st.subheader(f"🌍 Pays où {artist_name} est le plus écouté")

df_countries = run_query("""
                         SELECT dc.country_code,
                                SUM(fc.streams) AS total_streams
                         FROM fact_chart fc
                                  JOIN dim_track dt ON dt.track_id = fc.track_id
                                  JOIN dim_country dc ON dc.country_id = fc.country_id
                         WHERE dt.artist_id = %s
                         GROUP BY dc.country_code
                         ORDER BY total_streams DESC;
                         """, params=(artist_id,))

if not df_countries.empty:
    fig_country = px.bar(
        df_countries.head(20),
        x="country_code",
        y="total_streams",
        title=f"Streams par pays pour {artist_name}",
        text_auto=True
    )
    st.plotly_chart(fig_country, use_container_width=True)
else:
    st.info("Pas assez de données pour calculer les pays principaux.")

st.write("---")

# ==============================
# 3) EVOLUTION TEMPORELLE DES STREAMS
# ==============================
st.subheader(f"📈 Évolution des streams dans le temps — {artist_name}")

df_time = run_query("""
                    SELECT fc.chart_date,
                           SUM(fc.streams) AS total_streams
                    FROM fact_chart fc
                             JOIN dim_track dt ON dt.track_id = fc.track_id
                    WHERE dt.artist_id = %s
                    GROUP BY fc.chart_date
                    ORDER BY fc.chart_date ASC;
                    """, params=(artist_id,))

if not df_time.empty:
    fig_time = px.line(
        df_time,
        x="chart_date",
        y="total_streams",
        title=f"Évolution des streams pour {artist_name}"
    )
    st.plotly_chart(fig_time, use_container_width=True)
else:
    st.info("Pas assez de données temporelles pour cet artiste.")
