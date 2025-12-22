from __future__ import annotations

import json
import math
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Iterable


@dataclass(frozen=True)
class LatLon:
    lat: float
    lon: float


def _iter_positions(coords: Any) -> Iterable[tuple[float, float]]:
    """Yield (lon, lat) from a GeoJSON geometry coordinates field."""
    if coords is None:
        return

    if isinstance(coords, (list, tuple)):
        # [lon, lat] base case
        if len(coords) == 2 and all(isinstance(v, (int, float)) for v in coords):
            yield float(coords[0]), float(coords[1])
            return

        # recurse
        for item in coords:
            yield from _iter_positions(item)


def _bbox_area(coords: Any) -> float:
    pts = list(_iter_positions(coords))
    if not pts:
        return 0.0
    lons = [p[0] for p in pts]
    lats = [p[1] for p in pts]
    return (max(lons) - min(lons)) * (max(lats) - min(lats))


def feature_centroid(feature: dict[str, Any]) -> LatLon | None:
    """Approx centroid: average of all vertices (works fine for our UI use-case).

    NaturalEarth polygons are large; true centroid weights by polygon area, but average-of-vertices
    is sufficient for arcs/points placement.
    """
    geom = feature.get("geometry") or {}
    coords = geom.get("coordinates")
    gtype = (geom.get("type") or "").upper()

    # For MultiPolygon, pick the largest polygon by bbox area to avoid overseas territories
    # dragging the centroid away from the main landmass.
    if gtype == "MULTIPOLYGON" and isinstance(coords, list) and coords:
        # coords: [ polygon1, polygon2, ... ]
        best = max(coords, key=_bbox_area)
        coords = best

    pts = list(_iter_positions(coords))
    if not pts:
        return None

    # Average of unit vectors to avoid issues at dateline.
    xs = ys = zs = 0.0
    for lon, lat in pts:
        lat_r = math.radians(lat)
        lon_r = math.radians(lon)
        xs += math.cos(lat_r) * math.cos(lon_r)
        ys += math.cos(lat_r) * math.sin(lon_r)
        zs += math.sin(lat_r)

    n = float(len(pts))
    xs /= n
    ys /= n
    zs /= n

    lon = math.degrees(math.atan2(ys, xs))
    hyp = math.sqrt(xs * xs + ys * ys)
    lat = math.degrees(math.atan2(zs, hyp))
    return LatLon(lat=lat, lon=lon)


def _load_overrides(default_geojson_path: Path) -> dict[str, LatLon]:
    """Load optional centroid overrides located next to the NaturalEarth geojson.

    Expected format:
    {
      "FR": {"lat": 46.2, "lon": 2.2},
      "FRA": {"lat": 46.2, "lon": 2.2}
    }
    """
    overrides_path = default_geojson_path.with_name("centroid_overrides.json")
    if not overrides_path.exists():
        return {}

    try:
        raw = json.loads(overrides_path.read_text(encoding="utf-8"))
    except Exception:
        return {}

    out: dict[str, LatLon] = {}
    if isinstance(raw, dict):
        for k, v in raw.items():
            if not k or not isinstance(v, dict):
                continue
            lat = v.get("lat")
            lon = v.get("lon")
            if isinstance(lat, (int, float)) and isinstance(lon, (int, float)):
                out[str(k).upper()] = LatLon(lat=float(lat), lon=float(lon))
    return out


def load_country_centroids(geojson_path: str | Path) -> dict[str, LatLon]:
    """Return mapping of country code -> LatLon.

    We export multiple keys per feature to maximize matching:
    - ISO_A2
    - ISO_A3
    - ADM0_A3
    """
    path = Path(geojson_path)
    with path.open("r", encoding="utf-8") as f:
        gj = json.load(f)

    out: dict[str, LatLon] = {}

    for feat in gj.get("features", []):
        props = feat.get("properties") or {}
        codes = [
            props.get("ISO_A2"),
            props.get("ISO_A3"),
            props.get("ADM0_A3"),
            props.get("BRK_A3"),
            props.get("SOV_A3"),
            props.get("ADM0_A3_IS"),
            props.get("ADM0_A3_US"),
        ]
        codes = [str(c).upper() for c in codes if c and str(c).strip() and str(c).upper() not in {"-99", "N/A"}]
        if not codes:
            continue

        c = feature_centroid(feat)
        if c is None:
            continue

        for code in codes:
            out.setdefault(code, c)

        # Helpful alias
        if "GB" in codes:
            out.setdefault("UK", c)

    # Apply overrides for problematic multi-territory countries (UI-friendly centroids)
    overrides = _load_overrides(path)
    out.update(overrides)

    # Safe fallback if overrides file is absent
    out.setdefault("FR", LatLon(lat=46.2276, lon=2.2137))
    out.setdefault("FRA", out["FR"])

    return out
