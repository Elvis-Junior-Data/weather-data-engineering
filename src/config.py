
from pathlib import Path

# Racine du projet
BASE_DIR = Path(__file__).resolve().parent.parent

# Répertoires de stockage
DATA_DIR = BASE_DIR / "data"
RAW_DATA_DIR = DATA_DIR / "raw"
PROCESSED_DATA_DIR = DATA_DIR / "processed"
LOG_DIR = BASE_DIR / "logs"

# Création des répertoires si nécessaire
for directory in (RAW_DATA_DIR, PROCESSED_DATA_DIR, LOG_DIR):
    directory.mkdir(parents=True, exist_ok=True)


# Configuration Open-Meteo
API_URL = "https://api.open-meteo.com/v1/forecast"

TIMEZONE = "Africa/Abidjan"
FORECAST_DAYS = 1
REQUEST_TIMEOUT = 30

# Variables météorologiques horaires
HOURLY_VARIABLES = [
    "temperature_2m",
    "relative_humidity_2m",
    "precipitation",
    "wind_speed_10m",
    "surface_pressure",
    "weather_code",
]

# Villes ivoiriennes
CITIES = {
    "abidjan": {
        "name": "Abidjan",
        "latitude": 5.3599,
        "longitude": -4.0083,
    },
    "yamoussoukro": {
        "name": "Yamoussoukro",
        "latitude": 6.8276,
        "longitude": -5.2893,
    },
    "bouake": {
        "name": "Bouaké",
        "latitude": 7.6900,
        "longitude": -5.0300,
    },
    "daloa": {
        "name": "Daloa",
        "latitude": 6.8774,
        "longitude": -6.4502,
    },
    "san_pedro": {
        "name": "San Pedro",
        "latitude": 4.7485,
        "longitude": -6.6363,
    },
}
