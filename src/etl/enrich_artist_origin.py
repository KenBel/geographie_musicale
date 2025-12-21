import json
import os
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from typing import Dict, Any, Optional

import musicbrainzngs
import pycountry
import spotipy
from spotipy.oauth2 import SpotifyClientCredentials

from src.utils.config import (
    ARTIST_ORIGIN_CACHE_PATH,
    get_spotify_credentials,
    get_db_connection,
)

# Configuration
musicbrainzngs.set_useragent("geographie_musicale", "1.0", "contact@example.com")
CACHE_FILE = ARTIST_ORIGIN_CACHE_PATH

# Mapping genres → pays (centralisé + étendu)
GENRE_TO_COUNTRY = {
    # Asie
    'k-pop': 'KR', 'korean': 'KR', 'korean pop': 'KR', 'korean r&b': 'KR',
    'korean hip hop': 'KR', 'korean ost': 'KR',
    'j-pop': 'JP', 'j-rock': 'JP', 'japanese': 'JP', 'city pop': 'JP',
    'j-rap': 'JP', 'anime': 'JP',
    'c-pop': 'CN', 'mandopop': 'CN', 'cantopop': 'HK',
    'punjabi': 'IN', 'bollywood': 'IN', 'indian': 'IN', 'desi': 'IN',
    'filmi': 'IN', 'tamil': 'IN',
    'thai': 'TH', 'pinoy': 'PH', 'filipino': 'PH',
    # UK
    'uk': 'GB', 'british': 'GB', 'grime': 'GB', 'uk garage': 'GB',
    'uk rap': 'GB', 'uk hip hop': 'GB', 'uk drill': 'GB', 'uk r&b': 'GB',
    'britpop': 'GB',
    # Europe
    'french': 'FR', 'french pop': 'FR', 'chanson': 'FR', 'french rap': 'FR',
    'rap francais': 'FR', 'french hip hop': 'FR', 'variete francaise': 'FR',
    'german': 'DE', 'deutsch': 'DE', 'german pop': 'DE', 'german rap': 'DE',
    'schlager': 'DE',
    'italian': 'IT', 'italian pop': 'IT', 'italian rap': 'IT',
    'dutch': 'NL', 'swedish': 'SE', 'norwegian': 'NO', 'danish': 'DK',
    'finnish': 'FI', 'polish': 'PL', 'russian': 'RU', 'ukrainian': 'UA',
    'turkish': 'TR', 'greek': 'GR', 'romanian': 'RO', 'hungarian': 'HU',
    'portuguese': 'PT', 'belgian': 'BE', 'austrian': 'AT', 'swiss': 'CH',
    # Amérique Latine
    'reggaeton': 'PR', 'trap latino': 'PR', 'urbano latino': 'PR',
    'latin': 'MX', 'corridos': 'MX', 'regional mexican': 'MX', 'norteno': 'MX',
    'banda': 'MX', 'mariachi': 'MX', 'mexican': 'MX',
    'spanish': 'ES', 'spanish pop': 'ES', 'flamenco': 'ES',
    'sertanejo': 'BR', 'brazilian': 'BR', 'funk carioca': 'BR',
    'brazilian pop': 'BR', 'mpb': 'BR', 'bossa nova': 'BR', 'pagode': 'BR',
    'argentine': 'AR', 'cumbia': 'CO', 'colombian': 'CO', 'vallenato': 'CO',
    'chilean': 'CL', 'peruvian': 'PE', 'venezuelan': 'VE',
    # Afrique
    'afrobeat': 'NG', 'afropop': 'NG', 'nigerian': 'NG', 'naija': 'NG',
    'amapiano': 'ZA', 'south african': 'ZA', 'kwaito': 'ZA',
    'afro': 'NG',  # Par défaut Nigeria pour afro-*
    # Caraïbes
    'reggae': 'JM', 'dancehall': 'JM', 'jamaican': 'JM',
    # Moyen-Orient
    'arabic': 'EG', 'egyptian': 'EG', 'lebanese': 'LB', 'khaliji': 'SA',
    # Océanie
    'australian': 'AU', 'aussie': 'AU',
    # Amérique du Nord (autres que US qui est le défaut)
    'canadian': 'CA', 'quebec': 'CA',
}

