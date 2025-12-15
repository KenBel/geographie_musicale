import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from my_component import globe_component
from src.utils.db import run_query

st.set_page_config(
    page_title="🌐 Globe 3D",
    page_icon="🌐",
    layout="wide",
    initial_sidebar_state="expanded"
)

st.markdown("""
<style>
    .metric-card {
        background-color: #262730;
        padding: 15px;
        border-radius: 10px;
        border: 1px solid #444;
        text-align: center;
        margin-bottom: 10px;
    }
    .track-info {
        background-color: #262730;
        padding: 20px;
        border-radius: 10px;
        border: 1px solid #444;
        margin-bottom: 20px;
    }
    img { border-radius: 5px; }
    h1, h2, h3, h4 { color: #FAFAFA; font-family: 'Helvetica Neue', sans-serif; }
</style>
""", unsafe_allow_html=True)


@st.cache_resource
def get_connection():
    try:
        from src.utils.db import run_query
        return True
    except Exception as e:
        st.error(f"Erreur connexion BDD : {e}")
        return False


@st.cache_data(ttl=3600)
def get_all_tracks():
    query = """
            SELECT dt.track_id,
                   dt.title,
                   da.artist_name,
                   MIN(g.name) AS genre_name
            FROM fact_chart fc
                     INNER JOIN dim_track dt ON dt.track_id = fc.track_id
                     INNER JOIN dim_artist da ON da.artist_id = dt.artist_id
                     LEFT JOIN track_genre tg ON tg.track_id = dt.track_id
                     LEFT JOIN dim_genre g ON g.genre_id = tg.genre_id
            GROUP BY dt.track_id, dt.title, da.artist_id, da.artist_name
            ORDER BY dt.title \
            """
    try:
        return run_query(query)
    except:
        return pd.DataFrame()


@st.cache_data(ttl=600)
def get_track_propagation(track_id):
    query = """
            SELECT dc.country_id,
                   dc.country_code,
                   dc.country_name,
                   SUM(fc.streams)               as total_streams,
                   COUNT(DISTINCT fc.chart_date) as weeks_in_chart,
                   MIN(fc.chart_date)            as first_appearance,
                   MAX(fc.chart_date)            as last_appearance,
                   MIN(fc.chart_rank)            as best_rank
            FROM fact_chart fc
                     INNER JOIN dim_country dc ON dc.country_id = fc.country_id
            WHERE fc.track_id = %s
            GROUP BY dc.country_id, dc.country_code, dc.country_name
            ORDER BY total_streams DESC \
            """
    try:
        return run_query(query, params=(track_id,))
    except:
        return pd.DataFrame()


@st.cache_data(ttl=600)
def get_track_timeline(track_id):
    """Récupère la timeline de propagation d'un titre"""
    query = """
            SELECT fc.chart_date,
                   dc.country_name,
                   dc.country_code,
                   MIN(fc.chart_rank) as best_rank,
                   SUM(fc.streams)    as daily_streams
            FROM fact_chart fc
                     INNER JOIN dim_country dc ON dc.country_id = fc.country_id
            WHERE fc.track_id = %s
            GROUP BY fc.chart_date, dc.country_id, dc.country_name, dc.country_code
            ORDER BY fc.chart_date \
            """
    try:
        return run_query(query, params=(track_id,))
    except:
        return pd.DataFrame()


@st.cache_data(ttl=600)
def get_track_info(track_id):
    """Récupère les infos du titre"""
    query = """
            SELECT dt.title,
                   da.artist_name,
                   g.name                        AS genre_name,
                   COUNT(DISTINCT fc.country_id) as countries_count,
                   SUM(fc.streams)               as total_streams
            FROM dim_track dt
                     INNER JOIN dim_artist da ON da.artist_id = dt.artist_id
                     LEFT JOIN track_genre tg ON tg.track_id = dt.track_id
                     LEFT JOIN dim_genre g ON g.genre_id = tg.genre_id
                     LEFT JOIN fact_chart fc ON fc.track_id = dt.track_id
            WHERE dt.track_id = %s
            GROUP BY dt.track_id, dt.title, da.artist_id, da.artist_name, g.genre_id, g.name \
            """
    try:
        result = run_query(query, params=(track_id,))
        return result.iloc[0] if not result.empty else None
    except:
        return None


