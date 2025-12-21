from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from typing import Iterable

from src.utils.db import make_in_clause


@dataclass(frozen=True)
class DateParams:
    start: str
    end: str


def to_date_params(date_range: tuple[date, date]) -> DateParams:
    """Convert a Streamlit date_range tuple into ISO strings for SQL params."""
    return DateParams(start=str(date_range[0]), end=str(date_range[1]))


def in_countries(country_ids: Iterable[int]) -> tuple[str, tuple]:
    """Convenience wrapper around make_in_clause for country IDs."""
    return make_in_clause(list(country_ids))


def format_int(n) -> str:
    """French-friendly integer formatting used across pages."""
    try:
        return f"{int(n):,}".replace(",", " ")
    except Exception:
        return "0"

