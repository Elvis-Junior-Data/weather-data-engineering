
import json
import logging

from datetime import datetime, timezone
from pathlib import Path

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

from src.config import (
    API_URL,
    CITIES,
    FORECAST_DAYS,
    HOURLY_VARIABLES,
    RAW_DATA_DIR,
    REQUEST_TIMEOUT,
    TIMEZONE,
    LOG_DIR,
)


# ============================================================
# 1. CONFIGURATION DES LOGS
# ============================================================

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s",
    handlers=[
        logging.FileHandler(
            LOG_DIR / "extraction.log",
            encoding="utf-8"
        ),
        logging.StreamHandler(),
    ],
)

logger = logging.getLogger(__name__)


# ============================================================
# 2. CONFIGURATION DE LA SESSION HTTP
# ============================================================

def create_session():
    """
    Crée une session HTTP avec une stratégie de nouvelles tentatives.
    """

    session = requests.Session()

    retry_strategy = Retry(
        total=3,
        connect=3,
        read=3,
        backoff_factor=1,
        status_forcelist=[429, 500, 502, 503, 504],
        allowed_methods=["GET"],
    )

    adapter = HTTPAdapter(max_retries=retry_strategy)

    session.mount("https://", adapter)
    session.mount("http://", adapter)

    session.headers.update({
        "User-Agent": "WeatherDataEngineering/1.0"
    })

    return session


# ============================================================
# 3. EXTRACTION DES DONNEES D'UNE VILLE
# ============================================================

def extract_city_weather(session, city_id, city_info):
    """
    Récupère les données météorologiques horaires d'une ville.
    """

    params = {
        "latitude": city_info["latitude"],
        "longitude": city_info["longitude"],
        "hourly": ",".join(HOURLY_VARIABLES),
        "forecast_days": FORECAST_DAYS,
        "timezone": TIMEZONE,
    }

    logger.info(
        "Début extraction : %s",
        city_info["name"]
    )

    try:
        response = session.get(
            API_URL,
            params=params,
            timeout=REQUEST_TIMEOUT,
        )

        response.raise_for_status()

        api_data = response.json()

        # Vérification minimale de la réponse
        if "hourly" not in api_data:
            raise ValueError(
                "La réponse API ne contient pas de données horaires."
            )

        hourly_data = api_data["hourly"]

        if not hourly_data.get("time"):
            raise ValueError(
                "Aucune observation horaire retournée."
            )

        # Vérification de la cohérence des tableaux
        observation_count = len(hourly_data["time"])

        for variable in HOURLY_VARIABLES:
            if variable not in hourly_data:
                raise ValueError(
                    f"Variable absente de la réponse : {variable}"
                )

            if len(hourly_data[variable]) != observation_count:
                raise ValueError(
                    f"Nombre d'observations incohérent : {variable}"
                )

        logger.info(
            "%s : %s observations récupérées.",
            city_info["name"],
            observation_count,
        )

        return api_data

    except requests.exceptions.RequestException:
        logger.exception(
            "Erreur HTTP lors de l'extraction de %s",
            city_info["name"],
        )
        return None

    except (ValueError, KeyError):
        logger.exception(
            "Erreur de validation des données de %s",
            city_info["name"],
        )
        return None


# ============================================================
# 4. SAUVEGARDE DES DONNEES BRUTES
# ============================================================

def save_raw_data(city_id, city_info, api_data, run_id):
    """
    Sauvegarde la réponse API au format JSON.
    """

    output = {
        "metadata": {
            "city_id": city_id,
            "city_name": city_info["name"],
            "latitude": city_info["latitude"],
            "longitude": city_info["longitude"],
            "source": "Open-Meteo API",
            "extracted_at_utc": datetime.now(
                timezone.utc
            ).isoformat(),
            "run_id": run_id,
        },
        "api_response": api_data,
    }

    filename = f"{city_id}_{run_id}.json"
    file_path = RAW_DATA_DIR / filename

    with file_path.open("w", encoding="utf-8") as file:
        json.dump(
            output,
            file,
            ensure_ascii=False,
            indent=4,
        )

    logger.info(
        "Données sauvegardées : %s",
        file_path.name,
    )

    return file_path


# ============================================================
# 5. EXECUTION DE L'EXTRACTION COMPLETE
# ============================================================

def extract_all_cities():
    """
    Exécute l'extraction pour toutes les villes configurées.
    """

    session = create_session()

    run_id = datetime.now(
        timezone.utc
    ).strftime("%Y%m%dT%H%M%SZ")

    results = []

    try:
        for city_id, city_info in CITIES.items():

            api_data = extract_city_weather(
                session,
                city_id,
                city_info,
            )

            if api_data is None:
                results.append({
                    "city": city_info["name"],
                    "status": "FAILED",
                    "file": None,
                })
                continue

            try:
                file_path = save_raw_data(
                    city_id,
                    city_info,
                    api_data,
                    run_id,
                )

                results.append({
                    "city": city_info["name"],
                    "status": "SUCCESS",
                    "file": str(file_path),
                })

            except OSError:
                logger.exception(
                    "Erreur de sauvegarde pour %s",
                    city_info["name"],
                )

                results.append({
                    "city": city_info["name"],
                    "status": "FAILED",
                    "file": None,
                })

    finally:
        session.close()

    successful = sum(
        result["status"] == "SUCCESS"
        for result in results
    )

    failed = len(results) - successful

    logger.info(
        "Extraction terminée : %s succès, %s échecs.",
        successful,
        failed,
    )

    return results


# ============================================================
# 6. POINT D'ENTREE
# ============================================================

if __name__ == "__main__":

    extraction_results = extract_all_cities()

    print("\n========== RAPPORT D'EXTRACTION ==========")

    for result in extraction_results:
        print(
            f"{result['city']} | "
            f"{result['status']} | "
            f"{result['file']}"
        )

    print("==========================================")
