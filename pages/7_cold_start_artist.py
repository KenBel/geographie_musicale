import plotly.express as px
import pycountry
import streamlit as st
import spotipy
from spotipy.oauth2 import SpotifyClientCredentials

import warnings

from src.ui.layout import hero, render_sidebar, setup_app
from src.utils.config import get_spotify_credentials
from src.ml.cold_start.cold_start_recommend import cold_start_predict

try:
    from sklearn.exceptions import InconsistentVersionWarning
except Exception:  # sklearn absent ou import impossible
    InconsistentVersionWarning = None


# ---------------------------------------------------------
# CONFIG PAGE
# ---------------------------------------------------------
setup_app(page_title="Cold Start • Expansion", page_icon="🧊")
render_sidebar()

# ---------------------------------------------------------
# PAGE CONTENT
# ---------------------------------------------------------
hero(
    "Cold Start • Expansion géographique",
    "Donne un nom, des genres et une popularité : on trouve des artistes proches et on estime les pays à prioriser.",
)

st.caption("Astuce : utilise la recherche Spotify pour pré-remplir les champs.")

# (hero remplace le titre principal)
st.divider()


# ---------------------------------------------------------
# Spotify Client
# ---------------------------------------------------------
@st.cache_resource
def create_spotify_client() -> spotipy.Spotify:
    client_id, client_secret = get_spotify_credentials()
    auth_manager = SpotifyClientCredentials(client_id=client_id, client_secret=client_secret)
    return spotipy.Spotify(auth_manager=auth_manager, requests_timeout=10, retries=3)


def search_artist_spotify(sp: spotipy.Spotify, name: str) -> dict | None:
    """Retourne {id, name, popularity, genres, image_url} ou None."""
    if not name.strip():
        return None

    results = sp.search(q=f'artist:"{name}"', type="artist", limit=1)
    items = results.get("artists", {}).get("items", [])
    if not items:
        return None

    a = items[0]
    image_url = None
    if a.get("images"):
        image_url = a["images"][0]["url"]

    return {
        "id": a.get("id"),
        "name": a.get("name"),
        "popularity": a.get("popularity", 0),
        "genres": a.get("genres", []),
        "image_url": image_url,
    }


# ---------------------------------------------------------
# UI - Recherche Spotify
# ---------------------------------------------------------
col1, col2 = st.columns([2, 1], vertical_alignment="center")

with col1:
    artist_input = st.text_input("Nom de l'artiste :", value="")

with col2:
    col2.space()
    fetch = st.button("🔎 Rechercher sur Spotify", use_container_width=True)

# Stockage état (session_state)
if "spotify_artist" not in st.session_state:
    st.session_state.spotify_artist = None

if fetch:
    try:
        sp = create_spotify_client()
        found = search_artist_spotify(sp, artist_input)
        if not found:
            st.session_state.spotify_artist = None
            st.error("Aucun artiste trouvé sur Spotify. Essaie un autre nom.")
        else:
            st.session_state.spotify_artist = found
            st.success(f"Artiste trouvé : {found['name']} (popularité={found['popularity']})")
    except Exception as e:
        st.session_state.spotify_artist = None
        st.error(f"Erreur Spotify : {e}")

artist_data = st.session_state.spotify_artist

# Affichage artiste trouvé
if artist_data:
    cA, cB = st.columns([1, 3])
    with cA:
        if artist_data["image_url"]:
            st.image(artist_data["image_url"], width=120)
    with cB:
        st.markdown(f"### ✅ {artist_data['name']}")
        st.write("**Genres :**", ", ".join(artist_data["genres"]) if artist_data["genres"] else "Non disponible")
        st.write("**Popularité Spotify :**", artist_data["popularity"])

st.divider()

# ---------------------------------------------------------
# Paramètres (auto-remplis + éditables)
# ---------------------------------------------------------
default_name = artist_data["name"] if artist_data else artist_input
default_genres = ", ".join(artist_data["genres"]) if artist_data else ""
default_pop = float(artist_data["popularity"]) if artist_data else 50.0

col3, col4, col5 = st.columns([2, 2, 1])

with col3:
    new_artist_name = st.text_input("Nom final (modifiable) :", value=default_name)

