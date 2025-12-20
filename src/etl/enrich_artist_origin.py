"""
Version simplifiée et robuste de l'enrichissement automatisé.
Utilise uniquement des sources fiables et testées.
"""

import json
import os
import time
from typing import Dict, Any, Optional
import musicbrainzngs
import pandas as pd
import spotipy
from spotipy.oauth2 import SpotifyClientCredentials
import pycountry

from src.utils.config import (
    ARTIST_ORIGIN_CACHE_PATH,
    get_spotify_credentials,
    get_db_connection,
)

# Configuration
musicbrainzngs.set_useragent("geographie_musicale", "1.0", "contact@example.com")
CACHE_FILE = ARTIST_ORIGIN_CACHE_PATH


def get_musicbrainz_advanced(artist_name: str) -> Optional[Dict[str, Any]]:
    """Recherche avancée via MusicBrainz."""
    try:
        time.sleep(0.5)  # Réduit de 1.5s à 0.5s pour accélérer
        result = musicbrainzngs.search_artists(artist=artist_name, limit=10)

        if not result.get("artist-list"):
            return None

        exact_matches = []
        partial_matches = []

        for artist in result["artist-list"]:
            artist_result_name = artist.get("name", "").lower()
            search_name_lower = artist_name.lower()

            if artist_result_name == search_name_lower:
                exact_matches.append(artist)
            elif search_name_lower in artist_result_name or artist_result_name in search_name_lower:
                partial_matches.append(artist)

        artists_to_try = exact_matches + partial_matches
        if not artists_to_try:
            artists_to_try = result["artist-list"][:5]

        for artist in artists_to_try[:5]:
            try:
                artist_id = artist["id"]
                details = musicbrainzngs.get_artist_by_id(artist_id, includes=["url-rels", "tags"])
                artist_data = details.get("artist", {})
                country_code = None
                country_name = None

                if "country" in artist_data and artist_data["country"]:
                    country_code = artist_data["country"]
                    try:
                        country = pycountry.countries.get(alpha_2=country_code)
                        country_name = country.name if country else country_code
                    except:
                        country_name = country_code

                elif "area" in artist_data:
                    area = artist_data["area"]
                    if "iso-3166-1-code-list" in area and area["iso-3166-1-code-list"]:
                        country_code = area["iso-3166-1-code-list"][0]
                        country_name = area.get("name", country_code)
                    elif "name" in area:
                        try:
                            country = pycountry.countries.search_fuzzy(area["name"])[0]
                            country_code = country.alpha_2
                            country_name = country.name
                        except:
                            pass

                elif "begin-area" in artist_data:
                    area = artist_data["begin-area"]
                    if "iso-3166-1-code-list" in area and area["iso-3166-1-code-list"]:
                        country_code = area["iso-3166-1-code-list"][0]
                        country_name = area.get("name", country_code)

                if country_code:
                    return {
                        "found": True,
                        "origin_country_code": country_code,
                        "origin_country_name": country_name,
                        "artist_name": artist_data.get("name", artist_name),
                        "musicbrainz_id": artist_id,
                        "source": "musicbrainz"
                    }
            except:
                continue

        return None
    except:
        return None


