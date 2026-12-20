
import logging
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

from src.config import BASE_DIR, CITIES, LOG_DIR, PROCESSED_DATA_DIR
from src.extract import extract_all_cities
from src.transform import transform_all_data
from src.load import load_all_data


# ============================================================
# CONFIGURATION DU LOGGER
# ============================================================

LOG_DIR.mkdir(parents=True, exist_ok=True)

logger = logging.getLogger("weather_pipeline")
logger.setLevel(logging.INFO)
logger.propagate = False

if not logger.handlers:
    formatter = logging.Formatter(
        "%(asctime)s | %(levelname)s | %(message)s"
    )

    console_handler = logging.StreamHandler()
    console_handler.setFormatter(formatter)

    file_handler = logging.FileHandler(
        LOG_DIR / "pipeline.log",
        encoding="utf-8",
    )
    file_handler.setFormatter(formatter)

    logger.addHandler(console_handler)
    logger.addHandler(file_handler)


# ============================================================
# IDENTIFICATION DU FICHIER TRANSFORMÉ
# ============================================================

def get_new_processed_file(previous_files):
    """
    Identifie le CSV créé ou modifié pendant la transformation.

    previous_files contient les fichiers et leurs dates de
    modification avant le lancement de transform_all_data().
    """

    current_files = list(
        PROCESSED_DATA_DIR.glob("weather_processed_*.csv")
    )

    changed_files = []

    for file_path in current_files:
        resolved_path = file_path.resolve()
        current_mtime = file_path.stat().st_mtime_ns

        previous_mtime = previous_files.get(resolved_path)

        if previous_mtime is None or current_mtime > previous_mtime:
            changed_files.append(file_path)

    if not changed_files:
        raise RuntimeError(
            "Aucun nouveau fichier CSV n'a été créé "
            "ou modifié pendant la transformation."
        )

    return max(
        changed_files,
        key=lambda file: file.stat().st_mtime_ns,
    )


# ============================================================
# VALIDATION DES EXTRACTIONS
# ============================================================

def validate_extraction_results(extraction_results):
    """
    Vérifie que les cinq villes ont été correctement extraites
    et que leurs fichiers JSON existent.
    """

    expected_cities = len(CITIES)

    if not extraction_results:
        raise RuntimeError(
            "L'extraction n'a retourné aucun résultat."
        )

    if len(extraction_results) != expected_cities:
        raise RuntimeError(
            f"Nombre de résultats inattendu : "
            f"{len(extraction_results)}/{expected_cities}."
        )

    run_ids = set()
    failed_cities = []

    for result in extraction_results:
        city_name = result.get("city", "Ville inconnue")
        raw_file = result.get("file")

        if not raw_file:
            failed_cities.append(city_name)
            continue

        file_path = Path(raw_file)

        if not file_path.exists():
            failed_cities.append(city_name)
            continue

        # Le run_id est la dernière partie du nom du fichier.
        # Exemple : abidjan_20261220T122258Z.json
        run_id = file_path.stem.rsplit("_", 1)[-1]
        run_ids.add(run_id)

    if failed_cities:
        raise RuntimeError(
            "Extraction incomplète. Fichier absent pour : "
            + ", ".join(failed_cities)
        )

    if len(run_ids) != 1:
        raise RuntimeError(
            "Les fichiers JSON ne possèdent pas un identifiant "
            "d'exécution commun."
        )

    run_id = next(iter(run_ids))

    logger.info(
        "Extraction validée : %s/%s villes.",
        len(extraction_results),
        expected_cities,
    )
    logger.info("Identifiant d'extraction : %s", run_id)

    return run_id


# ============================================================
# ORCHESTRATION GLOBALE
# ============================================================

