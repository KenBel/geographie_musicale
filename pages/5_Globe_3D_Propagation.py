import pycountry
import streamlit as st

from my_component import globe_component
from src.ui.layout import hero, kpi, render_global_filters, render_sidebar, setup_app
from src.utils.config import GEO_COUNTRIES_GEOJSON_PATH
from src.utils.db import make_in_clause, run_query
from src.utils.geojson_centroids import load_country_centroids

# ---------------------------------------------------------
# STORY LITE
# - Goal: keep client smooth even for huge tracks.
# - Strategy: cap payload (countries, arcs, frames) and pre-aggregate server-side.
# ---------------------------------------------------------


def _iso2_to_iso3(code: str | None) -> str | None:
    if not code:
        return None
    c = str(code).strip().upper()
    if c == "UK":
        c = "GB"
    try:
        country = pycountry.countries.get(alpha_2=c)
        return country.alpha_3 if country else None
    except Exception:
        return None


def _clean_code(code: str | None) -> str | None:
    if code is None:
        return None
    c = str(code).strip().upper()
    if not c or c in {"NAN", "NONE", "NULL"}:
        return None
    if c == "UK":
        return "GB"
    return c


# ---------------------------------------------------------
# CONFIG PAGE
# ---------------------------------------------------------
setup_app(page_title="Explorer • Globe 3D", page_icon="🌐")
render_sidebar()
filters = render_global_filters(default_all_countries=True)

hero(
    "Globe 3D • Story (Lite)",
    "Une version ultra-fluide: on limite le nombre de pays, d'arcs et de jours envoyés au navigateur.",
)

# ---------------------------------------------------------
# DATA ACCESS (SQL)
# ---------------------------------------------------------


@st.cache_data(ttl=3600)
def get_all_tracks():
    # Only tracks that exist in fact_chart, to avoid empty selections.
    return run_query(
        """
        SELECT dt.track_id,
               dt.title,
               da.artist_name
        FROM fact_chart fc
        JOIN dim_track dt  ON dt.track_id = fc.track_id
        JOIN dim_artist da ON da.artist_id = dt.artist_id
        GROUP BY dt.track_id, dt.title, da.artist_id, da.artist_name
        ORDER BY dt.title
        """
    )


@st.cache_data(ttl=3600)
def get_country_coords():
    return load_country_centroids(GEO_COUNTRIES_GEOJSON_PATH)


@st.cache_data(ttl=600)
def get_track_info(track_id: int):
    return run_query(
        """
        SELECT dt.title,
               da.artist_name,
               da.origin_country_code
        FROM dim_track dt
        JOIN dim_artist da ON da.artist_id = dt.artist_id
        WHERE dt.track_id = ?
        """,
        params=(int(track_id),),
    )


@st.cache_data(ttl=600)
def get_track_top_countries(track_id: int, date_range, country_ids: list[int], limit: int):
    """Find top countries by total streams for this track within the filter range.

    We use this to cap payload and keep client smooth.
    """
    clause, in_params = make_in_clause(country_ids)
    sql = f"""
        SELECT fc.country_id,
               dc.country_code,
               dc.country_name,
               SUM(fc.streams) AS total_streams
        FROM fact_chart fc
        JOIN dim_country dc ON dc.country_id = fc.country_id
        WHERE fc.track_id = ?
          AND date(fc.chart_date) BETWEEN date(?) AND date(?)
          AND fc.country_id IN {clause}
        GROUP BY fc.country_id, dc.country_code, dc.country_name
        ORDER BY total_streams DESC
        LIMIT ?
    """
    params = (int(track_id), str(date_range[0]), str(date_range[1]), *in_params, int(limit))
    return run_query(sql, params=params)


@st.cache_data(ttl=600)
def get_track_timeline_lite(track_id: int, date_range, country_ids: list[int]):
    """Daily timeline for the track, aggregated by day+country.

    This is the heaviest query. We keep it strict on:
    - only selected countries (already capped to top countries)
    - only selected date range
    """
    clause, in_params = make_in_clause(country_ids)
    sql = f"""
        SELECT date(fc.chart_date) AS chart_date,
               dc.country_code,
               SUM(fc.streams) AS streams
        FROM fact_chart fc
        JOIN dim_country dc ON dc.country_id = fc.country_id
        WHERE fc.track_id = ?
          AND date(fc.chart_date) BETWEEN date(?) AND date(?)
          AND fc.country_id IN {clause}
        GROUP BY date(fc.chart_date), dc.country_id, dc.country_code
        ORDER BY date(fc.chart_date)
    """
    params = (int(track_id), str(date_range[0]), str(date_range[1]), *in_params)
    return run_query(sql, params=params)