# Rate limiting pour MusicBrainz (max 1 req/sec en moyenne)
_mb_last_call = 0
_MB_MIN_INTERVAL = 0.2  # 5 req/sec max avec parallélisation


def get_country_name(country_code: str) -> str:
    """Convertit un code pays en nom complet."""
    try:
        country = pycountry.countries.get(alpha_2=country_code)
        return country.name if country else country_code
    except:
        return country_code


def country_from_genre(genres: list[str]) -> Optional[tuple[str, str, str]]:
    """Extrait le pays depuis une liste de genres."""
    for genre in genres:
        genre_lower = genre.lower()
        for genre_key, country_code in GENRE_TO_COUNTRY.items():
            if genre_key in genre_lower:
                return country_code, get_country_name(country_code), genre
    return None


def build_result(
        country_code: str,
        country_name: str,
        artist_name: str,
        source: str,
        **extras
) -> Dict[str, Any]:
    """Construit un résultat d'enrichissement standardisé."""
    return {
        "found": True,
        "origin_country_code": country_code,
        "origin_country_name": country_name,
        "artist_name": artist_name,
        "source": source,
        **extras
    }


# ============================================================================
# MUSICBRAINZ (avec rate limiting intelligent)
# ============================================================================

def mb_rate_limit():
    """Rate limiting pour respecter les limites MusicBrainz."""
    global _mb_last_call
    now = time.time()
    elapsed = now - _mb_last_call
    if elapsed < _MB_MIN_INTERVAL:
        time.sleep(_MB_MIN_INTERVAL - elapsed)
    _mb_last_call = time.time()


def get_musicbrainz_country(artist_data: dict) -> Optional[tuple[str, str]]:
    """Extrait le pays depuis les données MusicBrainz."""
    if artist_data.get("country"):
        code = artist_data["country"]
        return code, get_country_name(code)

    for area_key in ("area", "begin-area"):
        area = artist_data.get(area_key, {})
        if area.get("iso-3166-1-code-list"):
            code = area["iso-3166-1-code-list"][0]
            return code, area.get("name", get_country_name(code))

        if area_key == "area" and area.get("name"):
            try:
                country = pycountry.countries.search_fuzzy(area["name"])[0]
                return country.alpha_2, country.name
            except:
                pass

    return None


def get_musicbrainz_fast(artist_name: str) -> Optional[Dict[str, Any]]:
    """Recherche MusicBrainz optimisée - une seule requête si possible."""
    try:
        mb_rate_limit()
        result = musicbrainzngs.search_artists(artist=artist_name, limit=5)

        if not result.get("artist-list"):
            return None

        search_lower = artist_name.lower()

        # Chercher une correspondance exacte d'abord
        for artist in result["artist-list"]:
            if artist.get("name", "").lower() == search_lower:
                # Vérifier si on a déjà le pays dans les résultats de recherche
                country_info = get_musicbrainz_country(artist)
                if country_info:
                    return build_result(
                        country_code=country_info[0],
                        country_name=country_info[1],
                        artist_name=artist.get("name", artist_name),
                        source="musicbrainz",
                        musicbrainz_id=artist["id"]
                    )

                # Sinon, requête détaillée (une seule)
                mb_rate_limit()
                try:
                    details = musicbrainzngs.get_artist_by_id(artist["id"], includes=["tags"])
                    artist_data = details.get("artist", {})
                    country_info = get_musicbrainz_country(artist_data)
                    if country_info:
                        return build_result(
                            country_code=country_info[0],
                            country_name=country_info[1],
                            artist_name=artist_data.get("name", artist_name),
                            source="musicbrainz",
                            musicbrainz_id=artist["id"]
                        )
                except:
                    pass
                break

        # Fallback: premier résultat avec pays
        for artist in result["artist-list"][:3]:
            country_info = get_musicbrainz_country(artist)
            if country_info:
                return build_result(
                    country_code=country_info[0],
                    country_name=country_info[1],
                    artist_name=artist.get("name", artist_name),
                    source="musicbrainz",
                    musicbrainz_id=artist["id"]
                )

        return None
    except:
        return None


