import numpy as np
import pandas as pd

from src.utils.config import get_db_connection


def run_query(sql, params=None):
    conn = None
    try:
        conn = get_db_connection()

        if params is not None:
            params = tuple(
                int(p) if isinstance(p, (np.integer,)) else p
                for p in params
            )
            sql = sql.replace('%s', '?')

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
