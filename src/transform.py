
import json
import logging
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

from src.config import RAW_DATA_DIR, PROCESSED_DATA_DIR


# ============================================================
# CONFIGURATION
# ============================================================

EXPECTED_VARIABLES = [
    "temperature_2m",
    "relative_humidity_2m",
    "precipitation",
    "wind_speed_10m",
    "surface_pressure",
    "weather_code",
]

OUTPUT_COLUMNS = [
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
# LOGGING
# ============================================================

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s",
    handlers=[
        logging.StreamHandler(),
        logging.FileHandler(
            Path(__file__).resolve().parent.parent
            / "logs"
            / "transformation.log",
            encoding="utf-8",
        ),
    ],
)

logger = logging.getLogger(__name__)


# ============================================================
# LECTURE ET VALIDATION DES FICHIERS JSON
# ============================================================

def read_raw_file(file_path: Path) -> pd.DataFrame:
    """
    Lit un fichier JSON brut et construit un DataFrame
    contenant les observations horaires d'une ville.
    """

    with file_path.open("r", encoding="utf-8") as file:
        raw_data = json.load(file)

    metadata = raw_data.get("metadata")
    api_response = raw_data.get("api_response")

    if not isinstance(metadata, dict):
        raise ValueError("Métadonnées absentes ou invalides.")

    if not isinstance(api_response, dict):
        raise ValueError("Réponse API absente ou invalide.")

    hourly = api_response.get("hourly")

    if not isinstance(hourly, dict):
        raise ValueError("Données horaires absentes ou invalides.")

    # Vérification de la présence des variables attendues
    missing_variables = [
        variable
        for variable in EXPECTED_VARIABLES
        if variable not in hourly
    ]

    if missing_variables:
        raise ValueError(
            f"Variables manquantes : {missing_variables}"
        )

    if "time" not in hourly:
        raise ValueError("La variable 'time' est absente.")

    # Vérification de la cohérence des dimensions
    observation_count = len(hourly["time"])

    if observation_count == 0:
        raise ValueError("Aucune observation disponible.")

    for variable in EXPECTED_VARIABLES:
        if len(hourly[variable]) != observation_count:
            raise ValueError(
                f"Dimensions incohérentes pour {variable}."
            )

    # Construction du DataFrame
    data = {
        "observation_time": hourly["time"],
        "city_id": metadata["city_id"],
        "city_name": metadata["city_name"],
        "latitude": metadata["latitude"],
        "longitude": metadata["longitude"],
        "run_id": metadata["run_id"],
        "extracted_at_utc": metadata["extracted_at_utc"],
    }

    for variable in EXPECTED_VARIABLES:
        data[variable] = hourly[variable]

    df = pd.DataFrame(data)

    logger.info(
        "%s : %s observations chargées.",
        metadata["city_name"],
        len(df),
    )

    return df


# ============================================================
# CHARGEMENT DE TOUS LES FICHIERS BRUTS
# ============================================================

def load_raw_data() -> pd.DataFrame:
    """
    Parcourt les fichiers JSON du dossier raw et combine
    les observations dans un DataFrame unique.
    """

    raw_files = sorted(RAW_DATA_DIR.glob("*.json"))

    if not raw_files:
        raise FileNotFoundError(
            f"Aucun fichier JSON trouvé dans {RAW_DATA_DIR}."
        )

    dataframes = []
    failed_files = []

    logger.info(
        "%s fichier(s) JSON détecté(s).",
        len(raw_files),
    )

    for file_path in raw_files:
        try:
            df = read_raw_file(file_path)
            dataframes.append(df)

        except Exception as error:
            failed_files.append(file_path.name)

            logger.exception(
                "Erreur pendant la lecture de %s : %s",
                file_path.name,
                error,
            )

    if not dataframes:
        raise RuntimeError(
            "Aucun fichier brut n'a pu être transformé."
        )

    combined_df = pd.concat(
        dataframes,
        ignore_index=True,
    )

    logger.info(
        "Total des observations chargées : %s",
        len(combined_df),
    )

    if failed_files:
        logger.warning(
            "%s fichier(s) ignoré(s) : %s",
            len(failed_files),
            ", ".join(failed_files),
        )

    return combined_df


# ============================================================
# NETTOYAGE ET CONVERSION DES TYPES
# ============================================================

def clean_data(df: pd.DataFrame) -> pd.DataFrame:
    """
    Nettoie les données et convertit les colonnes
    dans les types appropriés.
    """

    df = df.copy()

    # Conversion des dates.
    # observation_time représente l'heure locale d'Abidjan,
    # sans décalage horaire (UTC+0).
    df["observation_time"] = pd.to_datetime(
        df["observation_time"],
        errors="coerce",
    )

    # extracted_at_utc est un instant d'extraction en UTC.
    df["extracted_at_utc"] = pd.to_datetime(
        df["extracted_at_utc"],
        errors="coerce",
        utc=True,
    )

    # Conversion des coordonnées
    for column in ["latitude", "longitude"]:
        df[column] = pd.to_numeric(
            df[column],
            errors="coerce",
        )

    # Conversion des variables météorologiques
    numeric_columns = [
        "temperature_2m",
        "relative_humidity_2m",
        "precipitation",
        "wind_speed_10m",
        "surface_pressure",
    ]

    for column in numeric_columns:
        df[column] = pd.to_numeric(
            df[column],
            errors="coerce",
        )

    # Le code météo est un entier nullable.
    df["weather_code"] = pd.to_numeric(
        df["weather_code"],
        errors="coerce",
    ).astype("Int64")

    # Nettoyage des identifiants textuels
    for column in ["city_id", "city_name", "run_id"]:
        df[column] = df[column].astype("string").str.strip()

    # Suppression des lignes sans identifiant ou date
    initial_count = len(df)

    df = df.dropna(
        subset=["city_id", "observation_time"]
    )

    removed_count = initial_count - len(df)

    if removed_count:
        logger.warning(
            "%s ligne(s) supprimée(s) : ville ou date manquante.",
            removed_count,
        )

    return df


