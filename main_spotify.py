from src.etl.enrich_spotify import enrich_spotify_pipeline

if __name__ == "__main__":
    enrich_spotify_pipeline(
        input_file="data/processed/unique_tracks_to_enrich.csv",
        output_file="data/processed/enriched_tracks.csv",
        cache_file="data/interim/spotify_cache.json",
        # max_tracks=200  # Active pour tester, puis supprime pour tout traiter
    )
