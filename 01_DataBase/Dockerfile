FROM postgres:17-alpine

COPY init.sql /docker-entrypoint-initdb.d/init.sql
COPY requirements.txt ./

RUN pip install --no-cache-dir -r requirements.txt

EXPOSE 5432
