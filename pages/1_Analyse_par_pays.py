import plotly.express as px
import streamlit as st

from src.utils.db import run_query

st.set_page_config(page_title="Analyse par Pays", page_icon="🌍")

st.title("🌍 Analyse par Pays")
st.write("Explore les tendances musicales d’un pays spécifique.")

# --- LISTE DES PAYS ---
df_countries = run_query("SELECT country_id, country_code FROM dim_country ORDER BY country_code;")

if df_countries.empty:
    st.error("Aucun pays disponible dans la base.")
    st.stop()

country = st.selectbox("Sélectionne un pays :", df_countries["country_code"])
country_id = int(df_countries[df_countries["country_code"] == country]["country_id"].values[0])

st.write("---")

# --- TOP 50 DU PAYS ---
st.subheader(f"🎵 Top 50 — {country}")

df_top = run_query("""
                   SELECT fc.chart_rank,
                          dt.title,
                          da.artist_name,
                          fc.streams,
                          fc.chart_date
                   FROM fact_chart fc
                            JOIN dim_track dt ON dt.track_id = fc.track_id
                            JOIN dim_artist da ON da.artist_id = dt.artist_id
                   WHERE fc.country_id = %s
                   ORDER BY fc.chart_rank ASC LIMIT 50;
                   """, params=(country_id,))

if df_top.empty:
    st.warning("Aucune donnée pour ce pays.")
else:
    st.dataframe(df_top)

# --- TOP ARTISTES ---
st.subheader(f"🎤 Artistes les plus populaires — {country}")

df_artists = run_query("""
                       SELECT da.artist_name,
                              COUNT(*) AS appearances
                       FROM fact_chart fc
                                JOIN dim_track dt ON dt.track_id = fc.track_id
                                JOIN dim_artist da ON da.artist_id = dt.artist_id
                       WHERE fc.country_id = %s
                       GROUP BY da.artist_name
                       ORDER BY appearances DESC LIMIT 15;
                       """, params=(country_id,))

fig1 = px.bar(df_artists, x="artist_name", y="appearances", title="Top artistes", text_auto=True)
fig1.update_layout(xaxis_tickangle=-45)
st.plotly_chart(fig1, use_container_width=True)

# --- TOP GENRES ---
st.subheader(f"🎶 Genres les plus populaires — {country}")

df_genres = run_query("""
                      SELECT dg.name  AS genre,
                             COUNT(*) AS count_genre
                      FROM fact_chart fc
                               JOIN dim_track dt ON dt.track_id = fc.track_id
                               JOIN track_genre tg ON tg.track_id = dt.track_id
                               JOIN dim_genre dg ON dg.genre_id = tg.genre_id
                      WHERE fc.country_id = %s
                      GROUP BY dg.name
                      ORDER BY count_genre DESC LIMIT 15;
                      """, params=(country_id,))

if not df_genres.empty:
    fig2 = px.pie(df_genres, names="genre", values="count_genre", title="Répartition des genres")
    st.plotly_chart(fig2, use_container_width=True)
else:
    st.info("Aucun genre associé pour ce pays.")

# --- EVOLUTION DANS LE TEMPS ---
st.subheader(f"📈 Évolution des streams — {country}")

df_time = run_query("""
                    SELECT fc.chart_date,
                           SUM(fc.streams) AS total_streams
                    FROM fact_chart fc
                    WHERE fc.country_id = %s
                    GROUP BY fc.chart_date
                    ORDER BY fc.chart_date;
                    """, params=(country_id,))

if not df_time.empty:
    fig3 = px.line(df_time, x="chart_date", y="total_streams", title="Évolution des streams")
    st.plotly_chart(fig3, use_container_width=True)
else:
    st.info("Pas assez de données temporelles pour ce pays.")