# ==========================================
# SIDEBAR - SÉLECTION DU TITRE
# ==========================================

# st.sidebar.image("logo.png", use_container_width=True)
st.sidebar.markdown("---")
st.sidebar.header("🎵 Sélection du Titre")

df_tracks = get_all_tracks()

if df_tracks.empty:
    st.error("Aucun titre disponible dans la base.")
    st.stop()

# Dédupliquer par track_id au cas où il y aurait encore des doublons
df_tracks = df_tracks.drop_duplicates(subset=['track_id']).reset_index(drop=True)

# Créer les options de sélection
df_tracks['display'] = df_tracks['title'] + " — " + df_tracks['artist_name']

# Dédupliquer aussi les options d'affichage pour éviter toute confusion
df_tracks = df_tracks.drop_duplicates(subset=['display']).reset_index(drop=True)

track_options = df_tracks['display'].tolist()

selected_track = st.sidebar.selectbox("Choisir un titre :", track_options)
selected_idx = track_options.index(selected_track)
selected_track_id = df_tracks.iloc[selected_idx]['track_id']

# Récupérer les infos du titre
track_info = get_track_info(selected_track_id)

if track_info is not None:
    st.sidebar.markdown("---")
    st.sidebar.subheader("📊 Infos")

    st.sidebar.markdown(f"**{track_info['title']}**")
    st.sidebar.text(f"{track_info['artist_name']}")

    if pd.notna(track_info['genre_name']):
        st.sidebar.caption(f"Genre: {track_info['genre_name']}")

    st.sidebar.metric("Pays couverts", int(track_info['countries_count']))
    st.sidebar.metric("Streams totaux", f"{int(track_info['total_streams']):,}")

# ==========================================
# MAIN PAGE
# ==========================================

st.title("🌍 Propagation Musicale 3D")
st.markdown(f"**Visualisez la propagation d'un titre à travers le monde**")

# Récupérer les données de propagation
df_propagation = get_track_propagation(selected_track_id)

if df_propagation.empty:
    st.warning("Aucune donnée de propagation pour ce titre.")
    st.stop()

# ==========================================
# GLOBE 3D INTERACTIF REACT - PROPAGATION MUSICALE
# ==========================================

st.subheader("🌐 Visualisation Mondiale")

