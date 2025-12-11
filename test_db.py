from src.utils.db import run_query

if __name__ == "__main__":
    df = run_query("SELECT COUNT(*) AS nb_tracks FROM dim_track;")
    print(df)
