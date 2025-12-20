import plotly.express as px
import pycountry
import streamlit as st

from src.queries.common import format_int, to_date_params
from src.ui.layout import kpi, render_global_filters, render_sidebar, setup_app
from src.utils.db import make_in_clause, run_query

# ---------------------------------------------------------
# CONFIG PAGE
# ---------------------------------------------------------
setup_app(page_title="Analyse • Titre", page_icon="📈")
render_sidebar()
filters = render_global_filters(default_all_countries=True)

st.title("📈 Analyse d’un titre")
st.caption("Mesurer la dynamique d’un hit: streams, rang, couverture pays et diffusion.")


def iso2_to_iso3(code: str):
    try:
        return pycountry.countries.get(alpha_2=str(code).upper()).alpha_3
    except Exception:
        return None


@st.cache_data(ttl=3600)
def get_tracks():
    return run_query(
        """
        SELECT dt.track_id,
               dt.title,
               da.artist_name
        FROM dim_track dt
        JOIN dim_artist da ON da.artist_id = dt.artist_id
        ORDER BY dt.title
        """
    )


tracks = get_tracks()
if tracks.empty:
    st.error("Aucun titre disponible dans la base.")
    st.stop()

tracks = tracks.copy()
tracks["label"] = tracks["title"] + " — " + tracks["artist_name"]

track_label = st.selectbox("Titre", tracks["label"].tolist())
track_id = int(tracks.loc[tracks["label"] == track_label, "track_id"].iloc[0])
track_name = track_label

d = to_date_params(filters.date_range)
clause, in_params = make_in_clause(filters.countries)


@st.cache_data(ttl=3600)
def get_track_rows(track_id: int, date_range, country_ids: list[int]):
    d = to_date_params(date_range)
    clause, in_params = make_in_clause(country_ids)
    sql = f"""
        SELECT dc.country_id,
               dc.country_name,
               dc.country_code,
               fc.chart_date,
               fc.streams,
               fc.chart_rank
        FROM fact_chart fc
        JOIN dim_country dc ON dc.country_id = fc.country_id
        WHERE fc.track_id = ?
          AND date(fc.chart_date) BETWEEN date(?) AND date(?)
          AND fc.country_id IN {clause}
        ORDER BY fc.chart_date
    """
    params = (int(track_id), d.start, d.end, *in_params)
    return run_query(sql, params=params)


df = get_track_rows(track_id, filters.date_range, filters.countries)
if df.empty:
    st.warning("Aucune donnée trouvée pour ce titre sur cette période / sélection.")
    st.stop()

# ---------------------------------------------------------
# KPI
# ---------------------------------------------------------

kpi_df = run_query(
    f"""
    SELECT
      SUM(fc.streams) AS total_streams,
      COUNT(DISTINCT fc.country_id) AS nb_countries,
      COUNT(DISTINCT date(fc.chart_date)) AS nb_dates,
      MIN(fc.chart_rank) AS best_rank,
      MIN(date(fc.chart_date)) AS first_day,
      MAX(date(fc.chart_date)) AS last_day
    FROM fact_chart fc
    WHERE fc.track_id = ?
      AND date(fc.chart_date) BETWEEN date(?) AND date(?)
      AND fc.country_id IN {clause}
    """,
    params=(int(track_id), d.start, d.end, *in_params),
)

if not kpi_df.empty:
    r = kpi_df.iloc[0]
    c1, c2, c3, c4 = st.columns(4)
    with c1:
        kpi("Streams estimés", format_int(r['total_streams'] or 0))
    with c2:
        kpi("Pays touchés", format_int(r['nb_countries'] or 0))
    with c3:
        kpi("Jours chartés", format_int(r['nb_dates'] or 0))
    with c4:
        kpi("Meilleur rang", "—" if r["best_rank"] is None else str(int(r["best_rank"])))

st.divider()

# ---------------------------------------------------------
# 1) Streams dans le temps
# ---------------------------------------------------------
st.subheader("📊 Streams dans le temps")
st.caption("Somme de streams (tous pays confondus) par date.")

df_streams = df.groupby("chart_date", as_index=False)["streams"].sum()
fig_streams = px.area(df_streams, x="chart_date", y="streams", template="plotly_dark")
fig_streams.update_layout(margin=dict(l=10, r=10, t=10, b=10), height=340)
fig_streams.update_xaxes(title="Date")
fig_streams.update_yaxes(title="Streams estimés")
st.plotly_chart(fig_streams, width='stretch')

# ---------------------------------------------------------
# 2) Rang dans le temps
# ---------------------------------------------------------
st.subheader("📉 Rang dans le temps")
st.caption("Meilleur rang (1 = meilleur). L'axe est inversé.")

df_rank = df.groupby("chart_date", as_index=False)["chart_rank"].min()
fig_rank = px.line(df_rank, x="chart_date", y="chart_rank", template="plotly_dark")
fig_rank.update_yaxes(autorange="reversed")
fig_rank.update_layout(margin=dict(l=10, r=10, t=10, b=10), height=340)
fig_rank.update_xaxes(title="Date")
fig_rank.update_yaxes(title="Rang")
st.plotly_chart(fig_rank, width='stretch')

st.divider()

# ---------------------------------------------------------
# 3) Carte (agrégation par pays)
# ---------------------------------------------------------
st.subheader("🗺️ Diffusion géographique")
st.caption("Streams cumulés par pays sur la période.")

df_map = df.groupby(["country_code", "country_name"], as_index=False)["streams"].sum()
df_map["iso_alpha"] = df_map["country_code"].apply(iso2_to_iso3)
missing = df_map[df_map["iso_alpha"].isna()]

if not missing.empty:
    with st.expander("Codes pays non reconnus (non affichés sur la carte)"):
        st.dataframe(missing[["country_code", "country_name"]], width='stretch')

df_map = df_map.dropna(subset=["iso_alpha"])

col_a, col_b = st.columns([1.3, 1])
with col_a:
    if df_map.empty:
        st.warning("Aucun pays valide pour afficher la carte.")
    else:
        fig_map = px.choropleth(
            df_map,
            locations="iso_alpha",
            color="streams",
            hover_name="country_name",
            color_continuous_scale="Viridis",
            template="plotly_dark",
        )
        fig_map.update_layout(margin=dict(l=10, r=10, t=10, b=10), height=520)
        st.plotly_chart(fig_map, width='stretch')

with col_b:
    st.subheader("Top pays")
    top_c = (
        df.groupby(["country_name"], as_index=False)["streams"].sum().sort_values("streams", ascending=False).head(15)
    )
    st.dataframe(top_c, width='stretch', height=520)
