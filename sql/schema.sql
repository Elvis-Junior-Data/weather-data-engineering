
CREATE TABLE IF NOT EXISTS cities (
    city_id VARCHAR(50) PRIMARY KEY,
    city_name VARCHAR(100) NOT NULL UNIQUE,
    latitude NUMERIC(9, 6) NOT NULL,
    longitude NUMERIC(9, 6) NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS weather_observations (
    observation_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,

    city_id VARCHAR(50) NOT NULL
        REFERENCES cities(city_id),

    -- Heure locale de prévision : Africa/Abidjan (UTC+0)
    observation_time TIMESTAMP NOT NULL,

    temperature_2m NUMERIC(6, 2),
    relative_humidity_2m NUMERIC(5, 2),
    precipitation NUMERIC(8, 2),
    wind_speed_10m NUMERIC(7, 2),
    surface_pressure NUMERIC(8, 2),
    weather_code SMALLINT,

    run_id VARCHAR(50) NOT NULL,
    extracted_at_utc TIMESTAMPTZ NOT NULL,
    loaded_at_utc TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT uq_city_observation
        UNIQUE (city_id, observation_time),

    CONSTRAINT chk_humidity
        CHECK (
            relative_humidity_2m IS NULL
            OR relative_humidity_2m BETWEEN 0 AND 100
        ),

    CONSTRAINT chk_precipitation
        CHECK (precipitation IS NULL OR precipitation >= 0),

    CONSTRAINT chk_wind_speed
        CHECK (wind_speed_10m IS NULL OR wind_speed_10m >= 0)
);

CREATE INDEX IF NOT EXISTS idx_weather_observation_time
    ON weather_observations(observation_time);

CREATE INDEX IF NOT EXISTS idx_weather_city_time
    ON weather_observations(city_id, observation_time);