# Coordonnées pour chaque code pays
country_coords = {
    'US': {'lat': 37.0902, 'lon': -95.7129}, 'FR': {'lat': 46.2276, 'lon': 2.2137},
    'GB': {'lat': 55.3781, 'lon': -3.4360}, 'UK': {'lat': 55.3781, 'lon': -3.4360},
    'DE': {'lat': 51.1657, 'lon': 10.4515}, 'JP': {'lat': 36.2048, 'lon': 138.2529},
    'BR': {'lat': -14.2350, 'lon': -51.9253}, 'CA': {'lat': 56.1304, 'lon': -106.3468},
    'IT': {'lat': 41.8719, 'lon': 12.5674}, 'ES': {'lat': 40.4637, 'lon': -3.7492},
    'AU': {'lat': -25.2744, 'lon': 133.7751}, 'KR': {'lat': 35.9078, 'lon': 127.7669},
    'RU': {'lat': 61.5240, 'lon': 105.3188}, 'VN': {'lat': 14.0583, 'lon': 108.2772},
    'MX': {'lat': 23.6345, 'lon': -102.5528}, 'IN': {'lat': 20.5937, 'lon': 78.9629},
    'CN': {'lat': 35.8617, 'lon': 104.1954}, 'ZA': {'lat': -30.5595, 'lon': 22.9375},
    'AR': {'lat': -38.4161, 'lon': -63.6167}, 'TR': {'lat': 38.9637, 'lon': 35.2433},
    'NL': {'lat': 52.1326, 'lon': 5.2913}, 'PT': {'lat': 39.3999, 'lon': -8.2245},
    'PL': {'lat': 51.9194, 'lon': 19.1451}, 'CH': {'lat': 46.8182, 'lon': 8.2275},
    'BE': {'lat': 50.5039, 'lon': 4.4699}, 'SE': {'lat': 60.1282, 'lon': 18.6435},
    'NO': {'lat': 60.4720, 'lon': 8.4689}, 'DK': {'lat': 56.2639, 'lon': 9.5018},
    'FI': {'lat': 61.9241, 'lon': 25.7482}, 'IE': {'lat': 53.4129, 'lon': -8.2439},
    'AT': {'lat': 47.5162, 'lon': 14.5501}, 'GR': {'lat': 39.0742, 'lon': 21.8243},
    'HU': {'lat': 47.1625, 'lon': 19.5033}, 'CZ': {'lat': 49.8175, 'lon': 15.4730},
    'SK': {'lat': 48.6690, 'lon': 19.6990}, 'UA': {'lat': 48.3794, 'lon': 31.1656},
    'RO': {'lat': 45.9432, 'lon': 24.9668}, 'CO': {'lat': 4.5709, 'lon': -74.2973},
    'CL': {'lat': -35.6751, 'lon': -71.5430}, 'PE': {'lat': -9.1900, 'lon': -75.0152},
    'EC': {'lat': -1.8312, 'lon': -78.1834}, 'SG': {'lat': 1.3521, 'lon': 103.8198},
    'TH': {'lat': 15.8700, 'lon': 100.9925}, 'MY': {'lat': 4.2105, 'lon': 101.6964},
    'PH': {'lat': 12.8797, 'lon': 121.7740}, 'ID': {'lat': -0.7893, 'lon': 113.9213},
    'NZ': {'lat': -40.9006, 'lon': 174.8860}, 'AE': {'lat': 23.4241, 'lon': 53.8478},
    'SA': {'lat': 23.8859, 'lon': 45.0792}, 'IL': {'lat': 31.0461, 'lon': 34.8516},
    'EG': {'lat': 26.8206, 'lon': 30.8025}, 'KE': {'lat': -0.0236, 'lon': 37.9062},
    'NG': {'lat': 9.0820, 'lon': 8.6753}, 'TW': {'lat': 23.6978, 'lon': 120.9605},
    'HK': {'lat': 22.3193, 'lon': 114.1694}, 'LB': {'lat': 33.8547, 'lon': 35.8623},
    'LT': {'lat': 55.1694, 'lon': 23.8813}, 'LU': {'lat': 49.8153, 'lon': 6.1296},
    'KZ': {'lat': 48.0196, 'lon': 66.9237}, 'SI': {'lat': 46.1512, 'lon': 14.9955},
    'EE': {'lat': 58.5953, 'lon': 25.0136},
}

# Préparer les données pour le globe 3D
df_globe = df_propagation.copy()
df_globe['lat'] = df_globe['country_code'].map(lambda x: country_coords.get(x, {}).get('lat', 0))
df_globe['lon'] = df_globe['country_code'].map(lambda x: country_coords.get(x, {}).get('lon', 0))

# Afficher le titre et les contrôles
st.markdown(f"**🎵 {selected_track}** • {len(df_globe)} pays")

# Contrôles de propagation
animate_col, info_col = st.columns([1, 3])
with animate_col:
    simulate_propagation = st.checkbox("▶️ Animation", value=True)
with info_col:
    st.caption("🖱️ **Clic + Glisser** pour tourner • **Molette** pour zoomer • **Survol** pour voir les détails")

# Préparer les données de pays pour la coloration du globe
# Créer un mapping EXHAUSTIF avec toutes les variantes de codes pays pour garantir la compatibilité avec le GeoJSON
country_data = []