# ============================================================================
# SPOTIFY BATCH
# ============================================================================

def create_spotify_client() -> spotipy.Spotify:
    """Crée un client Spotify."""
    client_id, client_secret = get_spotify_credentials()
    return spotipy.Spotify(
        auth_manager=SpotifyClientCredentials(client_id, client_secret),
        requests_timeout=10,
        retries=3
    )


def batch_search_spotify(sp: spotipy.Spotify, artist_names: list[str]) -> Dict[str, dict]:
    """Recherche batch sur Spotify (50 artistes max par requête)."""
    results = {}

    # Spotify ne supporte pas le batch search, mais on peut paralléliser
    for name in artist_names:
        try:
            search_results = sp.search(q=f'artist:"{name}"', type="artist", limit=1)
            items = search_results.get("artists", {}).get("items", [])
            if items:
                results[name] = items[0]
        except:
            pass

    return results


def enrich_from_spotify_data(artist_data: dict, original_name: str) -> Optional[Dict[str, Any]]:
    """Enrichit depuis les données Spotify déjà récupérées."""
    if not artist_data:
        return None

    spotify_name = artist_data.get("name", original_name)
    genres = artist_data.get("genres", [])

    # Essayer les genres
    country_info = country_from_genre(genres)
    if country_info:
        return build_result(
            country_code=country_info[0],
            country_name=country_info[1],
            artist_name=spotify_name,
            source="spotify_genres",
            genres=genres,
            deduced_from_genre=country_info[2]
        )

    return None


# ============================================================================
# ENRICHISSEMENT PARALLÉLISÉ
# ============================================================================

def enrich_single_artist(
        artist_name: str,
        spotify_data: Optional[dict] = None
) -> Dict[str, Any]:
    """Enrichit un seul artiste (thread-safe)."""

    # 1. Spotify genres (si données disponibles)
    if spotify_data:
        result = enrich_from_spotify_data(spotify_data, artist_name)
        if result:
            return result
        # Utiliser le nom Spotify pour MusicBrainz
        artist_name = spotify_data.get("name", artist_name)

    # 2. MusicBrainz
    mb_result = get_musicbrainz_fast(artist_name)
    if mb_result:
        if spotify_data:
            mb_result["validated_by_spotify"] = True
        return mb_result

    return {"found": False}


def enrich_batch(
        artists: list[tuple[int, str]],
        cache: Dict[str, Any],
        sp: spotipy.Spotify,
        max_workers: int = 8
) -> list[tuple[int, str, Dict[str, Any]]]:
    """Enrichit un batch d'artistes en parallèle."""

    # Filtrer ceux déjà en cache
    to_process = [(aid, name) for aid, name in artists if name not in cache]
    cached = [(aid, name, cache[name]) for aid, name in artists if name in cache]

    if not to_process:
        return cached

    # Étape 1: Batch Spotify (séquentiel mais rapide)
    artist_names = [name for _, name in to_process]
    spotify_data = batch_search_spotify(sp, artist_names)

    # Étape 2: Enrichissement parallèle
    results = []

    with ThreadPoolExecutor(max_workers=max_workers) as executor:
        future_to_artist = {
            executor.submit(
                enrich_single_artist,
                name,
                spotify_data.get(name)
            ): (aid, name)
            for aid, name in to_process
        }

        for future in as_completed(future_to_artist):
            aid, name = future_to_artist[future]
            try:
                result = future.result()
                cache[name] = result
                results.append((aid, name, result))
            except Exception as e:
                cache[name] = {"found": False, "error": str(e)}
                results.append((aid, name, {"found": False}))

    return cached + results


# ============================================================================
# CACHE
# ============================================================================

def load_cache(path: str) -> Dict[str, Any]:
    if os.path.exists(path):
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    return {}


def save_cache(cache: Dict[str, Any], path: str) -> None:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(cache, f, ensure_ascii=False, indent=2)


# ============================================================================
# PIPELINE
# ============================================================================

