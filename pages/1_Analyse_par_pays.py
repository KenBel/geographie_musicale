import plotly.express as px
import streamlit as st

from src.utils.db import run_query

st.set_page_config(page_title="Analyse par Pays", page_icon="🌍")

st.title("🌍 Analyse par Pays")
st.write("Explore les tendances musicales d'un pays spécifique.")

# --- LISTE DES PAYS ---
@st.cache_data(ttl=3600)
def get_countries():
    return run_query("SELECT country_id, country_code, country_name FROM dim_country ORDER BY country_name")

df_countries = get_countries()

if df_countries.empty:
    st.error("Aucun pays disponible dans la base.")
    st.stop()

# Create display name (prefer country_name, fallback to code)
df_countries["display_name"] = df_countries["country_name"].fillna(df_countries["country_code"])

country_display = st.selectbox("Sélectionne un pays :", df_countries["display_name"].tolist())
country_row = df_countries[df_countries["display_name"] == country_display].iloc[0]
country_id = int(country_row["country_id"])
country_name = country_row["display_name"]

st.write("---")

# --- TOP 50 DU PAYS ---
st.subheader(f"🎵 Top 50 — {country_name}")

@st.cache_data(ttl=3600)
def get_top_50(country_id):
    return run_query("""
                   SELECT fc.chart_rank,
                          dt.title,
                          da.artist_name,
                          fc.streams,
                          fc.chart_date
                   FROM fact_chart fc
                            INNER JOIN dim_track dt ON dt.track_id = fc.track_id
                            INNER JOIN dim_artist da ON da.artist_id = dt.artist_id
                   WHERE fc.country_id = %s
                   ORDER BY fc.chart_rank ASC LIMIT 50
                   """, params=(country_id,))

df_top = get_top_50(country_id)

if df_top.empty:
    st.warning("Aucune donnée pour ce pays.")
else:
    st.dataframe(df_top)

# --- TOP ARTISTES ---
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
                       ORDER BY appearances DESC LIMIT 15
                       """, params=(country_id,))

df_artists = get_top_artists(country_id)

fig1 = px.bar(df_artists, x="artist_name", y="appearances", title="Top artistes", text_auto=True)
fig1.update_layout(xaxis_tickangle=-45)
st.plotly_chart(fig1, width="stretch")

# --- TOP GENRES ---
st.subheader(f"🎶 Genres les plus populaires — {country_name}")

@st.cache_data(ttl=3600)
def get_top_genres(country_id):
    return run_query("""
                      SELECT dg.name AS genre,
                             COUNT(*) AS count_genre
                      FROM fact_chart fc
                               INNER JOIN dim_track dt ON dt.track_id = fc.track_id
                               INNER JOIN track_genre tg ON tg.track_id = dt.track_id
                               INNER JOIN dim_genre dg ON dg.genre_id = tg.genre_id
                      WHERE fc.country_id = %s
                      GROUP BY dg.genre_id, dg.name
                      ORDER BY count_genre DESC LIMIT 15
                      """, params=(country_id,))

df_genres = get_top_genres(country_id)

if not df_genres.empty:
    fig2 = px.pie(df_genres, names="genre", values="count_genre", title="Répartition des genres")
    st.plotly_chart(fig2, width="stretch")
else:
    st.info("Aucun genre associé pour ce pays.")

# --- EVOLUTION DANS LE TEMPS ---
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
    st.plotly_chart(fig3, width="stretch")
else:
    st.info("Pas assez de données temporelles pour ce pays.")