def run_pipeline():
    """
    Exécute successivement :
    1. Extraction
    2. Transformation
    3. Chargement PostgreSQL
    """

    pipeline_start = time.perf_counter()

    pipeline_started_at = datetime.now(
        timezone.utc
    ).isoformat()

    logger.info("=" * 65)
    logger.info("DÉMARRAGE DU PIPELINE MÉTÉOROLOGIQUE")
    logger.info("Début UTC : %s", pipeline_started_at)
    logger.info("=" * 65)

    try:
        # ----------------------------------------------------
        # ÉTAPE 1 : EXTRACTION
        # ----------------------------------------------------

        logger.info("[1/3] DÉMARRAGE DE L'EXTRACTION")

        extraction_results = extract_all_cities()

        run_id = validate_extraction_results(
            extraction_results
        )

        logger.info("[1/3] EXTRACTION TERMINÉE AVEC SUCCÈS")

        # ----------------------------------------------------
        # ÉTAPE 2 : TRANSFORMATION
        # ----------------------------------------------------

        logger.info("[2/3] DÉMARRAGE DE LA TRANSFORMATION")

        # On mémorise les CSV existants pour identifier
        # précisément celui produit par cette exécution.
        previous_files = {
            file_path.resolve(): file_path.stat().st_mtime_ns
            for file_path in PROCESSED_DATA_DIR.glob(
                "weather_processed_*.csv"
            )
        }

        transformed_df = transform_all_data()

        if transformed_df is None or transformed_df.empty:
            raise RuntimeError(
                "La transformation n'a produit aucune observation."
            )

        processed_file = get_new_processed_file(
            previous_files
        )

        logger.info(
            "Fichier transformé : %s",
            processed_file.name,
        )
        logger.info(
            "Observations transformées : %s",
            len(transformed_df),
        )
        logger.info("[2/3] TRANSFORMATION TERMINÉE AVEC SUCCÈS")

        # ----------------------------------------------------
        # ÉTAPE 3 : CHARGEMENT POSTGRESQL
        # ----------------------------------------------------

        logger.info("[3/3] DÉMARRAGE DU CHARGEMENT")

        # On transmet explicitement le CSV de cette exécution.
        load_report = load_all_data(
            file_path=processed_file
        )

        if load_report.get("status") != "SUCCESS":
            raise RuntimeError(
                "Le chargement PostgreSQL n'a pas été confirmé."
            )

        logger.info("[3/3] CHARGEMENT TERMINÉ AVEC SUCCÈS")

        # ----------------------------------------------------
        # RAPPORT FINAL
        # ----------------------------------------------------

        duration = time.perf_counter() - pipeline_start

        report = {
            "status": "SUCCESS",
            "run_id": run_id,
            "cities": load_report["cities"],
            "observations": load_report["observations"],
            "processed_file": str(processed_file),
            "duration_seconds": round(duration, 2),
        }

        logger.info("=" * 65)
        logger.info("PIPELINE TERMINÉ AVEC SUCCÈS")
        logger.info("Identifiant : %s", report["run_id"])
        logger.info("Villes : %s", report["cities"])
        logger.info("Observations : %s", report["observations"])
        logger.info(
            "Durée : %s secondes",
            report["duration_seconds"],
        )
        logger.info("=" * 65)

        return report

    except Exception:
        duration = time.perf_counter() - pipeline_start

        logger.exception(
            "ÉCHEC DU PIPELINE APRÈS %.2f SECONDES.",
            duration,
        )

        raise


# ============================================================
# POINT D'ENTRÉE
# ============================================================

def main():
    try:
        report = run_pipeline()

        print("\n")
        print("=" * 55)
        print("       RAPPORT FINAL DU PIPELINE MÉTÉO")
        print("=" * 55)
        print(f"Statut       : {report['status']}")
        print(f"Run ID       : {report['run_id']}")
        print(f"Villes       : {report['cities']}")
        print(f"Observations : {report['observations']}")
        print(f"Durée        : {report['duration_seconds']} secondes")
        print(f"Fichier CSV  : {report['processed_file']}")
        print("=" * 55)

        return 0

    except Exception as error:
        print("\nÉCHEC DU PIPELINE")
        print(f"Erreur : {error}")
        print("Consulte logs/pipeline.log pour le diagnostic.")

        return 1


if __name__ == "__main__":
    sys.exit(main())
