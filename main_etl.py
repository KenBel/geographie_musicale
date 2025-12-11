from src.etl.clean_apple import run_cleaning_pipeline

if __name__ == "__main__":
    run_cleaning_pipeline(
        input_file="data/raw/apple_music_datal.csv",
        output_dir="data/processed/pays_csv",
        unique_tracks_file="data/processed/unique_tracks_to_enrich.csv",
    )