def get_spotify_with_genre_mapping(sp: spotipy.Spotify, artist_name: str) -> Optional[Dict[str, Any]]:
    """Utilise Spotify et déduit le pays des genres musicaux."""

    genre_to_country = {
        'k-pop': 'KR', 'korean pop': 'KR', 'korean r&b': 'KR', 'korean hip hop': 'KR',
        'j-pop': 'JP', 'j-rock': 'JP', 'japanese': 'JP', 'city pop': 'JP', 'j-rap': 'JP',
        'uk': 'GB', 'british': 'GB', 'grime': 'GB', 'uk garage': 'GB',
        'uk rap': 'GB', 'uk hip hop': 'GB', 'uk drill': 'GB', 'uk r&b': 'GB',
        'french': 'FR', 'french pop': 'FR', 'chanson': 'FR', 'french rap': 'FR',
        'rap francais': 'FR', 'french hip hop': 'FR',
        'german': 'DE', 'deutsch': 'DE', 'german pop': 'DE', 'german rap': 'DE',
        'reggaeton': 'PR', 'latin': 'MX', 'corridos': 'MX', 'regional mexican': 'MX',
        'trap latino': 'PR', 'urbano latino': 'PR', 'spanish pop': 'ES',
        'sertanejo': 'BR', 'brazilian': 'BR', 'funk carioca': 'BR', 'brazilian pop': 'BR',
        'afrobeat': 'NG', 'afropop': 'NG', 'amapiano': 'ZA', 'nigerian pop': 'NG',
        'italian': 'IT', 'italian pop': 'IT', 'italian rap': 'IT',
        'punjabi': 'IN', 'bollywood': 'IN', 'indian': 'IN', 'desi': 'IN',
        'dutch': 'NL', 'swedish': 'SE', 'norwegian': 'NO', 'danish': 'DK',
        'finnish': 'FI', 'polish': 'PL', 'russian': 'RU',
    }

    try:
        results = sp.search(q=f'artist:"{artist_name}"', type="artist", limit=3)
        items = results.get("artists", {}).get("items", [])

        if not items:
            results = sp.search(q=artist_name, type="artist", limit=3)
            items = results.get("artists", {}).get("items", [])

        if not items:
            return None

        artist = items[0]
        genres = artist.get("genres", [])

        for genre in genres:
            genre_lower = genre.lower()
            for genre_key, country_code in genre_to_country.items():
                if genre_key in genre_lower:
                    try:
                        country = pycountry.countries.get(alpha_2=country_code)
                        country_name = country.name if country else country_code
                    except:
                        country_name = country_code

                    return {
                        "found": True,
                        "origin_country_code": country_code,
                        "origin_country_name": country_name,
                        "artist_name": artist["name"],
                        "genres": genres,
                        "source": "spotify_genres",
                        "deduced_from_genre": genre
                    }

        return None
    except:
        return None


def get_artist_top_track(artist_name: str, conn) -> Optional[str]:
    """Récupère le titre le plus streamé de l'artiste pour améliorer l'identification."""
    try:
        query = """
            SELECT dt.title, SUM(fc.streams) as total_streams
            FROM dim_track dt
            INNER JOIN dim_artist da ON da.artist_id = dt.artist_id
            LEFT JOIN fact_chart fc ON fc.track_id = dt.track_id
            WHERE da.artist_name = ?
            GROUP BY dt.track_id, dt.title
            ORDER BY total_streams DESC
            LIMIT 1
        """
        result = pd.read_sql_query(query, conn, params=(artist_name,))
        if not result.empty and result.iloc[0]['total_streams'] > 0:
            return result.iloc[0]['title']
        return None
    except:
        return None


