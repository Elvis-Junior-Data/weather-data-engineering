
def test_database_contains_five_cities(db_connection):
    with db_connection.cursor() as cursor:
        cursor.execute("SELECT COUNT(*) FROM cities;")
        count = cursor.fetchone()[0]

    assert count == 5, (
        f"5 villes attendues dans PostgreSQL, {count} trouvées."
    )


def test_database_contains_weather_observations(db_connection):
    with db_connection.cursor() as cursor:
        cursor.execute(
            "SELECT COUNT(*) FROM weather_observations;"
        )
        count = cursor.fetchone()[0]

    assert count >= 120, (
        f"Au moins 120 observations attendues, {count} trouvées."
    )


def test_each_city_has_at_least_24_observations(db_connection):
    with db_connection.cursor() as cursor:
        cursor.execute("""
            SELECT
                c.city_name,
                COUNT(w.observation_id)
            FROM cities AS c
            LEFT JOIN weather_observations AS w
                ON c.city_id = w.city_id
            GROUP BY c.city_id, c.city_name
            ORDER BY c.city_name;
        """)

        results = cursor.fetchall()

    assert len(results) == 5

    for city_name, observation_count in results:
        assert observation_count >= 24, (
            f"{city_name} possède seulement "
            f"{observation_count} observations."
        )


def test_database_has_no_duplicate_observations(db_connection):
    with db_connection.cursor() as cursor:
        cursor.execute("""
            SELECT
                COUNT(*) AS total,
                COUNT(DISTINCT (city_id, observation_time)) AS unique_total
            FROM weather_observations;
        """)

        total, unique_total = cursor.fetchone()

    assert total == unique_total, (
        "Des observations en double ont été détectées."
    )


def test_database_has_no_orphan_observations(db_connection):
    with db_connection.cursor() as cursor:
        cursor.execute("""
            SELECT COUNT(*)
            FROM weather_observations AS w
            LEFT JOIN cities AS c
                ON w.city_id = c.city_id
            WHERE c.city_id IS NULL;
        """)

        orphan_count = cursor.fetchone()[0]

    assert orphan_count == 0, (
        f"{orphan_count} observations sans ville correspondante."
    )


def test_database_respects_weather_constraints(db_connection):
    with db_connection.cursor() as cursor:
        cursor.execute("""
            SELECT COUNT(*)
            FROM weather_observations
            WHERE relative_humidity_2m < 0
               OR relative_humidity_2m > 100
               OR precipitation < 0
               OR wind_speed_10m < 0;
        """)

        invalid_count = cursor.fetchone()[0]

    assert invalid_count == 0, (
        f"{invalid_count} observations contiennent des valeurs invalides."
    )
