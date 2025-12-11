import plotly.express as px
import pycountry
import streamlit as st

from src.utils.db import run_query

st.set_page_config(page_title="Analyse par genre", layout="wide")

st.title("🎼 Analyse par genres musicaux")

st.write("Cette page permet d’explorer les genres les plus populaires et leur répartition mondiale.")

# ---------------------------------------------------------
# 1️⃣ TOP DES GENRES (GLOBAL)
# ---------------------------------------------------------
st.subheader("🌍 Genres les plus écoutés au monde")

# Cache this expensive query
@st.cache_data(ttl=3600)
def get_top_genres():
    return run_query("""
                      SELECT g.name AS genre,
                             SUM(fc.streams) AS total_streams
                      FROM track_genre tg
                               INNER JOIN dim_genre g ON g.genre_id = tg.genre_id
                               INNER JOIN fact_chart fc ON fc.track_id = tg.track_id
                      GROUP BY g.genre_id, g.name
                      ORDER BY total_streams DESC
                      """)

df_genres = get_top_genres()

if not df_genres.empty:
    fig = px.bar(
        df_genres.head(20),
        x="genre",
        y="total_streams",
        title="Top 20 des genres les plus écoutés",
    )
    st.plotly_chart(fig, width='stretch')
else:
    st.warning("Aucune donnée de genre trouvée.")

# ---------------------------------------------------------
# 2️⃣ ANALYSE D’UN GENRE (Sélection)
# ---------------------------------------------------------
st.subheader("🔍 Analyse détaillée d’un genre")

# Liste déroulante
genre_list = df_genres["genre"].tolist()

if genre_list:
    selected_genre = st.selectbox("Choisir un genre :", genre_list)

    # --------------------------------------
    # A. Top artistes du genre
    # --------------------------------------
    @st.cache_data(ttl=3600)
    def get_top_artists_for_genre(genre_name):
        return run_query("""
                           SELECT da.artist_name,
                                  SUM(fc.streams) AS total_streams
                           FROM dim_genre dg
                                    INNER JOIN track_genre tg ON dg.genre_id = tg.genre_id
                                    INNER JOIN dim_track dt ON dt.track_id = tg.track_id
                                    INNER JOIN dim_artist da ON da.artist_id = dt.artist_id
                                    INNER JOIN fact_chart fc ON fc.track_id = dt.track_id
                           WHERE dg.name = %s
                           GROUP BY da.artist_id, da.artist_name
                           ORDER BY total_streams DESC 
                           LIMIT 20
                           """, params=(genre_name,))

    df_artists = get_top_artists_for_genre(selected_genre)

    col1, col2 = st.columns(2)

    with col1:
        st.write("🎤 **Top artistes du genre**")
        if not df_artists.empty:
            st.dataframe(df_artists)
        else:
            st.info("Aucune donnée artiste pour ce genre.")

    # --------------------------------------
    # B. Top titres du genre
    # --------------------------------------
    @st.cache_data(ttl=3600)
    def get_top_tracks_for_genre(genre_name):
        return run_query("""
                          SELECT dt.title,
                                 da.artist_name,
                                 SUM(fc.streams) AS total_streams
                          FROM dim_genre dg
                                   INNER JOIN track_genre tg ON dg.genre_id = tg.genre_id
                                   INNER JOIN dim_track dt ON dt.track_id = tg.track_id
                                   INNER JOIN dim_artist da ON da.artist_id = dt.artist_id
                                   INNER JOIN fact_chart fc ON fc.track_id = dt.track_id
                          WHERE dg.name = %s
                          GROUP BY dt.track_id, dt.title, da.artist_name
                          ORDER BY total_streams DESC 
                          LIMIT 20
                          """, params=(genre_name,))

    df_tracks = get_top_tracks_for_genre(selected_genre)

    with col2:
        st.write("🎵 **Top titres du genre**")
        if not df_tracks.empty:
            st.dataframe(df_tracks)
        else:
            st.info("Aucune donnée titre pour ce genre.")

    # --------------------------------------
    # C. Répartition du genre par pays
    # --------------------------------------
    st.subheader("🗺️ Répartition mondiale du genre")

    @st.cache_data(ttl=3600)
    def get_genre_by_country(genre_name):
        return run_query("""
                       SELECT dc.country_code,
                              SUM(fc.streams) AS total_streams
                       FROM dim_genre dg
                                INNER JOIN track_genre tg ON dg.genre_id = tg.genre_id
                                INNER JOIN fact_chart fc ON fc.track_id = tg.track_id
                                INNER JOIN dim_country dc ON dc.country_id = fc.country_id
                       WHERE dg.name = %s
                       GROUP BY dc.country_id, dc.country_code
                       """, params=(genre_name,))

    df_map = get_genre_by_country(selected_genre)


    def alpha2_to_alpha3(code: str):
        try:
            return pycountry.countries.get(alpha_2=code).alpha_3
        except:
            return None


    if not df_map.empty:
        df_map["iso3"] = df_map["country_code"].apply(alpha2_to_alpha3)
        df_map = df_map.dropna(subset=["iso3"])

        fig_map = px.choropleth(
            df_map,
            locations="iso3",
            locationmode="ISO-3",
            color="total_streams",
            color_continuous_scale="Viridis",
            title=f"Popularité du genre '{selected_genre}' par pays",
        )
        st.plotly_chart(fig_map, width='stretch')
    else:
        st.info("Pas assez de données par pays pour ce genre.")
