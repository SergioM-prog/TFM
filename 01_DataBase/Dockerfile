FROM postgres:17-alpine

COPY 001_create_tables.sql /docker-entrypoint-initdb.d/001_create_tables.sql
COPY 002_seed_data.sql /docker-entrypoint-initdb.d/002_seed_data.sql

EXPOSE 5432
