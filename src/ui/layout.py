from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime
from typing import Any, Iterable

import pandas as pd
import streamlit as st

from src.utils.db import run_query


BRAND_NAME = "VIEWMUSIC"
BRAND_TAGLINE = "Apple Music + Spotify Analytics"
LOGO_PATH = "assets/logo.png"


THEME_CSS = """
<style>
  :root {
    --vm-bg: #0b1220;
    --vm-panel: rgba(255,255,255,0.04);
    --vm-panel-border: rgba(148,163,184,0.12);
    --vm-text-dim: #94a3b8;
    --vm-accent: #7c3aed;
    --vm-accent-2: #06b6d4;
    --vm-success: #22c55e;
  }

  /* Sidebar background */
  [data-testid="stSidebar"] {
    background: linear-gradient(180deg, rgba(14,18,30,1) 0%, rgba(10,12,22,1) 100%);
    border-right: 1px solid rgba(255,255,255,0.06);
  }

  [data-testid="stSidebarContent"] { padding-top: 10px; }

  .vm-logo-wrap {
    display: flex;
    justify-content: center;
    align-items: center;
    padding: 10px 10px 6px 10px;
  }

  .vm-logo-wrap img { max-height: 110px; object-fit: contain; }

  .vm-brand { text-align: center; margin-top: -4px; margin-bottom: 8px; }
  .vm-brand h1 { font-size: 16px; margin: 0; letter-spacing: 0.6px; }
  .vm-brand p { font-size: 11px; margin: 2px 0 0 0; opacity: 0.75; }

  [data-testid="stSidebarNav"] li a { border-radius: 12px; }

  footer { visibility: hidden; }

  .vm-hero {
    text-align: left;
    padding: 1.25rem 1.25rem;
    background: radial-gradient(1200px 500px at 20% 0%, rgba(124,58,237,0.14), transparent),
                radial-gradient(1200px 500px at 70% 10%, rgba(6,182,212,0.10), transparent);
    border-radius: 18px;
    border: 1px solid var(--vm-panel-border);
    margin-bottom: 1.25rem;
  }

  .vm-hero h1 {
    font-size: 42px;
    line-height: 1.1;
    margin: 0;
    font-weight: 900;
    letter-spacing: -0.6px;
    background: linear-gradient(135deg, #a78bfa 0%, #22d3ee 45%, #60a5fa 100%);
    -webkit-background-clip: text;
    -webkit-text-fill-color: transparent;
  }

  .vm-hero p { margin: 0.35rem 0 0 0; color: var(--vm-text-dim); font-size: 15px; }

  .vm-kpi {
    background: var(--vm-panel);
    border: 1px solid var(--vm-panel-border);
    border-radius: 14px;
    padding: 1rem 1.1rem;
  }

  .vm-kpi .label { color: var(--vm-text-dim); font-size: 12px; letter-spacing: 0.5px; text-transform: uppercase; }
  .vm-kpi .value { font-size: 28px; font-weight: 850; margin-top: 0.35rem; }
  .vm-kpi .hint { color: var(--vm-text-dim); font-size: 12px; margin-top: 0.25rem; }

  .vm-chip {
    display: inline-block;
    background: rgba(34,197,94,0.10);
    color: #86efac;
    padding: 0.35rem 0.65rem;
    border-radius: 999px;
    font-size: 12px;
    font-weight: 650;
    border: 1px solid rgba(34,197,94,0.18);
  }

  .vm-section-note { color: var(--vm-text-dim); font-size: 13px; margin-top: -0.3rem; }
</style>
"""


@dataclass(frozen=True)
class GlobalFilters:
    date_min: date
    date_max: date
    date_range: tuple[date, date]
    countries: list[int]  # country_id
    country_labels: list[str]


@st.cache_data(ttl=3600)
def _get_date_bounds() -> tuple[date, date]:
    # Force ISO date strings from sqlite to avoid dtype surprises.
    df = run_query(
        "SELECT MIN(date(chart_date)) AS min_date, MAX(date(chart_date)) AS max_date FROM fact_chart"
    )
    if df.empty or df.iloc[0].isna().any():
        # fallback: today; app will show empty panels if DB empty
        today = date.today()
        return today, today

    min_raw = df.iloc[0]["min_date"]
    max_raw = df.iloc[0]["max_date"]

    def _to_date(v: Any) -> date:
        if v is None or (isinstance(v, float) and pd.isna(v)):
            return date.today()
        if isinstance(v, date) and not isinstance(v, datetime):
            return v
        if isinstance(v, datetime):
            return v.date()
        # sqlite often returns 'YYYY-MM-DD'
        s = str(v).strip()
        if not s:
            return date.today()
        try:
            return datetime.fromisoformat(s.split("T")[0]).date()
        except Exception:
            # last resort
            try:
                return pd.to_datetime(s).date()  # type: ignore[union-attr]
            except Exception:
                return date.today()

    return _to_date(min_raw), _to_date(max_raw)


