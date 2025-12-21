import plotly.express as px
import pycountry
import streamlit as st
import spotipy
from spotipy.oauth2 import SpotifyClientCredentials

from src.utils.config import get_spotify_credentials
from src.ml.cold_start.cold_start_recommend import cold_start_predict


st.set_page_config(page_title="Cold Start Similarité", page_icon="🧊", layout="wide")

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



st.title("Expansion géographique d’un artiste")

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
col1, col2 = st.columns([2, 1])

with col1:
    artist_input = st.text_input("Nom de l'artiste :", value="")

with col2:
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

run = st.button("🎯 Estimer les pays (Cold Start)", use_container_width=True)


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

        st.dataframe(df_sim, use_container_width=True, height=320)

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
            use_container_width=True,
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
            st.plotly_chart(fig_map, use_container_width=True)

    except FileNotFoundError:
        st.error(
            "❌ Modèle cold start introuvable. Lance d’abord : "
            "`python -m src.ml.cold_start.build_artist_clusters`"
        )
    except Exception as e:
        st.error(f"❌ Erreur : {e}")
