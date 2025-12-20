import os
from typing import Iterable, List, Tuple, Set

import pandas as pd

from .kworb_estimator import KworbEstimator

# Liste des pays
DEFAULT_COUNTRY_CODES: List[str] = [
    "US", "UK", "JP", "DE", "AU", "CA", "FR", "IT", "KR", "MX", "RU", "TH",
    "BE", "BR", "CH", "CN", "CO", "ES", "HK", "ID", "IE", "IN", "NL", "NZ",
    "TR", "TW", "ZA", "AE", "AR", "AT", "CL", "CZ", "DK", "EC", "EE", "EG",
    "FI", "GR", "HU", "IL", "KE", "KZ", "LB", "LT", "LU", "MY", "NG", "NO",
    "PE", "PH", "PL", "PT", "RO", "SA", "SE", "SI", "SG", "SK", "UA", "VN",
]


def load_raw_apple_csv(path: str) -> pd.DataFrame:
    """
    Charge le CSV brut issu du scraping Kworb / Apple Music.
    """
    if not os.path.exists(path):
        raise FileNotFoundError(f"Fichier introuvable : {path}")

    df = pd.read_csv(path, low_memory=False)
    return df


def clean_basic_columns(df: pd.DataFrame) -> pd.DataFrame:
    """
    Nettoie les colonnes de base :
    - split 'Artist and Title' -> artist / title
    - conversion de la colonne date
    - ajout year / month / day
    """
    df = df.copy()

    # Split artiste/titre si présent
    if "Artist and Title" in df.columns:
        # séparation sur tirets divers : -, –, —
        df[["artist", "title"]] = df["Artist and Title"].str.split(
            r"\s*[-–—]\s*", n=1, expand=True
        )
    else:
        # Sécurité : si la colonne n'existe pas, on s'assure que artist/title existent
        if "artist" not in df.columns or "title" not in df.columns:
            raise ValueError(
                "Le DataFrame ne contient ni 'Artist and Title' ni (artist, title)."
            )

    # Conversion date (au format YYYYMMDD)
    df["date"] = pd.to_datetime(df["date"].astype(str), format="%Y%m%d", errors="coerce")

    # Colonnes de découpage temporel
    df["year"] = df["date"].dt.year
    df["month"] = df["date"].dt.month
    df["day"] = df["date"].dt.day

    return df


def add_basic_genre(df: pd.DataFrame) -> pd.DataFrame:
    """
    Ajoute une colonne 'genre' très simple basée sur l'artiste.
    (Pour l'instant, tout est 'other' ou 'unknown'.
    Tu pourras brancher ici ton dictionnaire ou les genres Spotify.)
    """
    df = df.copy()

    def trouver_genre(artist_str):
        if pd.isna(artist_str):
            return "unknown"
        # Ici : logique minimale, tu pourras mapper avec les genres Spotify plus tard
        return "other"

    df["genre"] = df["artist"].apply(trouver_genre)
    return df


