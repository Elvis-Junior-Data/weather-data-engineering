
import os
import subprocess
import sys
import time
from pathlib import Path

import psycopg
import pytest
from dotenv import load_dotenv


PROJECT_ROOT = Path(__file__).resolve().parents[1]

load_dotenv(PROJECT_ROOT / ".env")


def get_env(*names, default=None):
    """Retourne la première variable d'environnement disponible."""
    for name in names:
        value = os.getenv(name)
        if value is not None:
            return value
    return default


@pytest.fixture(scope="session")
def pipeline_run():
    """
    Exécute le pipeline complet une seule fois.
    Les autres tests vérifient les fichiers et les données produits.
    """
    started_at = time.time()

    result = subprocess.run(
        [sys.executable, "-m", "src.pipeline"],
        cwd=PROJECT_ROOT,
        capture_output=True,
        text=True,
        timeout=180,
    )

    assert result.returncode == 0, (
        "Le pipeline a échoué.\n\n"
        f"STDOUT :\n{result.stdout}\n\n"
        f"STDERR :\n{result.stderr}"
    )

    return {
        "started_at": started_at,
        "stdout": result.stdout,
        "stderr": result.stderr,
    }


@pytest.fixture
def db_connection(pipeline_run):
    """
    Ouvre une connexion PostgreSQL après l'exécution du pipeline.
    Accepte les noms de variables courants dans les fichiers .env.
    """
    database_url = get_env("DATABASE_URL")

    if database_url:
        connection = psycopg.connect(database_url)
    else:
        connection = psycopg.connect(
            host=get_env("DB_HOST", "POSTGRES_HOST", default="localhost"),
            port=get_env("DB_PORT", "POSTGRES_PORT", default="5433"),
            dbname=get_env(
                "DB_NAME",
                "POSTGRES_DB",
                default="weather_db",
            ),
            user=get_env(
                "DB_USER",
                "POSTGRES_USER",
                default="weather_user",
            ),
            password=get_env("DB_PASSWORD", "POSTGRES_PASSWORD"),
        )

    try:
        yield connection
    finally:
        connection.close()
