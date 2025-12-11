import mysql.connector
import pandas as pd
import numpy as np  # ← IMPORTANT

from mysql.connector import Error
from src.utils.config import get_db_connection


def run_query(sql, params=None):
    conn = None
    try:
        conn = get_db_connection()

        # Convertit numpy.int64 → int natif
        if params is not None:
            params = tuple(
                int(p) if isinstance(p, (np.integer,)) else p
                for p in params
            )

        df = pd.read_sql(sql, conn, params=params)
        return df

    except Error as e:
        print(f"❌ Erreur SQL : {e}")
        return pd.DataFrame()

    finally:
        if conn:
            conn.close()