# Mapping complet de TOUS les codes pays possibles (ISO-2, ISO-3, variantes)
complete_code_mapping = {
    'UK': ['GB', 'GBR', 'United Kingdom'],
    'US': ['USA', 'United States', 'United States of America'],
    'FR': ['FRA', 'France'],
    'DE': ['DEU', 'Germany', 'Deutschland'],
    'IT': ['ITA', 'Italy'],
    'ES': ['ESP', 'Spain'],
    'CN': ['CHN', 'China'],
    'JP': ['JPN', 'Japan'],
    'BR': ['BRA', 'Brazil'],
    'CA': ['CAN', 'Canada'],
    'AU': ['AUS', 'Australia'],
    'RU': ['RUS', 'Russia', 'Russian Federation'],
    'IN': ['IND', 'India'],
    'MX': ['MEX', 'Mexico'],
    'KR': ['KOR', 'South Korea', 'Korea'],
    'NL': ['NLD', 'Netherlands'],
    'SE': ['SWE', 'Sweden'],
    'NO': ['NOR', 'Norway'],
    'DK': ['DNK', 'Denmark'],
    'FI': ['FIN', 'Finland'],
    'PL': ['POL', 'Poland'],
    'BE': ['BEL', 'Belgium'],
    'AT': ['AUT', 'Austria'],
    'CH': ['CHE', 'Switzerland'],
    'PT': ['PRT', 'Portugal'],
    'GR': ['GRC', 'Greece'],
    'CZ': ['CZE', 'Czech Republic', 'Czechia'],
    'AR': ['ARG', 'Argentina'],
    'CL': ['CHL', 'Chile'],
    'CO': ['COL', 'Colombia'],
    'PE': ['PER', 'Peru'],
    'VN': ['VNM', 'Vietnam', 'Viet Nam'],
    'TH': ['THA', 'Thailand'],
    'MY': ['MYS', 'Malaysia'],
    'SG': ['SGP', 'Singapore'],
    'ID': ['IDN', 'Indonesia'],
    'PH': ['PHL', 'Philippines'],
    'NZ': ['NZL', 'New Zealand'],
    'ZA': ['ZAF', 'South Africa'],
    'EG': ['EGY', 'Egypt'],
    'SA': ['SAU', 'Saudi Arabia'],
    'AE': ['ARE', 'United Arab Emirates', 'UAE'],
    'IL': ['ISR', 'Israel'],
    'TR': ['TUR', 'Turkey'],
    'UA': ['UKR', 'Ukraine'],
    'RO': ['ROU', 'Romania'],
    'HU': ['HUN', 'Hungary'],
    'IE': ['IRL', 'Ireland'],
    'SK': ['SVK', 'Slovakia'],
    'HR': ['HRV', 'Croatia'],
    'SI': ['SVN', 'Slovenia'],
    'LT': ['LTU', 'Lithuania'],
    'LV': ['LVA', 'Latvia'],
    'EE': ['EST', 'Estonia'],
    'BG': ['BGR', 'Bulgaria'],
    'RS': ['SRB', 'Serbia'],
    'BA': ['BIH', 'Bosnia and Herzegovina'],
    'MK': ['MKD', 'North Macedonia', 'Macedonia'],
    'AL': ['ALB', 'Albania'],
    'KZ': ['KAZ', 'Kazakhstan'],
    'UZ': ['UZB', 'Uzbekistan'],
    'BY': ['BLR', 'Belarus'],
    'MD': ['MDA', 'Moldova'],
    'GE': ['GEO', 'Georgia'],
    'AM': ['ARM', 'Armenia'],
    'AZ': ['AZE', 'Azerbaijan'],
    'IQ': ['IRQ', 'Iraq'],
    'IR': ['IRN', 'Iran'],
    'LB': ['LBN', 'Lebanon'],
    'JO': ['JOR', 'Jordan'],
    'KW': ['KWT', 'Kuwait'],
    'OM': ['OMN', 'Oman'],
    'QA': ['QAT', 'Qatar'],
    'BH': ['BHR', 'Bahrain'],
    'YE': ['YEM', 'Yemen'],
    'SY': ['SYR', 'Syria'],
    'MA': ['MAR', 'Morocco'],
    'DZ': ['DZA', 'Algeria'],
    'TN': ['TUN', 'Tunisia'],
    'LY': ['LBY', 'Libya'],
    'SD': ['SDN', 'Sudan'],
    'ET': ['ETH', 'Ethiopia'],
    'KE': ['KEN', 'Kenya'],
    'UG': ['UGA', 'Uganda'],
    'TZ': ['TZA', 'Tanzania'],
    'GH': ['GHA', 'Ghana'],
    'NG': ['NGA', 'Nigeria'],
    'CI': ['CIV', "Côte d'Ivoire", "Ivory Coast"],
    'SN': ['SEN', 'Senegal'],
    'CM': ['CMR', 'Cameroon'],
    'AO': ['AGO', 'Angola'],
    'MZ': ['MOZ', 'Mozambique'],
    'ZW': ['ZWE', 'Zimbabwe'],
    'BW': ['BWA', 'Botswana'],
    'NA': ['NAM', 'Namibia'],
    'TW': ['TWN', 'Taiwan'],
    'HK': ['HKG', 'Hong Kong'],
    'MO': ['MAC', 'Macau'],
    'KP': ['PRK', 'North Korea'],
    'MM': ['MMR', 'Myanmar', 'Burma'],
    'KH': ['KHM', 'Cambodia'],
    'LA': ['LAO', 'Laos'],
    'BD': ['BGD', 'Bangladesh'],
    'PK': ['PAK', 'Pakistan'],
    'AF': ['AFG', 'Afghanistan'],
    'NP': ['NPL', 'Nepal'],
    'LK': ['LKA', 'Sri Lanka'],
    'MV': ['MDV', 'Maldives'],
    'BN': ['BRN', 'Brunei'],
    'TL': ['TLS', 'East Timor', 'Timor-Leste'],
    'VE': ['VEN', 'Venezuela'],
    'UY': ['URY', 'Uruguay'],
    'PY': ['PRY', 'Paraguay'],
    'BO': ['BOL', 'Bolivia'],
    'EC': ['ECU', 'Ecuador'],
    'CR': ['CRI', 'Costa Rica'],
    'PA': ['PAN', 'Panama'],
    'GT': ['GTM', 'Guatemala'],
    'HN': ['HND', 'Honduras'],
    'SV': ['SLV', 'El Salvador'],
    'NI': ['NIC', 'Nicaragua'],
    'CU': ['CUB', 'Cuba'],
    'DO': ['DOM', 'Dominican Republic'],
    'HT': ['HTI', 'Haiti'],
    'JM': ['JAM', 'Jamaica'],
    'TT': ['TTO', 'Trinidad and Tobago'],
    'BS': ['BHS', 'Bahamas'],
    'BB': ['BRB', 'Barbados'],
    'LC': ['LCA', 'Saint Lucia'],
    'GD': ['GRD', 'Grenada'],
    'IS': ['ISL', 'Iceland'],
    'MT': ['MLT', 'Malta'],
    'CY': ['CYP', 'Cyprus'],
    'LU': ['LUX', 'Luxembourg'],
    'MC': ['MCO', 'Monaco'],
    'LI': ['LIE', 'Liechtenstein'],
    'AD': ['AND', 'Andorra'],
    'SM': ['SMR', 'San Marino'],
    'VA': ['VAT', 'Vatican'],
}

