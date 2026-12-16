#!/bin/sh
# Both databases are created here and not by POSTGRES_DB alone so that one
# instance serves the engine (wme) and the identity module (wmi) separately.
# The guard keeps the script valid when the image already created wme as
# POSTGRES_DB.
set -e

psql -v ON_ERROR_STOP=1 --username "$POSTGRES_USER" --dbname "$POSTGRES_DB" <<-EOSQL
    SELECT 'CREATE DATABASE wme' WHERE NOT EXISTS (SELECT FROM pg_database WHERE datname = 'wme') \gexec
    SELECT 'CREATE DATABASE wmi' WHERE NOT EXISTS (SELECT FROM pg_database WHERE datname = 'wmi') \gexec
EOSQL
