#!/bin/sh
set -eu

if [ -z "${AFYA_DB_APP_PASSWORD:-}" ]; then
  echo "AFYA_DB_APP_PASSWORD is required to create the restricted application role." >&2
  exit 1
fi

psql --username "$POSTGRES_USER" --dbname "$POSTGRES_DB" \
  --set=ON_ERROR_STOP=1 --set=app_password="$AFYA_DB_APP_PASSWORD" <<'SQL'
CREATE ROLE afya_app LOGIN PASSWORD :'app_password' NOSUPERUSER NOCREATEDB NOCREATEROLE NOINHERIT;
GRANT CONNECT ON DATABASE afya_core TO afya_app;
GRANT CREATE ON SCHEMA public TO afya_app;
SQL