with col4:
    genres_raw = st.text_input("Genres (virgules) :", value=default_genres)

with col5:
    popularity = st.number_input(
        "Popularité (0–100)",
        min_value=0.0,
        max_value=100.0,
        value=default_pop
    )

top_n = st.slider("Nombre de pays recommandés", 5, 25, 10)

run = st.button("🎯 Estimer les pays (Cold Start)", width="stretch")


# ---------------------------------------------------------
# Helpers
# ---------------------------------------------------------
def iso2_to_iso3(code: str):
    try:
        return pycountry.countries.get(alpha_2=code.upper()).alpha_3
    except:
        return None


# ---------------------------------------------------------
# RUN
# ---------------------------------------------------------
if run:
    try:
        genres_list = [g.strip() for g in genres_raw.split(",") if g.strip()]

        if not new_artist_name.strip():
            st.error("⚠️ Mets un nom d'artiste.")
            st.stop()

        if not genres_list:
            st.error("⚠️ Mets au moins 1 genre (ou utilise le bouton Spotify).")
            st.stop()

        with warnings.catch_warnings():
            if InconsistentVersionWarning is not None:
                warnings.filterwarnings("ignore", category=InconsistentVersionWarning)
            out = cold_start_predict(
                artist_name=new_artist_name.strip(),
                genres_list=genres_list,
                popularity=float(popularity),
                top_n=int(top_n),
            )

        # -----------------------------
        # 1) Artistes similaires
        # -----------------------------
        st.subheader("👥 Artistes les plus similaires")

        df_sim = out.get("similar_artists")
        if df_sim is None or df_sim.empty:
            st.warning("Aucun artiste similaire trouvé (pas assez de données).")
            st.stop()

        st.dataframe(df_sim, width="stretch", height=320)

        # -----------------------------
        # 2) Pays recommandés
        # -----------------------------
        st.subheader("🌍 Pays recommandés")

        df_c = out.get("recommended_countries")
        if df_c is None or df_c.empty:
            st.warning("Pas assez de données pour recommander des pays.")
            st.stop()

        max_streams = int(df_c["total_streams"].max()) if "total_streams" in df_c.columns else 1

        st.dataframe(
            df_c,
            width="stretch",
            height=360,
            column_config={
                "country_code": st.column_config.TextColumn("Code"),
                "country_name": st.column_config.TextColumn("Pays"),
                "total_streams": st.column_config.ProgressColumn(
                    "Potentiel (streams)",
                    min_value=0,
                    max_value=max_streams,
                    format="%,d",
                    help="Somme des streams des artistes similaires (proxy de demande)."
                ),
                "artists_used": st.column_config.NumberColumn("Artistes utilisés", format="%d"),
                "priority_class": st.column_config.TextColumn("Priorité"),
            }
        )

        # -----------------------------
        # 3) Carte
        # -----------------------------
        st.subheader("🗺️ Carte — potentiel estimé par pays")

        df_map = df_c.copy()
        df_map["iso3"] = df_map["country_code"].apply(iso2_to_iso3)
        df_map = df_map.dropna(subset=["iso3"])

        if df_map.empty:
            st.info("Impossible d'afficher la carte (codes pays non reconnus).")
        else:
            fig_map = px.choropleth(
                df_map,
                locations="iso3",
                locationmode="ISO-3",
                color="total_streams",
                hover_name="country_name",
                hover_data=["priority_class", "artists_used"],
                title="Potentiel concert (proxy) — basé sur similarité artistes",
            )
            st.plotly_chart(fig_map, width="stretch")

    except RuntimeError as e:
        # Modèle incompatible sklearn (pack joblib ancien)
        st.error(str(e))
        st.info(
            "Pour corriger : recrée le modèle puis relance l'app.\n\n"
            "```powershell\n"
            "python -m src.ml.cold_start.build_artist_clusters\n"
            "```"
        )
    except FileNotFoundError:
        st.error(
            "❌ Modèle cold start introuvable. Lance d’abord : "
            "`python -m src.ml.cold_start.build_artist_clusters`"
        )
    except Exception as e:
        st.error(f"❌ Erreur : {e}")