def enrich_artist_smart(artist_name: str, sp: spotipy.Spotify, conn=None) -> Dict[str, Any]:
    """Enrichissement hybride optimisé : Spotify pour identifier + MusicBrainz pour le pays."""

    top_track = None
    if conn:
        top_track = get_artist_top_track(artist_name, conn)

    genre_to_country = {
        'k-pop': 'KR', 'korean pop': 'KR', 'korean r&b': 'KR', 'korean hip hop': 'KR',
        'j-pop': 'JP', 'j-rock': 'JP', 'japanese': 'JP', 'city pop': 'JP', 'j-rap': 'JP',
        'uk': 'GB', 'british': 'GB', 'grime': 'GB', 'uk garage': 'GB',
        'uk rap': 'GB', 'uk hip hop': 'GB', 'uk drill': 'GB', 'uk r&b': 'GB',
        'french': 'FR', 'french pop': 'FR', 'chanson': 'FR', 'french rap': 'FR',
        'rap francais': 'FR', 'french hip hop': 'FR',
        'german': 'DE', 'deutsch': 'DE', 'german pop': 'DE', 'german rap': 'DE',
        'reggaeton': 'PR', 'latin': 'MX', 'corridos': 'MX', 'regional mexican': 'MX',
        'trap latino': 'PR', 'urbano latino': 'PR', 'spanish pop': 'ES',
        'sertanejo': 'BR', 'brazilian': 'BR', 'funk carioca': 'BR', 'brazilian pop': 'BR',
        'afrobeat': 'NG', 'afropop': 'NG', 'amapiano': 'ZA', 'nigerian pop': 'NG',
        'italian': 'IT', 'italian pop': 'IT', 'italian rap': 'IT',
        'punjabi': 'IN', 'bollywood': 'IN', 'indian': 'IN', 'desi': 'IN',
        'dutch': 'NL', 'swedish': 'SE', 'norwegian': 'NO', 'danish': 'DK',
        'finnish': 'FI', 'polish': 'PL', 'russian': 'RU',
    }

    # STRATÉGIE HYBRIDE : Spotify pour identifier l'artiste exact, puis MusicBrainz pour le pays

    # 1. Avec top track : Spotify → nom exact → MusicBrainz
    if top_track:
        try:
            search_query = f'artist:"{artist_name}" track:"{top_track}"'
            sp_results = sp.search(q=search_query, type="track", limit=1)
            items = sp_results.get("tracks", {}).get("items", [])

            if items:
                track = items[0]
                spotify_artist = track["artists"][0]
                spotify_name = spotify_artist["name"]

                # D'abord essayer les genres (instantané)
                try:
                    artist_full = sp.artist(spotify_artist["id"])
                    genres = artist_full.get("genres", [])

                    for genre in genres:
                        genre_lower = genre.lower()
                        for genre_key, country_code in genre_to_country.items():
                            if genre_key in genre_lower:
                                try:
                                    country = pycountry.countries.get(alpha_2=country_code)
                                    country_name = country.name if country else country_code
                                except:
                                    country_name = country_code

                                return {
                                    "found": True,
                                    "origin_country_code": country_code,
                                    "origin_country_name": country_name,
                                    "artist_name": spotify_name,
                                    "genres": genres,
                                    "source": "spotify_genres",
                                    "deduced_from_genre": genre,
                                    "validated_with_track": top_track
                                }
                except:
                    pass

                # Si pas de genre correspondant, utiliser MusicBrainz avec le nom exact Spotify
                mb_result = get_musicbrainz_advanced(spotify_name)
                if mb_result:
                    mb_result["validated_with_track"] = top_track
                    mb_result["validated_by_spotify"] = True
                    return mb_result
        except:
            pass

    # 2. Sans top track : Spotify simple → genres ou MusicBrainz
    try:
        sp_results = sp.search(q=f'artist:"{artist_name}"', type="artist", limit=1)
        items = sp_results.get("artists", {}).get("items", [])

        if items:
            artist = items[0]
            spotify_name = artist["name"]
            genres = artist.get("genres", [])

            # Essayer les genres d'abord
            for genre in genres:
                genre_lower = genre.lower()
                for genre_key, country_code in genre_to_country.items():
                    if genre_key in genre_lower:
                        try:
                            country = pycountry.countries.get(alpha_2=country_code)
                            country_name = country.name if country else country_code
                        except:
                            country_name = country_code

                        return {
                            "found": True,
                            "origin_country_code": country_code,
                            "origin_country_name": country_name,
                            "artist_name": spotify_name,
                            "genres": genres,
                            "source": "spotify_genres",
                            "deduced_from_genre": genre
                        }

            # Si pas de genre, MusicBrainz
            mb_result = get_musicbrainz_advanced(spotify_name)
            if mb_result:
                mb_result["validated_by_spotify"] = True
                return mb_result
    except:
        pass

    # 3. Fallback : MusicBrainz direct (pour les artistes non sur Spotify)
    mb_result = get_musicbrainz_advanced(artist_name)
    if mb_result:
        return mb_result

    return {"found": False}


def load_cache(path: str) -> Dict[str, Any]:
    if os.path.exists(path):
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    return {}


def save_cache(cache: Dict[str, Any], path: str) -> None:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(cache, f, ensure_ascii=False, indent=2)


