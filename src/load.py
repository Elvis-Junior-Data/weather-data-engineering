
import logging
import sys
from pathlib import Path

import pandas as pd
from dotenv import load_dotenv
from sqlalchemy import create_engine, text
from sqlalchemy.engine import URL

from src.config import BASE_DIR, PROCESSED_DATA_DIR


# ============================================================
# CONFIGURATION
# ============================================================

load_dotenv(BASE_DIR / ".env")

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s",
    handlers=[
        logging.StreamHandler(),
        logging.FileHandler(
            BASE_DIR / "logs" / "loading.log",
            encoding="utf-8",
        ),
    ],
)

logger = logging.getLogger(__name__)

REQUIRED_COLUMNS = [
    "observation_time",
    "city_id",
    "city_name",
    "latitude",
    "longitude",
    "temperature_2m",
    "relative_humidity_2m",
    "precipitation",
    "wind_speed_10m",
    "surface_pressure",
    "weather_code",
    "run_id",
    "extracted_at_utc",
]


# ============================================================
# CONNEXION POSTGRESQL
# ============================================================

def create_database_engine():
    """Construit le moteur SQLAlchemy à partir du fichier .env."""

    import os

    required_env = [
        "POSTGRES_DB",
        "POSTGRES_USER",
        "POSTGRES_PASSWORD",
    ]

    missing = [
        variable
        for variable in required_env
        if not os.getenv(variable)
    ]

    if missing:
        raise ValueError(
            f"Variables manquantes dans le fichier .env : {missing}"
        )

    database_url = URL.create(
        drivername="postgresql+psycopg",
        username=os.getenv("POSTGRES_USER"),
        password=os.getenv("POSTGRES_PASSWORD"),
        host=os.getenv("POSTGRES_HOST", "localhost"),
        port=int(os.getenv("POSTGRES_PORT", "5433")),
        database=os.getenv("POSTGRES_DB"),
    )

    return create_engine(
        database_url,
        pool_pre_ping=True,
        connect_args={"connect_timeout": 10},
    )


# ============================================================
# IDENTIFICATION DU FICHIER À CHARGER
# ============================================================

def get_latest_processed_file():
    """Retourne le CSV transformé le plus récent."""

    files = list(
        PROCESSED_DATA_DIR.glob("weather_processed_*.csv")
    )

    if not files:
        raise FileNotFoundError(
            "Aucun fichier CSV transformé trouvé dans data/processed."
        )

    latest_file = max(files, key=lambda file: file.stat().st_mtime)

    logger.info("Fichier sélectionné : %s", latest_file.name)

    return latest_file


# ============================================================
# LECTURE ET VALIDATION DES DONNÉES
# ============================================================

def read_processed_data(file_path: Path):
    """Lit et contrôle le fichier CSV avant son chargement."""

    df = pd.read_csv(file_path)

    missing_columns = [
        column
        for column in REQUIRED_COLUMNS
        if column not in df.columns
    ]

    if missing_columns:
        raise ValueError(
            f"Colonnes manquantes dans le CSV : {missing_columns}"
        )

    if df.empty:
        raise ValueError("Le fichier CSV ne contient aucune observation.")

    # Conversion des dates.
    # observation_time reste naïf et représente l'heure locale Africa/Abidjan.
    df["observation_time"] = pd.to_datetime(
        df["observation_time"],
        errors="coerce",
    )

    # extracted_at_utc est explicitement normalisé en UTC.
    df["extracted_at_utc"] = pd.to_datetime(
        df["extracted_at_utc"],
        errors="coerce",
        utc=True,
    )

    # Colonnes numériques : les valeurs manquantes restent nulles.
    numeric_columns = [
        "latitude",
        "longitude",
        "temperature_2m",
        "relative_humidity_2m",
        "precipitation",
        "wind_speed_10m",
        "surface_pressure",
        "weather_code",
    ]

    for column in numeric_columns:
        df[column] = pd.to_numeric(
            df[column],
            errors="coerce",
        )

    # Colonnes obligatoires.
    if df["city_id"].isna().any():
        raise ValueError("Certaines observations n'ont pas de city_id.")

    if df["observation_time"].isna().any():
        raise ValueError("Certaines dates d'observation sont invalides.")

    if df["extracted_at_utc"].isna().any():
        raise ValueError("Certaines dates d'extraction sont invalides.")

    if df["run_id"].isna().any():
        raise ValueError("Certaines observations n'ont pas de run_id.")

    if df["city_name"].isna().any():
        raise ValueError("Certaines observations n'ont pas de city_name.")

    # Vérification de l'unicité des observations dans le fichier.
    duplicate_count = df.duplicated(
        subset=["city_id", "observation_time"]
    ).sum()

    if duplicate_count:
        raise ValueError(
            f"Le CSV contient {duplicate_count} doublon(s). "
            "Corrige les doublons avant le chargement."
        )

    logger.info(
        "Validation terminée : %s observations prêtes.",
        len(df),
    )

    return df


# ============================================================
# CONVERSION DES VALEURS PYTHON
# ============================================================