for _, row in df_globe.iterrows():
    code = row['country_code']
    streams = int(row['total_streams'])
    name = row['country_name']

    # Ajouter le code principal
    country_data.append({
        'countryCode': code,
        'streams': streams,
        'countryName': name
    })

    # Ajouter TOUTES les variantes de codes pour ce pays
    if code in complete_code_mapping:
        for variant in complete_code_mapping[code]:
            country_data.append({
                'countryCode': variant,
                'streams': streams,
                'countryName': name
            })

    # Ajouter aussi le nom du pays comme code (au cas où)
    country_data.append({
        'countryCode': name,
        'streams': streams,
        'countryName': name
    })

# Créer les arcs de propagation depuis le pays avec le plus de streams
arcs = []

if not df_globe.empty:
    # Trouver le pays d'origine (celui avec le plus de streams)
    origin_country = df_globe.loc[df_globe['total_streams'].idxmax()]
    origin_code = origin_country['country_code']
    origin_coords = country_coords.get(origin_code, {'lat': 0, 'lon': 0})

    # Trier les autres pays par nombre de streams (décroissant)
    other_countries = df_globe[df_globe['country_code'] != origin_code].sort_values('total_streams', ascending=False)

    # Couleurs de propagation basées sur l'intensité des streams
    colors = ["#ffff00", "#ffd700", "#ff8c00", "#ff4500", "#ff0000", "#00bfff", "#0000ff", "#8a2be2"]

    # Créer les arcs depuis le pays principal vers tous les autres
    for idx, (_, row) in enumerate(other_countries.iterrows()):
        country_code = row['country_code']

        if country_code in country_coords:
            target_coords = country_coords[country_code]

            # Calculer l'altitude de l'arc basée sur la distance
            distance = ((origin_coords['lat'] - target_coords['lat']) ** 2 +
                        (origin_coords['lon'] - target_coords['lon']) ** 2) ** 0.5
            arc_alt = min(0.3, distance / 200)

            # Choisir la couleur selon le niveau de streams du pays cible
            # Les pays avec plus de streams ont des arcs plus chauds (jaune/or)
            max_streams = other_countries['total_streams'].max()
            stream_ratio = row['total_streams'] / max_streams if max_streams > 0 else 0

            # Mapper le ratio de streams à un index de couleur
            color_idx = int(stream_ratio * (len(colors) - 1))
            color = colors[color_idx]

            arcs.append({
                'order': idx + 1,
                'startLat': origin_coords['lat'],
                'startLng': origin_coords['lon'],
                'endLat': target_coords['lat'],
                'endLng': target_coords['lon'],
                'arcAlt': arc_alt,
                'color': color
            })

