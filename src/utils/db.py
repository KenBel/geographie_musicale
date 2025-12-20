import numpy as np
import pandas as pd

from src.utils.config import get_db_connection


def _normalize_params(params):
    if params is None:
        return None
    return tuple(int(p) if isinstance(p, (np.integer,)) else p for p in params)


def run_query(sql, params=None):
    conn = None
    try:
        conn = get_db_connection()

        params = _normalize_params(params)

        df = pd.read_sql(sql, conn, params=params)
        return df

    except Exception as e:
        print(f"❌ Erreur SQL : {e}")
        print(f"   Requête : {sql}")
        if params:
            print(f"   Paramètres : {params}")
        return pd.DataFrame()

    finally:
        if conn:
            conn.close()


def make_in_clause(values: list[int]) -> tuple[str, tuple]:
    """Build a safe SQL IN clause for sqlite.

    Returns (clause_sql, params).

    Example:
        clause, params = make_in_clause([1,2,3])
        sql = f"... WHERE country_id IN {clause}"
        run_query(sql, params)

    If values is empty, returns ("(NULL)", ()) so the predicate matches nothing.
    """

    if not values:
        return "(NULL)", ()

    placeholders = ",".join(["?"] * len(values))
    return f"({placeholders})", tuple(int(v) for v in values)
