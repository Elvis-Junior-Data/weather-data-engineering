
import pandas as pd

from tests.conftest import PROJECT_ROOT


REQUIRED_COLUMNS = {
    "city_id",
    "city_name",
    "observation_time",
    "temperature_2m",
    "relative_humidity_2m",
    "precipitation",
    "wind_speed_10m",
    "surface_pressure",
    "weather_code",
}


def get_latest_csv(started_at):
    processed_dir = PROJECT_ROOT / "data" / "processed"

    files = [
        path
        for path in processed_dir.glob("*.csv")
        if path.stat().st_mtime >= started_at - 1
    ]

    assert files, "Aucun nouveau fichier CSV n'a été produit."

    return max(files, key=lambda path: path.stat().st_mtime)


def test_transformation_produces_csv(pipeline_run):
    csv_file = get_latest_csv(pipeline_run["started_at"])

    assert csv_file.exists()
    assert csv_file.stat().st_size > 0


def test_csv_contains_required_columns(pipeline_run):
    csv_file = get_latest_csv(pipeline_run["started_at"])
    df = pd.read_csv(csv_file)

    missing_columns = REQUIRED_COLUMNS - set(df.columns)

    assert not missing_columns, (
        f"Colonnes manquantes dans le CSV : {missing_columns}"
    )


def test_csv_contains_five_cities(pipeline_run):
    csv_file = get_latest_csv(pipeline_run["started_at"])
    df = pd.read_csv(csv_file)

    assert df["city_id"].nunique() == 5
    assert df["city_name"].nunique() == 5


def test_csv_contains_120_observations(pipeline_run):
    csv_file = get_latest_csv(pipeline_run["started_at"])
    df = pd.read_csv(csv_file)

    assert len(df) == 120, (
        f"120 observations attendues, {len(df)} trouvées."
    )


def test_csv_has_no_duplicate_observations(pipeline_run):
    csv_file = get_latest_csv(pipeline_run["started_at"])
    df = pd.read_csv(csv_file)

    duplicates = df.duplicated(
        subset=["city_id", "observation_time"]
    )

    assert not duplicates.any(), (
        f"{duplicates.sum()} doublons détectés."
    )


def test_csv_has_no_missing_required_values(pipeline_run):
    csv_file = get_latest_csv(pipeline_run["started_at"])
    df = pd.read_csv(csv_file)

    columns_to_check = [
        "city_id",
        "city_name",
        "observation_time",
        "temperature_2m",
        "relative_humidity_2m",
        "precipitation",
        "wind_speed_10m",
        "surface_pressure",
        "weather_code",
    ]

    assert not df[columns_to_check].isnull().any().any(), (
        "Des valeurs manquantes ont été détectées."
    )