@st.cache_data(ttl=3600)
def _get_countries() -> pd.DataFrame:
    return run_query(
        "SELECT country_id, country_code, country_name FROM dim_country ORDER BY country_name"
    )


def setup_app(page_title: str, page_icon: str = "🎵") -> None:
    """Call once at the top of each Streamlit entrypoint."""
    st.set_page_config(page_title=page_title, page_icon=page_icon, layout="wide")
    st.markdown(THEME_CSS, unsafe_allow_html=True)


def render_sidebar() -> None:
    with st.sidebar:
        st.markdown('<div class="vm-logo-wrap">', unsafe_allow_html=True)
        st.image(LOGO_PATH, width="stretch")
        st.markdown("</div>", unsafe_allow_html=True)
        st.markdown(
            f"""
            <div class="vm-brand">
              <h1>{BRAND_NAME}</h1>
              <p>{BRAND_TAGLINE}</p>
            </div>
            """,
            unsafe_allow_html=True,
        )
        st.divider()


def render_global_filters(*, default_all_countries: bool = True) -> GlobalFilters:
    """Global filters shown in the sidebar and shared via st.session_state.

    Contract:
    - Returns a GlobalFilters object with (date_range, selected countries).
    - Countries are returned as a list of country_id.
    """

    min_d, max_d = _get_date_bounds()
    df_countries = _get_countries()

    with st.sidebar:
        st.subheader("Filtres")

        # Streamlit slider requires min < max.
        if min_d >= max_d:
            bounds = st.date_input(
                "Période",
                value=(min_d, max_d),
                min_value=min_d,
                max_value=max_d,
            )
            # st.date_input can return a single date depending on Streamlit version.
            if isinstance(bounds, tuple) and len(bounds) == 2:
                date_range = bounds
            else:
                date_range = (min_d, max_d)
        else:
            date_range = st.slider(
                "Période",
                min_value=min_d,
                max_value=max_d,
                value=(min_d, max_d),
                format="YYYY-MM-DD",
            )

        if df_countries.empty:
            st.info("Aucun pays en base.")
            selected_ids: list[int] = []
            selected_labels: list[str] = []
        else:
            df_countries = df_countries.copy()
            df_countries["label"] = df_countries["country_name"].fillna(df_countries["country_code"])
            options = df_countries["label"].tolist()
            default = options if default_all_countries else []
            selected_labels = st.multiselect("Pays", options=options, default=default)
            if not selected_labels:
                selected_ids = []
            else:
                selected_ids = (
                    df_countries.loc[df_countries["label"].isin(selected_labels), "country_id"].astype(int).tolist()
                )

    # store minimal state for cross-page reuse
    st.session_state["vm_date_range"] = date_range
    st.session_state["vm_country_ids"] = selected_ids

    return GlobalFilters(
        date_min=min_d,
        date_max=max_d,
        date_range=date_range,
        countries=selected_ids,
        country_labels=selected_labels,
    )


def hero(title: str, subtitle: str) -> None:
    st.markdown(
        f"""
        <div class="vm-hero">
            <h1>{title}</h1>
            <p>{subtitle}</p>
        </div>
        """,
        unsafe_allow_html=True,
    )


def kpi(label: str, value: str, hint: str | None = None) -> None:
    hint_html = f'<div class="hint">{hint}</div>' if hint else ""
    st.markdown(
        f"""
        <div class="vm-kpi">
          <div class="label">{label}</div>
          <div class="value">{value}</div>
          {hint_html}
        </div>
        """,
        unsafe_allow_html=True,
    )


def chip(text: str) -> None:
    st.markdown(f'<span class="vm-chip">{text}</span>', unsafe_allow_html=True)


def sql_in_clause(values: Iterable[int]) -> str:
    """LEGACY: build an IN (...) clause via string interpolation.

    Prefer using `src.utils.db.make_in_clause()` + params instead (safer + faster to maintain).
    This is kept temporarily for backward compatibility in older pages.
    """
    values = list(values)
    if not values:
        return "(NULL)"
    return "(" + ",".join(str(int(v)) for v in values) + ")"