# Configuration du globe
globe_config = {
    "pointSize": 4,
    "globeColor": "#062056",
    "showAtmosphere": True,
    "atmosphereColor": "#FFFFFF",
    "atmosphereAltitude": 0.1,
    "emissive": "#062056",
    "emissiveIntensity": 0.1,
    "shininess": 0.9,
    "polygonColor": "rgba(255,255,255,0.7)",
    "ambientLight": "#38bdf8",
    "directionalLeftLight": "#ffffff",
    "directionalTopLight": "#ffffff",
    "pointLight": "#ffffff",
    "arcTime": 1000,
    "arcLength": 0.9,
    "rings": 1,
    "maxRings": 3,
    "autoRotate": True,
    "autoRotateSpeed": 0.5,
}

# Afficher le globe React 3D
globe_component(
    title=f"🎵 {selected_track}",
    description=f"Propagation sur {len(df_globe)} pays",
    arcs=arcs,
    country_data=country_data,
    globe_config=globe_config,
    colors=["#ff0000", "#ff8c00", "#00ff00", "#00bfff", "#8a2be2"],
    simulate_music=simulate_propagation,
    music_speed=1500,
    key="music_globe",
    height=900
)

# ==========================================
# LÉGENDE SIMPLIFIÉE ET AMÉLIORÉE
# ==========================================
st.markdown("---")

# Légende en 2 colonnes : Pays et Arcs
col_legend_left, col_legend_right = st.columns(2)

with col_legend_left:
    st.markdown("### 🗺️ Couleurs des Pays")
    st.markdown("""
    <div style="background: rgba(255,255,255,0.05); padding: 20px; border-radius: 10px; border: 1px solid rgba(255,255,255,0.1);">
        <div style="display: flex; align-items: center; margin-bottom: 12px;">
            <div style="width: 40px; height: 20px; background: linear-gradient(to right, #00c896, #64ff64); border-radius: 4px; margin-right: 12px;"></div>
            <span style="color: white;">Peu de streams</span>
        </div>
        <div style="display: flex; align-items: center; margin-bottom: 12px;">
            <div style="width: 40px; height: 20px; background: linear-gradient(to right, #64c8c8, #6464c8); border-radius: 4px; margin-right: 12px;"></div>
            <span style="color: white;">Streams faibles</span>
        </div>
        <div style="display: flex; align-items: center; margin-bottom: 12px;">
            <div style="width: 40px; height: 20px; background: linear-gradient(to right, #c864c8, #ff0000); border-radius: 4px; margin-right: 12px;"></div>
            <span style="color: white;">Streams moyens</span>
        </div>
        <div style="display: flex; align-items: center; margin-bottom: 12px;">
            <div style="width: 40px; height: 20px; background: linear-gradient(to right, #ff0000, #ff8c00); border-radius: 4px; margin-right: 12px;"></div>
            <span style="color: white;">Streams élevés</span>
        </div>
        <div style="display: flex; align-items: center; margin-bottom: 12px;">
            <div style="width: 40px; height: 20px; background: linear-gradient(to right, #ff8c00, #ffff1e); border-radius: 4px; margin-right: 12px;"></div>
            <span style="color: white; font-weight: bold;">⭐ Streams massifs (Top pays)</span>
        </div>
    </div>
    """, unsafe_allow_html=True)

