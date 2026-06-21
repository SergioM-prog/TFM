FROM python:3.11-slim

# Pin dbt-core al canal estable 1.8: sin este pin, pip deja que dbt-core salte
# a 2.0.0-alpha (dbt Fusion), cuyo motor todavía NO soporta el adapter postgres.
RUN pip install --no-cache-dir "dbt-core==1.8.*" "dbt-postgres==1.8.*"

WORKDIR /usr/app/dbt
COPY . /usr/app/dbt

ENV DBT_PROFILES_DIR=/usr/app/dbt

CMD ["sh", "-c", "dbt deps && dbt build"]
