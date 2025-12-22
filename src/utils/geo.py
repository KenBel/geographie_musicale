from __future__ import annotations

from dataclasses import dataclass

import pycountry


@dataclass(frozen=True)
class LatLon:
    lat: float
    lon: float


# Source: centroids approximatifs (capitals / centroid pays). Objectif: visualisation.
# NB: Ce mapping peut être enrichi à la demande.
ISO2_TO_LATLON: dict[str, LatLon] = {
    # Europe
    "FR": LatLon(46.2276, 2.2137),
    "GB": LatLon(55.3781, -3.4360),
    "UK": LatLon(55.3781, -3.4360),  # alias
    "DE": LatLon(51.1657, 10.4515),
    "ES": LatLon(40.4637, -3.7492),
    "IT": LatLon(41.8719, 12.5674),
    "NL": LatLon(52.1326, 5.2913),
    "BE": LatLon(50.5039, 4.4699),
    "CH": LatLon(46.8182, 8.2275),
    "AT": LatLon(47.5162, 14.5501),
    "PT": LatLon(39.3999, -8.2245),
    "SE": LatLon(60.1282, 18.6435),
    "NO": LatLon(60.4720, 8.4689),
    "DK": LatLon(56.2639, 9.5018),
    "FI": LatLon(61.9241, 25.7482),
    "IE": LatLon(53.4129, -8.2439),
    "PL": LatLon(51.9194, 19.1451),
    "CZ": LatLon(49.8175, 15.4730),
    "SK": LatLon(48.6690, 19.6990),
    "HU": LatLon(47.1625, 19.5033),
    "GR": LatLon(39.0742, 21.8243),
    "RO": LatLon(45.9432, 24.9668),
    "UA": LatLon(48.3794, 31.1656),
    "RU": LatLon(61.5240, 105.3188),
    "SI": LatLon(46.1512, 14.9955),
    "EE": LatLon(58.5953, 25.0136),
    "LT": LatLon(55.1694, 23.8813),
    "LU": LatLon(49.8153, 6.1296),

    # Americas
    "US": LatLon(37.0902, -95.7129),
    "CA": LatLon(56.1304, -106.3468),
    "MX": LatLon(23.6345, -102.5528),
    "BR": LatLon(-14.2350, -51.9253),
    "AR": LatLon(-38.4161, -63.6167),
    "CL": LatLon(-35.6751, -71.5430),
    "CO": LatLon(4.5709, -74.2973),
    "PE": LatLon(-9.19, -75.0152),
    "EC": LatLon(-1.8312, -78.1834),

    # Asia / Oceania
    "JP": LatLon(36.2048, 138.2529),
    "CN": LatLon(35.8617, 104.1954),
    "IN": LatLon(20.5937, 78.9629),
    "KR": LatLon(35.9078, 127.7669),
    "VN": LatLon(14.0583, 108.2772),
    "TH": LatLon(15.87, 100.9925),
    "MY": LatLon(4.2105, 101.6964),
    "SG": LatLon(1.3521, 103.8198),
    "PH": LatLon(12.8797, 121.7740),
    "ID": LatLon(-0.7893, 113.9213),
    "TW": LatLon(23.6978, 120.9605),
    "HK": LatLon(22.3193, 114.1694),
    "AU": LatLon(-25.2744, 133.7751),
    "NZ": LatLon(-40.9006, 174.8860),

    # Middle East / Africa
    "TR": LatLon(38.9637, 35.2433),
    "AE": LatLon(23.4241, 53.8478),
    "SA": LatLon(23.8859, 45.0792),
    "IL": LatLon(31.0461, 34.8516),
    "EG": LatLon(26.8206, 30.8025),
    "ZA": LatLon(-30.5595, 22.9375),
    "KE": LatLon(-0.0236, 37.9062),
    "NG": LatLon(9.0820, 8.6753),
}


def normalize_iso2(code: str | None) -> str | None:
    if not code:
        return None
    c = str(code).strip().upper()
    # Apple Music data sometimes contains UK
    if c == "UK":
        return "GB"
    return c


def iso2_to_latlon(code: str | None) -> LatLon | None:
    c = normalize_iso2(code)
    if not c:
        return None

    if c in ISO2_TO_LATLON:
        return ISO2_TO_LATLON[c]

    # fallback: try pycountry alias if possible (e.g. UK->GB handled above)
    try:
        # if code is invalid, this returns None
        if pycountry.countries.get(alpha_2=c) is None:
            return None
    except Exception:
        return None

    return None