with col_legend_right:
    st.markdown("### 🎯 Arcs de Propagation")
    st.markdown("""
    <div style="background: rgba(255,255,255,0.05); padding: 20px; border-radius: 10px; border: 1px solid rgba(255,255,255,0.1);">
        <div style="margin-bottom: 15px; padding: 12px; background: rgba(255,215,0,0.15); border-radius: 8px; border-left: 4px solid #ffd700;">
            <div style="color: #ffd700; font-weight: bold; margin-bottom: 5px;">🌟 Point de départ</div>
            <div style="color: rgba(255,255,255,0.9); font-size: 14px;">Le pays avec le PLUS de streams</div>
        </div>
        <div style="display: flex; align-items: center; margin-bottom: 10px;">
            <div style="width: 40px; height: 3px; background: #ffff00; border-radius: 2px; margin-right: 12px;"></div>
            <span style="color: white;">Connexion très forte</span>
        </div>
        <div style="display: flex; align-items: center; margin-bottom: 10px;">
            <div style="width: 40px; height: 3px; background: #ffd700; border-radius: 2px; margin-right: 12px;"></div>
            <span style="color: white;">Connexion forte</span>
        </div>
        <div style="display: flex; align-items: center; margin-bottom: 10px;">
            <div style="width: 40px; height: 3px; background: #ff8c00; border-radius: 2px; margin-right: 12px;"></div>
            <span style="color: white;">Connexion moyenne</span>
        </div>
        <div style="display: flex; align-items: center; margin-bottom: 10px;">
            <div style="width: 40px; height: 3px; background: #ff4500; border-radius: 2px; margin-right: 12px;"></div>
            <span style="color: white;">Connexion faible</span>
        </div>
        <div style="display: flex; align-items: center;">
            <div style="width: 40px; height: 3px; background: #0000ff; border-radius: 2px; margin-right: 12px;"></div>
            <span style="color: white;">Connexion minimale</span>
        </div>
    </div>
    """, unsafe_allow_html=True)

st.markdown("---")

# ==========================================
# STATISTIQUES
# ==========================================

st.markdown("---")
col1, col2, col3, col4 = st.columns(4)

with col1:
    st.markdown(f"""
    <div class="metric-card">
        <h3>🌍 Pays couverts</h3>
        <h2>{len(df_globe)}</h2>
    </div>
    """, unsafe_allow_html=True)

with col2:
    st.markdown(f"""
    <div class="metric-card">
        <h3>📊 Streams totaux</h3>
        <h2>{df_globe['total_streams'].sum():,.0f}</h2>
    </div>
    """, unsafe_allow_html=True)

with col3:
    top_country = df_globe.loc[df_globe['total_streams'].idxmax()]
    st.markdown(f"""
    <div class="metric-card">
        <h3>🏆 Top pays</h3>
        <h2>{top_country['country_name']}</h2>
    </div>
    """, unsafe_allow_html=True)

with col4:
    avg_weeks = df_globe['weeks_in_chart'].mean()
    st.markdown(f"""
    <div class="metric-card">
        <h3>📅 Semaines moy.</h3>
        <h2>{avg_weeks:.1f}</h2>
    </div>
    """, unsafe_allow_html=True)

