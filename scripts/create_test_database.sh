#!/usr/bin/env bash
set -euo pipefail

: "${POSTGRES_USER:?Set POSTGRES_USER in the environment}"
: "${POSTGRES_DB:?Set POSTGRES_DB in the environment}"
: "${TEST_POSTGRES_DB:=digiflow_test}"

case "$TEST_POSTGRES_DB" in
  *test*) : ;;
  *) echo "TEST_POSTGRES_DB must contain 'test'" >&2; exit 2 ;;
esac
if [[ ! "$TEST_POSTGRES_DB" =~ ^[A-Za-z0-9_]+$ ]]; then
  echo "TEST_POSTGRES_DB contains unsupported characters" >&2
  exit 2
fi

# Creates only the isolated test database; it never drops databases or volumes.
if ! docker compose exec -T postgres psql -Atq -U "$POSTGRES_USER" -d postgres \
  -c "SELECT 1 FROM pg_database WHERE datname = '$TEST_POSTGRES_DB'" | grep -qx 1; then
  docker compose exec -T postgres psql -v ON_ERROR_STOP=1 -U "$POSTGRES_USER" -d postgres \
    -c "CREATE DATABASE \"$TEST_POSTGRES_DB\""
fi

echo "Created or verified isolated database: $TEST_POSTGRES_DB"