# ---------------------------------------------------------
# SIDEBAR (simple)
# ---------------------------------------------------------
st.sidebar.markdown("---")
st.sidebar.header("🌐 Story Lite")

tracks = get_all_tracks()
if tracks.empty:
    st.error("Aucun titre disponible dans la base.")
    st.stop()

tracks = tracks.drop_duplicates(subset=["track_id"]).copy()
tracks["label"] = tracks["title"] + " — " + tracks["artist_name"]
tracks = tracks.drop_duplicates(subset=["label"]).reset_index(drop=True)

selected_label = st.sidebar.selectbox("Titre", tracks["label"].tolist())
selected_track_id = int(tracks.loc[tracks["label"] == selected_label, "track_id"].iloc[0])

autoplay = st.sidebar.toggle("Lecture automatique", value=True)

# Hard caps (keep these low for fluidity)
MAX_COUNTRIES = int(st.sidebar.slider("Pays max", min_value=20, max_value=120, value=60, step=10))
MAX_ARCS_PER_DAY = int(st.sidebar.slider("Arcs/jour max", min_value=10, max_value=80, value=35, step=5))
MAX_FRAMES = int(st.sidebar.slider("Jours max (frames)", min_value=60, max_value=400, value=200, step=20))

# ---------------------------------------------------------
# MAIN: Build lite payload
# ---------------------------------------------------------
coords = get_country_coords()

info_df = get_track_info(selected_track_id)
track_info = info_df.iloc[0] if not info_df.empty else None

# 1) Choose top countries (payload cap)
top_countries = get_track_top_countries(
    selected_track_id,
    filters.date_range,
    filters.countries,
    limit=MAX_COUNTRIES,
)
if top_countries.empty:
    st.warning("Aucune donnée sur cette période / sélection.")
    st.stop()

# compute origin
origin_code = None
if track_info is not None:
    origin_code = _clean_code(track_info.get("origin_country_code"))

# fallback: the top country
if not origin_code:
    origin_code = _clean_code(str(top_countries.iloc[0]["country_code"]))


def _coords_for(code: str | None):
    c = _clean_code(code)
    if not c:
        return None

    ll = coords.get(c)
    if ll is None:
        iso3 = _iso2_to_iso3(c)
        if iso3:
            ll = coords.get(iso3)

    if ll is None:
        return None

    return {"lat": float(ll.lat), "lon": float(ll.lon)}


origin = _coords_for(origin_code)
if origin is None:
    st.warning("Impossible de déterminer une origine avec coordonnées (centroids).")
    st.stop()

# 2) Build country_data for globe coloring (limited)
country_data = []
for _, r in top_countries.iterrows():
    iso2 = _clean_code(r["country_code"])
    if not iso2:
        continue
    payload = {
        "countryCode": iso2,
        "streams": int(r["total_streams"] or 0),
        "countryName": r["country_name"],
    }
    iso3 = _iso2_to_iso3(iso2)
    if iso3:
        payload["iso3"] = iso3
    if iso2 == "GB":
        payload["alias"] = "UK"
    country_data.append(payload)

# 3) Timeline only for selected (top) countries
country_ids_lite = top_countries["country_id"].astype(int).tolist()
tl = get_track_timeline_lite(selected_track_id, filters.date_range, country_ids_lite)
if tl.empty:
    st.warning("Pas assez de données temporelles pour l'histoire.")
    st.stop()

# 4) Downsample frames if needed
# Keep the *dense* daily granularity, but cap number of days by sampling.
# This avoids sending 1000+ frames for long date ranges.
unique_days = tl["chart_date"].dropna().unique().tolist()
unique_days = sorted(unique_days)
if len(unique_days) > MAX_FRAMES:
    step = max(1, int(len(unique_days) / MAX_FRAMES))
    keep_days = set(unique_days[::step])
    tl = tl[tl["chart_date"].isin(keep_days)].copy()

