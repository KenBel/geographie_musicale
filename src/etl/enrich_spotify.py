import json
import os
import time
from typing import Dict, Any

import pandas as pd
import spotipy
from spotipy.oauth2 import SpotifyClientCredentials

from src.utils.config import get_spotify_credentials


# ------------------------------------------------------------
# 1) Création du client Spotify
# ------------------------------------------------------------
def create_spotify_client() -> spotipy.Spotify:
    client_id, client_secret = get_spotify_credentials()

    auth_manager = SpotifyClientCredentials(
        client_id=client_id,
        client_secret=client_secret
    )

    return spotipy.Spotify(
        auth_manager=auth_manager,
        requests_timeout=10,  # Timeout max API
        retries=3  # Réessaye automatiquement
    )


# ------------------------------------------------------------
# 2) Gestion du cache JSON
# ------------------------------------------------------------
def load_cache(path: str) -> Dict[str, Any]:
    if os.path.exists(path):
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    return {}


def save_cache(cache: Dict[str, Any], path: str) -> None:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(cache, f, ensure_ascii=False, indent=2)


# ------------------------------------------------------------
# 3) Recherche d'un track sur Spotify
# ------------------------------------------------------------
def search_track(sp: spotipy.Spotify, artist_title: str) -> Dict[str, Any]:
    """
    Recherche une musique à partir de "Artiste - Titre".
    Retourne toutes les infos utiles.
    """

    # Séparer Artiste / Titre si possible
    artist = None
    title = None
    if " - " in artist_title:
        artist, title = artist_title.split(" - ", 1)
    else:
        title = artist_title

    # Construction de la requête Spotify
    query = ""
    if title:
        query += f'track:"{title}" '
    if artist:
        query += f'artist:"{artist}"'

    try:
        results = sp.search(q=query.strip(), type="track", limit=1)
    except spotipy.SpotifyException as e:
        # Gestion rate limit (429)
        if e.http_status == 429:
            wait = int(e.headers.get("Retry-After", 5))
            print(f"⏳ Rate limit atteint. Pause {wait}s…")
            time.sleep(wait)
            return search_track(sp, artist_title)
        else:
            print(f"❌ Erreur API Spotify : {e}")
            return {"found": False}

    items = results.get("tracks", {}).get("items", [])

    if not items:
        return {"found": False}

    track = items[0]
    artist_info = track["artists"][0]

    # Récupération des genres via l'artiste Spotify
    try:
        artist_full = sp.artist(artist_info["id"])
        genres = artist_full.get("genres", [])
    except:
        genres = []

    image_url = None
    if track["album"]["images"]:
        image_url = track["album"]["images"][0]["url"]

    return {
        "found": True,
        "spotify_id": track["id"],
        "popularity": track.get("popularity"),
        "genres": genres,
        "image_url": image_url,
        "official_artist": artist_info["name"],
        "official_track": track["name"],
        "preview_url": track.get("preview_url"),
    }


# ------------------------------------------------------------
# 4) Conversion du cache en DataFrame
# ------------------------------------------------------------
def cache_to_dataframe(cache: Dict[str, Any]) -> pd.DataFrame:
    rows = []

    for key, data in cache.items():
        row = {
            "artist_title": key,
            "found": data.get("found", False),
            "spotify_id": data.get("spotify_id"),
            "popularity": data.get("popularity"),
            "genres": ";".join(data.get("genres", [])),
            "image_url": data.get("image_url"),
            "official_artist": data.get("official_artist"),
            "official_track": data.get("official_track"),
            "preview_url": data.get("preview_url"),
        }
        rows.append(row)

    return pd.DataFrame(rows)


# ------------------------------------------------------------
# 5) Pipeline global
# ------------------------------------------------------------
def enrich_spotify_pipeline(
        input_file: str = "data/processed/unique_tracks_to_enrich.csv",
        output_file: str = "data/processed/enriched_tracks.csv",
        cache_file: str = "data/interim/spotify_cache.json",
        max_tracks: int | None = None,
) -> None:
    print("📥 Chargement des titres uniques...")
    df_tracks = pd.read_csv(input_file)
    titles = df_tracks["artist_title"].dropna().unique().tolist()

    if max_tracks:
        titles = titles[:max_tracks]

    print(f"🎵 {len(titles)} titres à enrichir.")

    cache = load_cache(cache_file)
    print(f"🧠 Cache actuel : {len(cache)} entrées.")

    sp = create_spotify_client()

    processed = 0
    for t in titles:
        if t in cache:
            processed += 1
            continue

        result = search_track(sp, t)
        cache[t] = result
        processed += 1

        # Sauvegarde fréquente du cache
        if processed % 50 == 0:
            print(f"💾 Sauvegarde intermédiaire ({processed} titres)…")
            save_cache(cache, cache_file)

    # Sauvegarde finale
    save_cache(cache, cache_file)
    print("💾 Cache sauvegardé !")

    # Convertir en DataFrame
    df_out = cache_to_dataframe(cache)
    df_out.to_csv(output_file, index=False)

    print(f"🎉 Fichier final généré : {output_file}")