# ============================================================
# CONTROLES DE QUALITE
# ============================================================

def check_data_quality(df: pd.DataFrame) -> None:
    """
    Vérifie certaines règles de cohérence physique.
    Les valeurs suspectes sont signalées dans les logs,
    mais ne sont pas supprimées automatiquement.
    """

    quality_rules = {
        "temperature_2m": (-90, 65),
        "relative_humidity_2m": (0, 100),
        "precipitation": (0, None),
        "wind_speed_10m": (0, None),
        "surface_pressure": (800, 1100),
    }

    for column, (minimum, maximum) in quality_rules.items():

        invalid_mask = pd.Series(
            False,
            index=df.index,
        )

        if minimum is not None:
            invalid_mask |= df[column].notna() & (
                df[column] < minimum
            )

        if maximum is not None:
            invalid_mask |= df[column].notna() & (
                df[column] > maximum
            )

        invalid_count = int(invalid_mask.sum())

        if invalid_count:
            logger.warning(
                "%s : %s valeur(s) hors plage indicative.",
                column,
                invalid_count,
            )

    missing_values = df.isna().sum()
    missing_values = missing_values[missing_values > 0]

    if not missing_values.empty:
        logger.warning(
            "Valeurs manquantes détectées : %s",
            missing_values.to_dict(),
        )

    logger.info(
        "Contrôle qualité terminé : %s lignes.",
        len(df),
    )


# ============================================================
# DEDUPLICATION
# ============================================================

def remove_duplicates(df: pd.DataFrame) -> pd.DataFrame:
    """
    Conserve une seule observation par ville et par heure.
    En cas de doublon, conserve l'extraction la plus récente.
    """

    initial_count = len(df)

    df = df.sort_values(
        by=[
            "extracted_at_utc",
            "run_id",
        ],
        na_position="first",
        kind="stable",
    )

    df = df.drop_duplicates(
        subset=["city_id", "observation_time"],
        keep="last",
    )

    removed_count = initial_count - len(df)

    logger.info(
        "%s doublon(s) supprimé(s).",
        removed_count,
    )

    return df.reset_index(drop=True)


# ============================================================
# EXPORT DES DONNEES TRANSFORMEES
# ============================================================

def save_processed_data(df: pd.DataFrame) -> Path:
    """
    Enregistre le DataFrame transformé au format CSV.
    """

    run_timestamp = datetime.now(
        timezone.utc
    ).strftime("%Y%m%dT%H%M%SZ")

    output_file = (
        PROCESSED_DATA_DIR
        / f"weather_processed_{run_timestamp}.csv"
    )

    df.to_csv(
        output_file,
        index=False,
        encoding="utf-8",
        date_format="%Y-%m-%d %H:%M:%S",
    )

    logger.info(
        "Fichier transformé enregistré : %s",
        output_file,
    )

    return output_file


# ============================================================
# PIPELINE DE TRANSFORMATION
# ============================================================

def transform_all_data() -> pd.DataFrame:
    """
    Exécute l'ensemble du processus de transformation.
    """

    logger.info("=" * 60)
    logger.info("DEMARRAGE DE LA TRANSFORMATION")
    logger.info("=" * 60)

    # 1. Chargement
    df = load_raw_data()

    # 2. Nettoyage
    df = clean_data(df)

    if df.empty:
        raise RuntimeError(
            "Aucune observation valide après nettoyage."
        )

    # 3. Contrôle qualité
    check_data_quality(df)

    # 4. Déduplication
    df = remove_duplicates(df)

    # 5. Réorganisation des colonnes
    df = df[OUTPUT_COLUMNS]

    # 6. Tri final
    df = df.sort_values(
        by=["city_id", "observation_time"]
    ).reset_index(drop=True)

    # 7. Export
    output_file = save_processed_data(df)

    # Rapport de transformation
    logger.info("=" * 60)
    logger.info("RAPPORT DE TRANSFORMATION")
    logger.info("Nombre total de lignes : %s", len(df))
    logger.info(
        "Nombre de villes : %s",
        df["city_id"].nunique(),
    )
    logger.info(
        "Période couverte : %s à %s",
        df["observation_time"].min(),
        df["observation_time"].max(),
    )
    logger.info("Fichier généré : %s", output_file)
    logger.info("=" * 60)

    return df


# ============================================================
# POINT D'ENTREE
# ============================================================

if __name__ == "__main__":

    transformed_df = transform_all_data()

    print("\n========== RAPPORT DE TRANSFORMATION ==========")
    print(f"Nombre de lignes : {len(transformed_df)}")
    print(
        "Nombre de villes : "
        f"{transformed_df['city_id'].nunique()}"
    )

    print("\nObservations par ville :")
    print(
        transformed_df.groupby("city_name")
        .size()
        .to_string()
    )

    print("\nAperçu des données :")
    print(transformed_df.head(10).to_string(index=False))

    print("================================================")
