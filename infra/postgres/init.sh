#!/usr/bin/env bash
# Creates one database and one owner role per service. Each service only gets credentials
# for its own database (docs/database-design.md). Runs once on first container start.
set -euo pipefail
: "${SERVICE_DB_PASSWORD:?SERVICE_DB_PASSWORD must be set}"
for db in auth customer catalog calc policy payment notification admin assistant; do
  psql -v ON_ERROR_STOP=1 --username "$POSTGRES_USER" <<SQL
CREATE ROLE ${db}_svc LOGIN PASSWORD '${SERVICE_DB_PASSWORD}';
CREATE DATABASE ${db}_db OWNER ${db}_svc;
REVOKE ALL ON DATABASE ${db}_db FROM PUBLIC;
SQL
done
