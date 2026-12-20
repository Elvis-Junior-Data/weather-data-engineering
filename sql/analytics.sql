
-- ============================================================
-- WEATHER DATA ENGINEERING PIPELINE - COTE D'IVOIRE
-- Analyses SQL des observations meteorologiques
-- Base : weather_db
-- Tables : cities, weather_observations
-- ============================================================


-- ============================================================
-- 1. TEMPERATURES MOYENNES, MINIMALES ET MAXIMALES PAR VILLE
-- Objectif : comparer les conditions thermiques entre villes.
-- ============================================================

SELECT
    c.city_name,
    COUNT(w.observation_id) AS total_observations,
    ROUND(AVG(w.temperature_2m)::NUMERIC, 2) AS temperature_moyenne,
    ROUND(MIN(w.temperature_2m)::NUMERIC, 2) AS temperature_minimale,
    ROUND(MAX(w.temperature_2m)::NUMERIC, 2) AS temperature_maximale
FROM weather_observations AS w
JOIN cities AS c
    ON w.city_id = c.city_id
GROUP BY c.city_id, c.city_name
ORDER BY temperature_moyenne DESC;


-- ============================================================
-- 2. CUMUL DES PRECIPITATIONS PAR VILLE
-- Objectif : identifier les villes les plus arrosees.
-- Unite : millimetres (mm).
-- ============================================================

SELECT
    c.city_name,
    COUNT(w.observation_id) AS total_observations,
    ROUND(SUM(w.precipitation)::NUMERIC, 2) AS precipitation_totale_mm,
    ROUND(AVG(w.precipitation)::NUMERIC, 2) AS precipitation_moyenne_mm,
    ROUND(MAX(w.precipitation)::NUMERIC, 2) AS precipitation_maximale_mm
FROM weather_observations AS w
JOIN cities AS c
    ON w.city_id = c.city_id
GROUP BY c.city_id, c.city_name
ORDER BY precipitation_totale_mm DESC;


-- ============================================================
-- 3. COMPARAISON DES TEMPERATURES ENTRE LES CINQ VILLES
-- Objectif : comparer les temperatures ville par ville
-- pour chaque heure d'observation.
-- ============================================================

SELECT
    w.observation_time,
    ROUND(MAX(w.temperature_2m) FILTER (
        WHERE c.city_name = 'Abidjan'
    )::NUMERIC, 2) AS abidjan,
    ROUND(MAX(w.temperature_2m) FILTER (
        WHERE c.city_name = 'Yamoussoukro'
    )::NUMERIC, 2) AS yamoussoukro,
    ROUND(MAX(w.temperature_2m) FILTER (
        WHERE c.city_name = 'Bouaké'
    )::NUMERIC, 2) AS bouake,
    ROUND(MAX(w.temperature_2m) FILTER (
        WHERE c.city_name = 'Daloa'
    )::NUMERIC, 2) AS daloa,
    ROUND(MAX(w.temperature_2m) FILTER (
        WHERE c.city_name = 'San Pedro'
    )::NUMERIC, 2) AS san_pedro
FROM weather_observations AS w
JOIN cities AS c
    ON w.city_id = c.city_id
GROUP BY w.observation_time
ORDER BY w.observation_time;


-- ============================================================
-- 4. EVOLUTION HORAIRE DE LA TEMPERATURE PAR VILLE
-- Objectif : suivre les variations de temperature au cours
-- de la journee.
-- ============================================================

SELECT
    c.city_name,
    w.observation_time,
    ROUND(w.temperature_2m::NUMERIC, 2) AS temperature_celsius
FROM weather_observations AS w
JOIN cities AS c
    ON w.city_id = c.city_id
ORDER BY c.city_name, w.observation_time;


-- ============================================================
-- 5. IDENTIFICATION DES PERIODES DE FORTES PRECIPITATIONS
-- Objectif : reperer les observations de precipitation
-- superieure ou egale a 5 mm sur une heure.
-- Seuil d'analyse choisi pour ce projet, pas un seuil
-- officiel d'alerte meteorologique.
-- ============================================================

SELECT
    c.city_name,
    w.observation_time,
    ROUND(w.precipitation::NUMERIC, 2) AS precipitation_mm,
    ROUND(w.temperature_2m::NUMERIC, 2) AS temperature_celsius,
    ROUND(w.relative_humidity_2m::NUMERIC, 2) AS humidite_pct,
    CASE
        WHEN w.precipitation >= 20 THEN 'Tres forte precipitation'
        WHEN w.precipitation >= 10 THEN 'Forte precipitation'
        ELSE 'Precipitation importante'
    END AS niveau_precipitation
FROM weather_observations AS w
JOIN cities AS c
    ON w.city_id = c.city_id
WHERE w.precipitation >= 5
ORDER BY w.precipitation DESC, w.observation_time;


-- ============================================================
-- 6. CLASSEMENT DES VILLES SELON LA VITESSE MOYENNE DU VENT
-- Objectif : identifier les villes les plus ventees.
-- Unite : km/h (selon la variable Open-Meteo).
-- ============================================================

SELECT
    RANK() OVER (
        ORDER BY AVG(w.wind_speed_10m) DESC
    ) AS classement,
    c.city_name,
    COUNT(w.observation_id) AS total_observations,
    ROUND(AVG(w.wind_speed_10m)::NUMERIC, 2) AS vitesse_moyenne_vent_kmh,
    ROUND(MAX(w.wind_speed_10m)::NUMERIC, 2) AS vitesse_maximale_vent_kmh
FROM weather_observations AS w
JOIN cities AS c
    ON w.city_id = c.city_id
GROUP BY c.city_id, c.city_name
ORDER BY classement;


-- ============================================================
-- FIN DES ANALYSES
-- ============================================================
