
import json

from pathlib import Path

from tests.conftest import PROJECT_ROOT


EXPECTED_CITIES = [
    "abidjan",
    "yamoussoukro",
    "bouake",
    "daloa",
    "san_pedro",
]


def test_extraction_produces_five_json_files(pipeline_run):
    raw_dir = PROJECT_ROOT / "data" / "raw"

    files = [
        path
        for path in raw_dir.glob("*.json")
        if path.stat().st_mtime >= pipeline_run["started_at"] - 1
    ]

    assert len(files) == 5, (
        f"5 fichiers JSON étaient attendus, {len(files)} trouvés."
    )


def test_extraction_covers_all_cities(pipeline_run):
    raw_dir = PROJECT_ROOT / "data" / "raw"

    files = [
        path
        for path in raw_dir.glob("*.json")
        if path.stat().st_mtime >= pipeline_run["started_at"] - 1
    ]

    filenames = [file.name.lower() for file in files]

    for city in EXPECTED_CITIES:
        assert any(city in filename for filename in filenames), (
            f"Aucun fichier d'extraction trouvé pour {city}."
        )


def test_extracted_json_files_are_valid(pipeline_run):
    raw_dir = PROJECT_ROOT / "data" / "raw"

    files = [
        path
        for path in raw_dir.glob("*.json")
        if path.stat().st_mtime >= pipeline_run["started_at"] - 1
    ]

    assert files, "Aucun fichier JSON n'a été généré."

    for file in files:
        with file.open("r", encoding="utf-8") as json_file:
            data = json.load(json_file)

        assert isinstance(data, dict), (
            f"{file.name} ne contient pas un objet JSON."
        )

        assert data, f"{file.name} est vide."