def normalize_value(value):
    """Convertit les valeurs Pandas/Numpy en valeurs Python."""

    if pd.isna(value):
        return None

    if isinstance(value, pd.Timestamp):
        return value.to_pydatetime()

    if hasattr(value, "item"):
        return value.item()

    return value


def dataframe_to_records(df):
    """Convertit le DataFrame en liste de dictionnaires."""

    records = df.to_dict(orient="records")

    return [
        {
            key: normalize_value(value)
            for key, value in record.items()
        }
        for record in records
    ]


# ============================================================
# CHARGEMENT DES VILLES
# ============================================================

def load_cities(connection, df):
    """Insère les villes ou actualise leurs informations."""

    cities = (
        df[
            [
                "city_id",
                "city_name",
                "latitude",
                "longitude",
            ]
        ]
        .drop_duplicates(subset=["city_id"])
    )

    city_records = dataframe_to_records(cities)

    query = text("""
        INSERT INTO cities (
            city_id,
            city_name,
            latitude,
            longitude
        )
        VALUES (
            :city_id,
            :city_name,
            :latitude,
            :longitude
        )
        ON CONFLICT (city_id)
        DO UPDATE SET
            city_name = EXCLUDED.city_name,
            latitude = EXCLUDED.latitude,
            longitude = EXCLUDED.longitude;
    """)

    connection.execute(query, city_records)

    logger.info("%s ville(s) insérée(s) ou actualisée(s).", len(cities))


# ============================================================
# CHARGEMENT DES OBSERVATIONS
# ============================================================

def load_observations(connection, df):
    """Charge les observations avec une stratégie UPSERT."""

    observation_columns = [
        "city_id",
        "observation_time",
        "temperature_2m",
        "relative_humidity_2m",
        "precipitation",
        "wind_speed_10m",
        "surface_pressure",
        "weather_code",
        "run_id",
        "extracted_at_utc",
    ]

    records = dataframe_to_records(
        df[observation_columns]
    )

    query = text("""
        INSERT INTO weather_observations (
            city_id,
            observation_time,
            temperature_2m,
            relative_humidity_2m,
            precipitation,
            wind_speed_10m,
            surface_pressure,
            weather_code,
            run_id,
            extracted_at_utc
        )
        VALUES (
            :city_id,
            :observation_time,
            :temperature_2m,
            :relative_humidity_2m,
            :precipitation,
            :wind_speed_10m,
            :surface_pressure,
            :weather_code,
            :run_id,
            :extracted_at_utc
        )
        ON CONFLICT (city_id, observation_time)
        DO UPDATE SET
            temperature_2m = EXCLUDED.temperature_2m,
            relative_humidity_2m = EXCLUDED.relative_humidity_2m,
            precipitation = EXCLUDED.precipitation,
            wind_speed_10m = EXCLUDED.wind_speed_10m,
            surface_pressure = EXCLUDED.surface_pressure,
            weather_code = EXCLUDED.weather_code,
            run_id = EXCLUDED.run_id,
            extracted_at_utc = EXCLUDED.extracted_at_utc,
            loaded_at_utc = CURRENT_TIMESTAMP;
    """)

    connection.execute(query, records)

    logger.info(
        "%s observation(s) insérée(s) ou actualisée(s).",
        len(records),
    )


# ============================================================
# ORCHESTRATION DU CHARGEMENT
# ============================================================

def load_all_data(file_path=None):
    """Exécute le chargement complet dans une transaction."""

    logger.info("=" * 60)
    logger.info("DÉMARRAGE DU CHARGEMENT POSTGRESQL")
    logger.info("=" * 60)

    engine = None

    try:
        if file_path is None:
            file_path = get_latest_processed_file()
        else:
            file_path = Path(file_path)

        df = read_processed_data(file_path)

        engine = create_database_engine()

        # Une seule transaction : si une opération échoue,
        # les insertions de cette exécution sont annulées.
        with engine.begin() as connection:
            load_cities(connection, df)
            load_observations(connection, df)

        report = {
            "status": "SUCCESS",
            "file": str(file_path),
            "observations": len(df),
            "cities": df["city_id"].nunique(),
        }

        logger.info("=" * 60)
        logger.info("RAPPORT DE CHARGEMENT")
        logger.info("Statut : %s", report["status"])
        logger.info("Observations traitées : %s", report["observations"])
        logger.info("Villes traitées : %s", report["cities"])
        logger.info("Fichier : %s", report["file"])
        logger.info("=" * 60)

        return report

    except Exception:
        logger.exception("Échec du chargement PostgreSQL.")
        raise

    finally:
        if engine is not None:
            engine.dispose()


# ============================================================
# POINT D'ENTRÉE
# ============================================================

if __name__ == "__main__":
    try:
        result = load_all_data()

        print("\n========== RAPPORT DE CHARGEMENT ==========")
        print(f"Statut : {result['status']}")
        print(f"Observations : {result['observations']}")
        print(f"Villes : {result['cities']}")
        print(f"Fichier : {result['file']}")
        print("============================================")

    except Exception:
        print(
            "\nLe chargement a échoué. "
            "Consulte logs/loading.log pour le diagnostic."
        )
        sys.exit(1)
