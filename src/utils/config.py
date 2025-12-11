import os

import mysql.connector
from dotenv import load_dotenv

# Charge automatiquement les variables du fichier .env
load_dotenv()


def get_spotify_credentials() -> tuple[str, str]:
    """
    Récupère les identifiants Spotify depuis le fichier .env.

    Le fichier .env doit contenir :
        SPOTIFY_CLIENT_ID=xxx
        SPOTIFY_CLIENT_SECRET=xxx
    """
    client_id = os.getenv("SPOTIFY_CLIENT_ID")
    client_secret = os.getenv("SPOTIFY_CLIENT_SECRET")

    if not client_id or not client_secret:
        raise ValueError(
            "❌ ERREUR : SPOTIFY_CLIENT_ID ou SPOTIFY_CLIENT_SECRET est manquant dans .env"
        )

    return client_id, client_secret


def get_db_config() -> dict:
    """
    Retourne la configuration MySQL lue depuis .env
    """
    cfg = {
        "host": os.getenv("DB_HOST", "localhost"),
        "port": int(os.getenv("DB_PORT", "3306")),
        "user": os.getenv("DB_USER"),
        "password": os.getenv("DB_PASSWORD"),
        "database": os.getenv("DB_NAME"),
    }

    if not cfg["user"] or cfg["database"] is None:
        raise ValueError("❌ Config DB incomplète dans .env")

    # autoriser mot de passe vide
    if cfg["password"] is None:
        cfg["password"] = ""

    return cfg


def get_db_connection():
    """
    Crée et retourne une connexion MySQL.
    """
    cfg = get_db_config()
    conn = mysql.connector.connect(**cfg)
    return conn