# 5) Build frames: arcs per day + compact streams delta (for cumulative country coloring)
frames = []
streams_max = float(tl["streams"].max()) if tl["streams"].notna().any() else 1.0
palette = ["#38bdf8", "#22c55e", "#fbbf24", "#f97316", "#ef4444"]

# Keep a mapping ISO2 -> cumulative streams on the Python side ONLY for computing a safe max.
# Client will do the actual accumulation.
cumul_max = 0
cumul_map: dict[str, int] = {}

for frame_idx, (d, g) in enumerate(tl.groupby("chart_date", sort=True)):
    g = g.sort_values("streams", ascending=False)

    # delta map for this day (ISO2 -> streams)
    delta: dict[str, int] = {}
    for _, r in g.iterrows():
        code = _clean_code(r["country_code"])
        if not code:
            continue
        v = int(r["streams"] or 0)
        if v <= 0:
            continue
        delta[code] = delta.get(code, 0) + v

    # update cumulative max (for stable scaling)
    for code, v in delta.items():
        cumul_map[code] = cumul_map.get(code, 0) + v
        if cumul_map[code] > cumul_max:
            cumul_max = cumul_map[code]

    # arcs: only top N destinations per day
    arcs_day = []
    for i, (_, r) in enumerate(g.head(MAX_ARCS_PER_DAY).iterrows()):
        code = _clean_code(r["country_code"])
        if not code or code == origin_code:
            continue
        dest = _coords_for(code)
        if dest is None:
            continue

        streams_val = float(r["streams"] or 0)
        ratio = (streams_val / streams_max) if streams_max else 0.0
        raw_idx = max(0.0, min(float(len(palette) - 1), ratio * float(len(palette) - 1)))
        color_idx = int(raw_idx)

        dist = ((origin["lat"] - dest["lat"]) ** 2 + (origin["lon"] - dest["lon"]) ** 2) ** 0.5
        arc_alt = float(min(0.25, dist / 220))

        arcs_day.append(
            {
                "order": i + 1,
                "t": int(frame_idx),
                "startLat": float(origin["lat"]),
                "startLng": float(origin["lon"]),
                "endLat": float(dest["lat"]),
                "endLng": float(dest["lon"]),
                "arcAlt": arc_alt,
                "color": palette[color_idx],
            }
        )

    frames.append({"date": str(d), "arcs": arcs_day, "delta": delta})

# ---------------------------------------------------------
# MAIN: Render
# ---------------------------------------------------------

# Small KPIs only (no extra tabs)
col1, col2, col3, col4 = st.columns(4)
with col1:
    kpi("Pays (cappés)", f"{len(country_ids_lite):,}".replace(",", " "))
with col2:
    kpi("Jours", f"{len(frames):,}".replace(",", " "))
with col3:
    kpi("Arcs/jour", str(int(MAX_ARCS_PER_DAY)))
with col4:
    kpi("Origine", str(origin_code or "—"))

st.divider()

# The React component is the heavy part: keep config minimal
max_total = max([c.get("streams", 0) for c in country_data] + [1])

# Keep the payload small: use per-frame deltas for cumulative coloring.
# React will accumulate these deltas and recolor polygons smoothly.
globe_config = {
    "pointSize": 3,
    "globeColor": "#071a3a",
    "showAtmosphere": True,
    "atmosphereColor": "#FFFFFF",
    "atmosphereAltitude": 0.1,
    "polygonColor": "rgba(255,255,255,0.55)",
    "autoRotate": True,
    "autoRotateSpeed": 0.35,
    "fadeEnabled": True,
    "fadeWindow": 18,
    # max for cumulative choropleth scaling
    "storyMaxStreams": int(max(1, cumul_max)),
    # perf knobs for React
    "perfMode": True,
    "maxArcs": int(MAX_ARCS_PER_DAY) * 2,
    "storyColorThrottle": 2,
}

globe_component(
    title=f"🎵 {selected_label}",
    description="Story Lite (fluide)",
    # hide heavy client controls for lite mode
    show_controls=False,
    arcs=[],
    frames=frames,
    autoplay=autoplay,
    cumulative=True,
    initial_frame=0,
    country_data=country_data,
    globe_config=globe_config,
    colors=["#38bdf8"],
    simulate_music=False,
    music_speed=250,
    speed_multiplier=2.0,
    key="music_globe_story_lite",
    height=820,
    debug=False,
)
