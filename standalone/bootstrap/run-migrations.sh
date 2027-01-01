#!/usr/bin/env bash
# Run the Supabase-compat shim and all Bintu migrations against a plain
# PostgreSQL database. Each migration runs in its own transaction.
#
# Usage: ./standalone/bootstrap/run-migrations.sh "postgresql://user:pass@host:5432/db" [shim|migrations]
#
#   shim        only the compat shim (roles, schemas, auth helpers)
#   migrations  only the Bintu migrations
#   (omitted)   both, as in plain-Postgres CI
#
# Environment:
#   BINTU_STANDALONE_AUTH_STUB  "false" skips the minimal auth.users stub because
#                               GoTrue creates auth.users (default: true)
#   BINTU_AUTH_DB_PASSWORD      password for the supabase_auth_admin role
#
# This script does NOT connect to any remote or production database. It is
# intended for local CI / standalone validation only.

set -euo pipefail

if [[ $# -lt 1 ]]; then
    echo "Usage: $0 <postgres-connection-url> [shim|migrations]" >&2
    exit 1
fi

DSN="$1"
MODE="${2:-all}"
case "$MODE" in
    all|shim|migrations) ;;
    *) echo "Unknown mode: $MODE" >&2; exit 1 ;;
esac

MIGRATIONS_DIR="supabase/migrations"
SHIM="standalone/bootstrap/00_supabase_compat.sql"
AUTH_STUB="standalone/bootstrap/01_auth_users_stub.sql"

run_psql() {
    psql -v ON_ERROR_STOP=1 -1 "$@"
}

if [[ "$MODE" != "migrations" ]]; then
    echo "==> Applying Supabase compat shim: $SHIM"
    run_psql -v auth_admin_password="${BINTU_AUTH_DB_PASSWORD:-bintu_auth}" "$DSN" -f "$SHIM"
    run_psql -v auth_admin_password="${BINTU_AUTH_DB_PASSWORD:-bintu_auth}" "$DSN" <<'SQL'
SELECT format(
    'ALTER ROLE supabase_auth_admin WITH LOGIN PASSWORD %L',
    :'auth_admin_password'
) \gexec
SQL
    if [[ "${BINTU_STANDALONE_AUTH_STUB:-true}" == "true" ]]; then
        echo "==> Applying auth.users stub: $AUTH_STUB"
        run_psql "$DSN" -f "$AUTH_STUB"
    fi
fi

if [[ "$MODE" != "shim" ]]; then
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
fi
