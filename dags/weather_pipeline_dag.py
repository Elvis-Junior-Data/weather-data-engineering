
from datetime import timedelta
from pathlib import Path
import os

import pendulum
import psycopg

from airflow import DAG
from airflow.providers.standard.operators.python import PythonOperator


PROJECT_ROOT = Path("/opt/airflow/project")
RAW_DIR = PROJECT_ROOT / "data" / "raw"
PROCESSED_DIR = PROJECT_ROOT / "data" / "processed"


def extract_weather_data():
    """Exécute l'extraction pour les cinq villes."""
    import sys

    sys.path.insert(0, str(PROJECT_ROOT))

    from src.extract import extract_all_cities

    results = extract_all_cities()

    if not results:
        raise RuntimeError("L'extraction n'a produit aucun résultat.")

    json_files = list(RAW_DIR.glob("*.json"))

    if not json_files:
        raise RuntimeError("Aucun fichier JSON généré.")

    print(f"Extraction terminée : {len(json_files)} fichiers JSON disponibles.")


def transform_weather_data():
    """Transforme les fichiers JSON et identifie le nouveau CSV."""
    import sys

    sys.path.insert(0, str(PROJECT_ROOT))

    from src.transform import transform_all_data

    before = {
        file.name: file.stat().st_mtime_ns
        for file in PROCESSED_DIR.glob("*.csv")
    }

    transform_all_data()

    after = list(PROCESSED_DIR.glob("*.csv"))

    changed_files = [
        file for file in after
        if (
            file.name not in before
            or file.stat().st_mtime_ns != before[file.name]
        )
    ]

    if not changed_files:
        raise RuntimeError(
            "La transformation n'a produit aucun nouveau fichier CSV."
        )

    processed_file = max(
        changed_files,
        key=lambda file: file.stat().st_mtime_ns
    )

    print(f"Fichier transformé : {processed_file}")

    return str(processed_file)


def load_weather_data(**context):
    """Charge dans PostgreSQL le CSV produit par la transformation."""
    import sys

    sys.path.insert(0, str(PROJECT_ROOT))

    from src.load import load_all_data

    processed_file = context["ti"].xcom_pull(
        task_ids="transform_weather_data"
    )

    if not processed_file or not Path(processed_file).exists():
        raise FileNotFoundError(
            "Le fichier CSV transmis par la transformation est introuvable."
        )

    load_all_data(file_path=processed_file)

    print(f"Chargement terminé : {processed_file}")


def validate_weather_data():
    """Vérifie les données réellement enregistrées dans PostgreSQL."""

    connection = psycopg.connect(
        host=os.environ["POSTGRES_HOST"],
        port=os.environ["POSTGRES_PORT"],
        dbname=os.environ["POSTGRES_DB"],
        user=os.environ["POSTGRES_USER"],
        password=os.environ["POSTGRES_PASSWORD"],
    )

    try:
        with connection.cursor() as cursor:

            cursor.execute("SELECT COUNT(*) FROM cities;")
            city_count = cursor.fetchone()[0]

            cursor.execute(
                "SELECT COUNT(*) FROM weather_observations;"
            )
            observation_count = cursor.fetchone()[0]

            cursor.execute("""
                SELECT
                    COUNT(*),
                    COUNT(DISTINCT (city_id, observation_time))
                FROM weather_observations;
            """)
            total, unique_total = cursor.fetchone()

            cursor.execute("""
                SELECT COUNT(*)
                FROM cities AS c
                LEFT JOIN weather_observations AS w
                    ON c.city_id = w.city_id
                GROUP BY c.city_id
                HAVING COUNT(w.observation_id) < 24;
            """)
            cities_with_insufficient_data = cursor.fetchall()

        assert city_count == 5, (
            f"5 villes attendues, {city_count} trouvées."
        )

        assert observation_count >= 120, (
            f"Au moins 120 observations attendues, "
            f"{observation_count} trouvées."
        )

        assert total == unique_total, (
            "Des observations dupliquées ont été détectées."
        )

        assert not cities_with_insufficient_data, (
            "Certaines villes ont moins de 24 observations."
        )

        print("VALIDATION POSTGRESQL : SUCCESS")
        print(f"Villes : {city_count}")
        print(f"Observations : {observation_count}")

    finally:
        connection.close()


default_args = {
    "owner": "weather-data-engineering",
    "depends_on_past": False,
    "retries": 2,
    "retry_delay": timedelta(minutes=2),
}

with DAG(
    dag_id="weather_pipeline_cote_ivoire",
    description=(
        "Pipeline meteorologique : extraction, transformation, "
        "chargement et validation PostgreSQL."
    ),
    default_args=default_args,
    start_date=pendulum.datetime(
        2026, 12, 20, tz="Africa/Abidjan"
    ),
    schedule="0 1 * * *",
    catchup=False,
    max_active_runs=1,
    tags=["weather", "cote-ivoire", "data-engineering"],
) as dag:

    extract_task = PythonOperator(
        task_id="extract_weather_data",
        python_callable=extract_weather_data,
    )

    transform_task = PythonOperator(
        task_id="transform_weather_data",
        python_callable=transform_weather_data,
    )

    load_task = PythonOperator(
        task_id="load_weather_data",
        python_callable=load_weather_data,
    )

    validate_task = PythonOperator(
        task_id="validate_weather_data",
        python_callable=validate_weather_data,
    )

    extract_task >> transform_task >> load_task >> validate_task
