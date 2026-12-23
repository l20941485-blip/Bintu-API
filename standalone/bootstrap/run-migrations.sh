#!/usr/bin/env bash
# Run the Supabase-compat shim and all Bintu migrations against a plain
# PostgreSQL database. Each migration runs in its own transaction.
#
# Usage: ./standalone/bootstrap/run-migrations.sh "postgresql://user:pass@host:5432/db"
#
# This script does NOT connect to any remote or production database. It is
# intended for local CI / standalone validation only.

set -euo pipefail

if [[ $# -lt 1 ]]; then
    echo "Usage: $0 <postgres-connection-url>" >&2
    exit 1
fi

DSN="$1"
MIGRATIONS_DIR="supabase/migrations"
SHIM="standalone/bootstrap/00_supabase_compat.sql"

run_psql() {
    psql -v ON_ERROR_STOP=1 -1 "$@"
}

echo "==> Applying Supabase compat shim: $SHIM"
run_psql "$DSN" -f "$SHIM"

echo "==> Applying migrations from $MIGRATIONS_DIR in filename order"
shopt -s nullglob
for f in "$MIGRATIONS_DIR"/*.sql; do
    fname="$(basename "$f")"
    echo "==> Applying $fname"
    if ! run_psql "$DSN" -f "$f"; then
        echo "!! MIGRATION FAILED: $fname" >&2
        exit 1
    fi
done

echo "==> All migrations applied successfully"