# ==========================================
# TABLEAU DES PAYS
# ==========================================

st.markdown("---")
st.subheader("📋 Détails par Pays")

df_display = df_globe[[
    'country_name',
    'total_streams',
    'weeks_in_chart',
    'best_rank',
    'first_appearance',
    'last_appearance'
]].copy()

df_display.columns = [
    'Pays',
    'Streams',
    'Semaines',
    'Meilleur Rang',
    'Première App.',
    'Dernière App.'
]

df_display = df_display.sort_values('Streams', ascending=False).reset_index(drop=True)
df_display.index = df_display.index + 1

# Convertir les types int64 en int pour éviter les erreurs de sérialisation JSON
df_display['Streams'] = df_display['Streams'].astype(int)
df_display['Semaines'] = df_display['Semaines'].astype(int)
df_display['Meilleur Rang'] = df_display['Meilleur Rang'].astype(int)

st.dataframe(
    df_display,
    width='stretch',
    height=600
)

# ==========================================
# GRAPHIQUE TEMPOREL (OPTIONNEL)
# ==========================================

st.markdown("---")
st.subheader("📈 Timeline de Propagation")

df_timeline = get_track_timeline(selected_track_id)

if not df_timeline.empty:
    # Grouper par date et compter les pays
    df_timeline_agg = df_timeline.groupby('chart_date').agg({
        'country_name': 'count',
        'daily_streams': 'sum'
    }).reset_index()
    df_timeline_agg.columns = ['Date', 'Pays Actifs', 'Streams Journaliers']

    # Créer un graphique de propagation dans le temps
    fig_timeline = go.Figure()

    fig_timeline.add_trace(go.Scatter(
        x=df_timeline_agg['Date'],
        y=df_timeline_agg['Pays Actifs'],
        mode='lines+markers',
        name='Pays Actifs',
        line=dict(color='#1f77b4', width=3),
        marker=dict(size=8, color='#1f77b4'),
        fill='tozeroy',
        fillcolor='rgba(31,119,180,0.2)'
    ))

    fig_timeline.update_layout(
        title="Nombre de pays avec le titre en chart au fil du temps",
        xaxis_title="Date",
        yaxis_title="Nombre de pays",
        hovermode='x unified',
        plot_bgcolor='rgba(0,0,0,0)',
        paper_bgcolor='rgba(0,0,0,0)',
        font=dict(color='white'),
        height=400,
        margin=dict(l=0, r=0, t=40, b=0)
    )

    fig_timeline.update_xaxes(showgrid=True, gridwidth=1, gridcolor='rgba(102,102,102,0.2)')
    fig_timeline.update_yaxes(showgrid=True, gridwidth=1, gridcolor='rgba(102,102,102,0.2)')

    st.plotly_chart(fig_timeline, width='stretch')
else:
    st.info("Pas de données temporelles disponibles.")

# ==========================================
# GRAPHIQUE DISTRIBUTION GÉOGRAPHIQUE
# ==========================================

st.markdown("---")
st.subheader("🎯 Top 20 Pays")

top_20 = df_globe.nlargest(20, 'total_streams')[['country_name', 'total_streams']].copy()

fig_bar = px.bar(
    top_20,
    x='total_streams',
    y='country_name',
    orientation='h',
    labels={'country_name': 'Pays', 'total_streams': 'Streams'},
    color='total_streams',
    color_continuous_scale='Viridis'
)

fig_bar.update_layout(
    plot_bgcolor='rgba(0,0,0,0)',
    paper_bgcolor='rgba(0,0,0,0)',
    font=dict(color='white'),
    yaxis=dict(categoryorder='total ascending', title=''),
    xaxis=dict(showgrid=True, gridwidth=1, gridcolor='rgba(102,102,102,0.2)', title='Streams'),
    height=500,
    margin=dict(l=0, r=0, t=40, b=0),
    showlegend=False
)

fig_bar.update_traces(
    texttemplate='%{x:,.0f}',
    textposition='outside',
    marker_line_width=0
)

st.plotly_chart(fig_bar, width='stretch')
