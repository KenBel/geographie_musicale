# SQL Queries - Documentation Centralisée

Ce dossier contient toutes les requêtes SQL utilisées.

## 📁 Structure des Modules

### `common.py`
Utilitaires communs pour toutes les requêtes :
- `to_date_params()` : Convertit un range de dates Streamlit en paramètres SQL
- `in_countries()` : Helper pour générer des clauses IN pour les pays
- `format_int()` : Formatage français des nombres entiers

### `dashboard.py` 
**Utilisé par:** `app.py` (page d'accueil)

Requêtes pour le tableau de bord principal :
- `get_global_stats()` : Statistiques globales (KPIs)
- `get_streams_over_time()` : Évolution des streams dans le temps
- `get_top_countries()` : Top pays par streams
- `get_top_genres()` : Top genres par streams
- `get_last_date_top_tracks()` : Top titres sur la dernière date disponible

### `country.py`
**Utilisé par:** `pages/1_Analyse_par_Pays.py`

Requêtes pour l'analyse par pays :
- `get_countries()` : Liste de tous les pays disponibles
- `get_country_kpis()` : KPIs pour un pays spécifique
- `get_top_tracks()` : Top titres dans un pays
- `get_top_artists()` : Top artistes par nombre d'apparitions
- `get_top_genres()` : Top genres par occurrences
- `get_time_evolution()` : Évolution temporelle des streams

### `artist.py`
**Utilisé par:** `pages/2_Analyse_par_artiste.py`

Requêtes pour l'analyse par artiste :
- `get_artists()` : Liste de tous les artistes
- `get_artist_kpis()` : KPIs pour un artiste spécifique
- `get_top_tracks()` : Top titres d'un artiste
- `get_country_breakdown()` : Distribution par pays
- `get_artist_time_evolution()` : Évolution temporelle

### `genre.py`
**Utilisé par:** `pages/3_Analyse_des_genres.py`

Requêtes pour l'analyse par genre :
- `get_top_genres()` : Top genres par streams
- `get_genres_over_time()` : Évolution des top N genres
- `get_genre_kpis()` : KPIs pour un genre spécifique
- `get_top_artists_for_genre()` : Top artistes d'un genre
- `get_top_tracks_for_genre()` : Top titres d'un genre
- `get_genre_by_country()` : Distribution géographique d'un genre

### `track.py`
**Utilisé par:** `pages/4_Viralite_hits.py`

Requêtes pour l'analyse de viralité :
- `get_tracks()` : Liste de tous les titres avec artistes
- `get_track_rows()` : Données détaillées de chart pour un titre
- `get_track_kpis()` : KPIs de viralité (pays touchés, meilleur rang, etc.)

### `globe.py`
**Utilisé par:** `pages/5_Globe_3D_Propagation.py`

Requêtes pour la visualisation 3D :
- `get_all_tracks()` : Titres disponibles dans les charts
- `get_track_info()` : Informations détaillées (origine artiste)
- `get_track_top_countries()` : Top pays pour limiter la charge du globe
- `get_track_timeline_lite()` : Timeline journalière optimisée

## 📊 Tables de la Base de Données

### Tables de Dimensions
- `dim_track` : Titres musicaux
- `dim_artist` : Artistes
- `dim_country` : Pays
- `dim_genre` : Genres musicaux

### Tables de Faits
- `fact_chart` : Données de chart détaillées (jour × pays × titre)
- `fact_day_country` : Agrégats par jour et pays
- `fact_day_country_genre` : Agrégats par jour, pays et genre
- `fact_day_country_track` : Agrégats par jour, pays et titre

### Tables de Liaison
- `track_genre` : Association titre ↔ genres

## 🔧 Utilisation

### Exemple d'import dans une page Streamlit :

```python
from src.queries import country as country_queries

@st.cache_data(ttl=3600)
def get_countries():
    return country_queries.get_countries()
```

### Pattern recommandé :

1. Importer le module de requêtes approprié
2. Wrapper les appels dans des fonctions `@st.cache_data` au niveau de la page
3. Utiliser les paramètres typés (int, list[int], date_range)

## 📝 Conventions

- Les requêtes retournent des DataFrames pandas via `run_query()`
- Les filtres de pays utilisent `make_in_clause()` pour générer les clauses SQL IN
- Les dates sont converties en string ISO via `to_date_params()`
- Les limites de résultats sont paramétrables (avec valeurs par défaut)