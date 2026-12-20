
# Weather Data Engineering Pipeline – Côte d'Ivoire

Pipeline de collecte, de transformation, de stockage et de visualisation de données météorologiques pour cinq villes de Côte d'Ivoire.

## Présentation du projet

Ce projet consiste à concevoir un pipeline Data Engineering automatisé permettant de collecter des prévisions météorologiques horaires, de les transformer, de les stocker dans une base de données relationnelle et de les exploiter à travers des analyses et un tableau de bord interactif.

Les données proviennent de l'API Open-Meteo Forecast.

### Villes couvertes

- Abidjan
- Yamoussoukro
- Bouaké
- Daloa
- San Pedro

### Variables météorologiques collectées

- Température à 2 mètres
- Humidité relative
- Précipitations
- Vitesse du vent à 10 mètres
- Pression atmosphérique
- Code météorologique

## Architecture technique

```mermaid
flowchart TD
    A[Open-Meteo API] --> B[Extraction - Python / Requests]
    B --> C[Données brutes JSON]
    C --> D[Transformation - Pandas]
    D --> E[Données traitées CSV]
    E --> F[Chargement - SQLAlchemy / Psycopg]
    F --> G[(PostgreSQL 17)]
    G --> H[Analyses SQL]
    G --> I[Metabase]
    J[Apache Airflow] --> B
    J --> D
    J --> F
    J --> K[Validation des données]
```

### Technologies utilisées

| Domaine | Technologies |
|---|---|
| Extraction | Python, Requests |
| Transformation | Pandas |
| Base de données | PostgreSQL 17 |
| Connexion SQL | SQLAlchemy, Psycopg 3 |
| Orchestration | Apache Airflow 3.4.1 |
| Conteneurisation | Docker, Docker Compose |
| Visualisation | Metabase 0.66.1 |
| Tests | Pytest |
| Analyses | SQL |

## Fonctionnement du pipeline

Le pipeline suit une architecture ETL (Extract, Transform, Load).

### 1. Extraction

- Interrogation de l'API Open-Meteo.
- Collecte des prévisions horaires pour les cinq villes.
- Gestion des erreurs HTTP et des nouvelles tentatives.
- Enregistrement des données brutes au format JSON.
- Ajout de métadonnées d'extraction et d'identification des exécutions.

### 2. Transformation

- Lecture des fichiers JSON.
- Consolidation des données dans un DataFrame Pandas.
- Vérification de la qualité et des types de données.
- Gestion des valeurs manquantes.
- Suppression des doublons.
- Export des données transformées au format CSV.

### 3. Chargement

- Connexion à PostgreSQL.
- Insertion et mise à jour des observations.
- Gestion des conflits à partir de la clé unique ville/date d'observation.
- Transactions SQL pour sécuriser les chargements.

Le mécanisme d'upsert permet de relancer le pipeline sans multiplier les observations déjà présentes.

## Orchestration avec Apache Airflow

Le pipeline est orchestré par un DAG nommé :

`weather_pipeline_cote_ivoire`

Il comprend quatre tâches :

1. `extract_weather_data`
2. `transform_weather_data`
3. `load_weather_data`
4. `validate_weather_data`

La planification est quotidienne à 01h00, selon le fuseau horaire `Africa/Abidjan`.

Les exécutions peuvent également être déclenchées manuellement depuis l'interface Airflow.

## Stockage et modélisation des données

La base PostgreSQL repose principalement sur deux tables :

- `cities` : informations sur les villes et leurs coordonnées géographiques.
- `weather_observations` : observations météorologiques horaires associées aux villes.

Une contrainte d'unicité sur le couple ville/date garantit l'absence de doublons dans les observations.

Le schéma de la base est disponible dans `sql/schema.sql`.

Les requêtes d'analyse sont disponibles dans `sql/analytics.sql`.

## Analyse et visualisation avec Metabase

Metabase est connecté à PostgreSQL pour exploiter les données collectées.

Les analyses réalisées comprennent notamment :

- Synthèse météorologique par ville.
- Indicateurs globaux de température, d'humidité, de précipitations et de vent.
- Évolution horaire des températures.
- Comparaison des précipitations entre les villes.
- Analyse descriptive des précipitations.

Le tableau de bord permet de suivre les principaux indicateurs météorologiques.

## Structure du projet

```text
weather-data-engineering/
│
├── dags/
│   └── weather_pipeline_dag.py
│
├── data/
│   ├── raw/
│   └── processed/
│
├── logs/
│
├── plugins/
│
├── reports/
│
├── sql/
│   ├── schema.sql
│   └── analytics.sql
│
├── src/
│   ├── config.py
│   ├── extract.py
│   ├── transform.py
│   ├── load.py
│   └── pipeline.py
│
├── tests/
│   ├── conftest.py
│   ├── test_extract.py
│   ├── test_transform.py
│   ├── test_load.py
│   └── test_pipeline.py
│
├── .env.example
├── .gitignore
├── Dockerfile
├── docker-compose.yml
├── requirements.txt
└── README.md
```

## Installation et exécution

### Prérequis

- Python 3.12 ou version compatible avec les dépendances du projet.
- Docker Engine.
- Docker Compose.
- Git.

### 1. Cloner le dépôt

```bash
git clone <URL_DU_DEPOT>
cd weather-data-engineering
```

### 2. Configurer les variables d'environnement

Copier le fichier d'exemple :

```bash
cp .env.example .env
```

Modifier ensuite les valeurs dans `.env` selon ton environnement.

### 3. Construire et démarrer les services

```bash
docker compose up -d --build
```

Cette commande démarre PostgreSQL, Airflow et Metabase.

### 4. Initialiser le schéma PostgreSQL

Appliquer le script SQL :

```bash
docker compose exec -T postgres psql -U weather_user -d weather_db < sql/schema.sql
```

Adapter le nom de la base et de l'utilisateur aux valeurs définies dans `.env`.

### 5. Accéder aux interfaces

| Service | Adresse locale |
|---|---|
| Airflow | http://localhost:8080 |
| Metabase | http://localhost:3000 |
| PostgreSQL | localhost:5433 |

Airflow est configuré en mode standalone pour cet environnement de démonstration.

### 6. Exécuter le pipeline

Le pipeline peut être lancé depuis l'environnement Python local :

```bash
python -m src.pipeline
```

Il peut également être déclenché depuis l'interface Airflow.

## Tests automatisés

Les tests sont exécutés avec Pytest :

```bash
python -m pytest -v
```

La suite couvre les principales étapes du pipeline : extraction, transformation, chargement et exécution globale.

Les tests actuels comprennent des vérifications d'intégration qui nécessitent notamment une connexion à l'API et à PostgreSQL.

## Configuration Docker

Les services sont définis dans `docker-compose.yml`.

Les données PostgreSQL, les métadonnées Airflow et les données internes de Metabase sont conservées dans des volumes Docker persistants.

Les identifiants et paramètres de connexion sont fournis par les variables d'environnement.

## Limites et perspectives d'amélioration

- Ajouter une validation plus approfondie de la qualité des données.
- Renforcer les tests unitaires et les tests d'intégration.
- Mettre en place une intégration continue avec GitHub Actions.
- Améliorer les indicateurs et visualisations Metabase.
- Étendre la collecte à davantage de villes et à des historiques météorologiques.

## Auteur

Projet réalisé dans le cadre du développement de compétences en Data Engineering, autour de la collecte, de la transformation, de l'orchestration et de l'exploitation de données.
