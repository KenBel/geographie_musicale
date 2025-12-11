import plotly.express as px
import pycountry
import streamlit as st

from src.utils.db import run_query

st.title("📈 Viralité & Hits")

# ---------------------------------------------------------
# 1. Sélection du titre (track)
# ---------------------------------------------------------
@st.cache_data(ttl=3600)
def get_tracks():
    return run_query("SELECT track_id, title FROM dim_track ORDER BY title ASC")

tracks = get_tracks()

track_selected = st.selectbox(
    "🎵 Sélectionnez un titre :",
    tracks["title"].tolist()
)

track_id = int(tracks.loc[tracks["title"] == track_selected, "track_id"].values[0])
track_name = track_selected

st.write(f"Vous analysez : **{track_name}**")

# ---------------------------------------------------------
# 2. Données principales du titre (toutes dates, tous pays)
# ---------------------------------------------------------
@st.cache_data(ttl=3600)
def get_track_data(track_id):
    return run_query("""
               SELECT fc.country_id,
                      dc.country_name,
                      dc.country_code,
                      fc.chart_date,
                      fc.streams,
                      fc.chart_rank
               FROM fact_chart fc
                        INNER JOIN dim_country dc ON dc.country_id = fc.country_id
               WHERE fc.track_id = %s
               ORDER BY fc.chart_date ASC
               """, params=(track_id,))

df = get_track_data(track_id)

if df.empty:
    st.error("Aucune donnée trouvée pour ce titre.")
    st.stop()

# ---------------------------------------------------------
# 3. Graphique – Évolution des streams
# ---------------------------------------------------------
st.subheader("📊 Évolution des streams dans le temps")

fig_streams = px.line(
    df,
    x="chart_date",
    y="streams",
    title=f"Évolution des streams — {track_name}",
    labels={"chart_date": "Date", "streams": "Streams"}
)
st.plotly_chart(fig_streams, width='stretch')

# ---------------------------------------------------------
# 4. Graphique – Classement dans les charts
# ---------------------------------------------------------
st.subheader("📉 Classement dans les charts")

fig_rank = px.line(
    df,
    x="chart_date",
    y="chart_rank",
    title=f"Classement dans les charts — {track_name}",
)
fig_rank.update_yaxes(autorange="reversed")  # 1 = meilleur classement
st.plotly_chart(fig_rank, width='stretch')

# ---------------------------------------------------------
# 5. Carte : diffusion géographique
# ---------------------------------------------------------
st.subheader("🌍 Diffusion géographique du hit")


# Fonction robuste pour convertir ISO2 → ISO3
def iso2_to_iso3(code):
    try:
        return pycountry.countries.get(alpha_2=code.upper()).alpha_3
    except:
        return None


# Conversion automatique
df["iso_alpha"] = df["country_code"].apply(iso2_to_iso3)

# Debug : pays non reconnus
missing = df[df["iso_alpha"].isna()]

if not missing.empty:
    st.warning("⚠ Certains codes pays sont inconnus et ne seront pas affichés :")
    st.dataframe(missing[["country_code", "country_name"]])

# On garde seulement les pays valides
df_map = df.dropna(subset=["iso_alpha"])

# Si aucun pays valide → message
if df_map.empty:
    st.error("❌ Aucun pays valide trouvé pour tracer la carte.")
else:
    fig_map = px.choropleth(
        df_map,
        locations="iso_alpha",
        color="streams",
        hover_name="country_name",
        color_continuous_scale="Viridis",
        title=f"Carte des streams par pays — {track_name}",
    )
    st.plotly_chart(fig_map, width='stretch')

# ---------------------------------------------------------
# 6. Animation géographique
# ---------------------------------------------------------
st.subheader("🎞 Animation : diffusion au fil du temps")

df_sorted = df.sort_values("chart_date")

fig_anim = px.choropleth(
    df_sorted,
    locations="iso_alpha",
    color="streams",
    hover_name="country_name",
    animation_frame="chart_date",
    color_continuous_scale="Plasma",
    title=f"Diffusion dans le temps — {track_name}",
)

st.plotly_chart(fig_anim, width='stretch')
