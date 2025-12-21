import duckdb
import numpy as np
import pandas as pd

from src.utils.config import get_db_connection


# DuckDB paramstyle uses $1, $2... via Python DB-API; pandas will map named/positional
# We normalize numpy integers to Python ints to avoid type issues.
def _normalize_params(params):
    if params is None:
        return None
    # Only convert numpy integers to Python ints, leave other types as-is
    return tuple(int(p) if isinstance(p, np.integer) else p for p in params)


def run_query(sql, params=None):
    """Execute a SQL query and return a pandas DataFrame.

    Supports SQLite-style placeholders (?) which are automatically converted to DuckDB-style ($1, $2, ...).
    """
    conn = None
    try:
        conn = get_db_connection()
        params = _normalize_params(params)

        # Convert SQLite-style placeholders (?) to DuckDB-style ($1, $2, ...)
        if params and '?' in sql:
            count = sql.count('?')
            for i in range(1, count + 1):
                sql = sql.replace('?', f'${i}', 1)

        # Use DuckDB's native execute method instead of pandas.read_sql
        # This is more reliable for parameterized queries
        if params:
            result = conn.execute(sql, params).fetchdf()
        else:
            result = conn.execute(sql).fetchdf()

        return result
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
    """Build a safe SQL IN clause for DuckDB.

    Returns (clause_sql, params).

    If values is empty, returns "(NULL)" so the predicate matches nothing.
    DuckDB uses positional placeholders `$1, $2...` when params are provided.
    Note: This will be converted by run_query if using ? syntax.
    """
    if not values:
        return "(NULL)", ()

    # Use ? placeholders - run_query will convert them to $1, $2, etc.
    placeholders = ",".join(["?"] * len(values))
    return f"({placeholders})", tuple(int(v) for v in values)