def format_duration(seconds: float) -> str:
    minutes = int(seconds // 60)
    secs = int(seconds % 60)
    return f"{minutes}m{secs}s" if minutes > 0 else f"{secs}s"


def print_progress(processed: int, total: int, updated: int, start_time: float):
    elapsed = time.time() - start_time
    percent = (processed / total) * 100

    if processed > 0:
        rate = processed / elapsed
        remaining = (total - processed) / rate
        eta_str = format_duration(remaining)
        rate_str = f"{rate:.1f}/s"
    else:
        eta_str = "calcul..."
        rate_str = "-"

    bar_length = 30
    filled = int(bar_length * processed / total)
    bar = '█' * filled + '░' * (bar_length - filled)

    print(
        f'\r[{bar}] {processed}/{total} ({percent:.1f}%) | '
        f'{updated} enrichis | {rate_str} | ETA: {eta_str}   ',
        end='', flush=True
    )


def enrich_all_artists_auto(batch_size: int = 50, max_workers: int = 6):
    """Pipeline d'enrichissement optimisé avec parallélisation."""

    conn = get_db_connection()

    # Charger les artistes à enrichir
    df_artists = conn.execute(
        "SELECT artist_id, artist_name, origin_country_code FROM dim_artist"
    ).fetchdf()

    total = len(df_artists)
    enriched_before = df_artists["origin_country_code"].notna().sum()

    print(f"Total artistes: {total}")
    print(f"Déjà enrichis: {enriched_before} ({enriched_before / total * 100:.1f}%)")

    # Filtrer les artistes sans pays
    to_enrich = df_artists[df_artists["origin_country_code"].isna()]
    to_enrich_list = list(zip(
        to_enrich["artist_id"].astype(int),
        to_enrich["artist_name"]
    ))
    to_enrich_count = len(to_enrich_list)

    print(f"À enrichir: {to_enrich_count}")
    print(f"Configuration: batch_size={batch_size}, workers={max_workers}\n")

    if not to_enrich_list:
        print("Tous les artistes ont déjà une origine !")
        conn.close()
        return

    # Init
    cache = load_cache(CACHE_FILE)
    sp = create_spotify_client()

    processed = 0
    updated = 0
    start_time = time.time()

    # Traitement par batch
    for i in range(0, to_enrich_count, batch_size):
        batch = to_enrich_list[i:i + batch_size]

        # Enrichir le batch en parallèle
        results = enrich_batch(batch, cache, sp, max_workers)

        # Update DB
        for artist_id, artist_name, result in results:
            if result.get("found") and result.get("origin_country_code"):
                try:
                    conn.execute(
                        "UPDATE dim_artist SET origin_country_code = $1, origin_country_name = $2 WHERE artist_id = $3",
                        [result["origin_country_code"], result["origin_country_name"], artist_id]
                    )
                    updated += 1
                except:
                    pass

        conn.commit()
        processed += len(batch)

        # Sauvegarde cache périodique
        save_cache(cache, CACHE_FILE)
        print_progress(processed, to_enrich_count, updated, start_time)

    print()  # Nouvelle ligne

    # Stats finales
    enriched_after = conn.execute(
        "SELECT COUNT(*) FROM dim_artist WHERE origin_country_code IS NOT NULL"
    ).fetchone()[0]

    # Exemples
    examples = conn.execute("""
                            SELECT artist_name, origin_country_code
                            FROM dim_artist
                            WHERE origin_country_code IS NOT NULL
                            ORDER BY RANDOM()
                            LIMIT 5
                            """).fetchall()

    conn.close()
    save_cache(cache, CACHE_FILE)

    # Affichage final
    elapsed = time.time() - start_time
    print(f"\n{'=' * 50}")
    print(f"Terminé en {format_duration(elapsed)}")
    print(f"Résultat: {enriched_after}/{total} ({enriched_after / total * 100:.1f}%)")
    print(f"Gain: +{enriched_after - enriched_before} artistes")
    print(f"Taux de succès: {updated}/{to_enrich_count} ({updated / to_enrich_count * 100:.1f}%)")

    if examples:
        print(f"\nExemples:")
        for name, code in examples:
            print(f"  • {name} → {code}")


if __name__ == "__main__":
    enrich_all_artists_auto(batch_size=50, max_workers=6)