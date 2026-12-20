FROM apache/airflow:3.4.1-python3.12

USER airflow

RUN pip install --no-cache-dir \
    --constraint "https://raw.githubusercontent.com/apache/airflow/constraints-3.4.1/constraints-3.12.txt" \
    pandas \
    requests \
    "psycopg[binary]" \
    python-dotenv