def enrich_all_artists_auto():
    """Pipeline d'enrichissement automatisé."""

    conn = get_db_connection()
    df_artists = pd.read_sql_query(
        "SELECT artist_id, artist_name, origin_country_code FROM dim_artist",
        conn
    )

    total = len(df_artists)
    enriched_before = df_artists["origin_country_code"].notna().sum()

    print(f"Total artistes: {total}")
    print(f"Déjà enrichis: {enriched_before} ({enriched_before/total*100:.1f}%)")

    artists_to_enrich = df_artists[df_artists["origin_country_code"].isna()]
    print(f"À enrichir: {len(artists_to_enrich)}\n")

    if artists_to_enrich.empty:
        print("Tous les artistes ont déjà une origine !")
        conn.close()
        return

    cache = load_cache(CACHE_FILE)

    client_id, client_secret = get_spotify_credentials()
    sp = spotipy.Spotify(
        auth_manager=SpotifyClientCredentials(client_id, client_secret),
        requests_timeout=10,
        retries=3
    )

    cur = conn.cursor()
    processed = 0
    updated = 0
    start_time = time.time()

    for idx, row in artists_to_enrich.iterrows():
        artist_id = row["artist_id"]
        artist_name = row["artist_name"]

        if artist_name in cache:
            result = cache[artist_name]
        else:
            result = enrich_artist_smart(artist_name, sp, conn)
            cache[artist_name] = result

            if processed % 10 == 0 and processed > 0:
                save_cache(cache, CACHE_FILE)

        if result.get("found") and result.get("origin_country_code"):
            try:
                cur.execute(
                    "UPDATE dim_artist SET origin_country_code = ?, origin_country_name = ? WHERE artist_id = ?",
                    (result.get("origin_country_code"), result.get("origin_country_name"), artist_id)
                )
                updated += 1
            except:
                pass

        processed += 1

        # Affichage de progression avec temps passé et temps restant
        if processed % 10 == 0 or processed == len(artists_to_enrich):
            elapsed = time.time() - start_time
            elapsed_min = int(elapsed // 60)
            elapsed_sec = int(elapsed % 60)
            elapsed_str = f"{elapsed_min}m{elapsed_sec}s" if elapsed_min > 0 else f"{elapsed_sec}s"

            if processed > 0:
                avg_time = elapsed / processed
                remaining = (len(artists_to_enrich) - processed) * avg_time
                eta_min = int(remaining // 60)
                eta_sec = int(remaining % 60)
                eta_str = f"{eta_min}m{eta_sec}s" if eta_min > 0 else f"{eta_sec}s"
            else:
                eta_str = "calcul..."

            percent = (processed / len(artists_to_enrich)) * 100
            bar_length = 35
            filled = int(bar_length * processed / len(artists_to_enrich))
            bar = '█' * filled + '░' * (bar_length - filled)
            print(f'\r[{bar}] {processed}/{len(artists_to_enrich)} ({percent:.1f}%) | {updated} enrichis | Temps: {elapsed_str} | Restant: {eta_str}', end='', flush=True)

        if processed % 20 == 0:
            conn.commit()

    conn.commit()
    cur.close()

    print()  # Nouvelle ligne après la barre de progression

    df_final = pd.read_sql_query("SELECT origin_country_code FROM dim_artist", conn)
    enriched_after = df_final["origin_country_code"].notna().sum()

    # Afficher quelques exemples d'artistes enrichis avant de fermer la connexion
    if enriched_after - enriched_before > 0:
        df_examples = pd.read_sql_query(
            "SELECT artist_name, origin_country_code FROM dim_artist WHERE origin_country_code IS NOT NULL ORDER BY RANDOM() LIMIT 5",
            conn
        )
    else:
        df_examples = None

    conn.close()

    save_cache(cache, CACHE_FILE)

    print(f"\n\nRésultat: {enriched_after}/{total} ({enriched_after/total*100:.1f}%)")
    print(f"Gain: +{enriched_after - enriched_before} artistes")

    if df_examples is not None and not df_examples.empty:
        print(f"\nExemples:")
        for _, row in df_examples.iterrows():
            print(f"  • {row['artist_name']} → {row['origin_country_code']}")


if __name__ == "__main__":
    enrich_all_artists_auto()