def build_long_format(
        df: pd.DataFrame,
        country_codes: Iterable[str],
        estimator: KworbEstimator,
) -> Tuple[pd.DataFrame, Set[str]]:
    """
    Transforme le tableau wide (une ligne par track/date avec colonnes pays)
    en format long : une ligne par (date, track, pays) avec rang + streams estimés.

    Renvoie :
    - df_long : DataFrame avec colonnes (date, year, month, day, artist_title, genre,
                country_code, rank, streams)
    - unique_tracks : set des chaînes 'artist_title' (pour l'enrichissement Spotify)
    """
    rows: List[dict] = []
    unique_tracks: Set[str] = set()

    # On ne garde que les colonnes pays réellement présentes dans le CSV
    cols_pays_existants = [c for c in country_codes if c in df.columns]
    if not cols_pays_existants:
        raise ValueError("Aucune colonne pays (US, FR, etc.) trouvée dans le CSV.")

    for idx, row in df.iterrows():
        # Clé unique pour Spotify
        if "Artist and Title" in row:
            key = row["Artist and Title"]
        else:
            key = f"{row['artist']} - {row['title']}"

        unique_tracks.add(key)

        for country in cols_pays_existants:
            rank_val = row[country]

            # Si une position existe (non NaN, non vide)
            if pd.notna(rank_val) and str(rank_val).strip() != "":
                estimated_streams = estimator.get_estimated_streams(country, rank_val)
                if estimated_streams <= 0:
                    continue

                entry = {
                    "date": row["date"],
                    "year": row["year"],
                    "month": row["month"],
                    "day": row["day"],
                    "artist_title": key,
                    "artist": row["artist"],
                    "title": row["title"],
                    "genre": row.get("genre", "unknown"),
                    "country_code": country,
                    "rank": int(rank_val),
                    "streams": int(estimated_streams),
                }
                rows.append(entry)

    df_long = pd.DataFrame(rows)
    return df_long, unique_tracks


def save_outputs(
        df_long: pd.DataFrame,
        unique_tracks: Set[str],
        output_dir: str,
        unique_tracks_path: str,
        save_per_country: bool = True,
        *,
        long_output_path: str | None = None,
) -> None:
    """Sauvegarde :
    - un CSV long global (toutes les lignes)
    - optionnellement un CSV par pays
    - un CSV des titres uniques pour le script Spotify

    `output_dir` est utilisé pour les CSV par pays.
    `long_output_path` contrôle l'emplacement du CSV long global.
    """
    os.makedirs(output_dir, exist_ok=True)

    # 1) CSV global long
    if long_output_path is None:
        long_output_path = os.path.join(output_dir, "apple_music_long.csv")

    os.makedirs(os.path.dirname(long_output_path), exist_ok=True)

    df_long_sorted = df_long.sort_values(["date", "country_code", "rank"])
    df_long_sorted.to_csv(long_output_path, index=False)

    # 2) CSV par pays
    if save_per_country:
        for country in df_long["country_code"].unique():
            df_country = df_long_sorted[df_long_sorted["country_code"] == country]
            country_path = os.path.join(output_dir, f"{country}.csv")
            df_country.to_csv(country_path, index=False)

    # 3) CSV des titres uniques pour enrichissement Spotify
    df_unique = pd.DataFrame(sorted(unique_tracks), columns=["artist_title"])
    df_unique.to_csv(unique_tracks_path, index=False)


def run_cleaning_pipeline(
        input_file: str = "data/raw/apple_music_datal.csv",
        output_dir: str = "data/processed/pays_csv",
        unique_tracks_file: str = "data/processed/unique_tracks_to_enrich.csv",
        country_codes: Iterable[str] = DEFAULT_COUNTRY_CODES,
        *,
        long_output_path: str | None = None,
) -> None:
    """Pipeline complet :
    1. Chargement du CSV brut
    2. Nettoyage basique des colonnes
    3. Ajout d'un genre simple
    4. Construction du format long + estimation des streams
    5. Sauvegarde des fichiers (global long + par pays + unique tracks)
    """
    print("📥 Chargement des données brutes...")
    df_raw = load_raw_apple_csv(input_file)

    print("🧹 Nettoyage des colonnes...")
    df_clean = clean_basic_columns(df_raw)
    df_clean = add_basic_genre(df_clean)

    estimator = KworbEstimator()

    print("📐 Construction du format long + estimation des streams...")
    df_long, unique_tracks = build_long_format(df_clean, country_codes, estimator)
    print(f"✅ Données transformées : {len(df_long)} lignes.")

    print("💾 Sauvegarde des fichiers...")
    save_outputs(
        df_long,
        unique_tracks,
        output_dir,
        unique_tracks_file,
        long_output_path=long_output_path,
    )

    print("🎉 Pipeline de nettoyage terminé.")
