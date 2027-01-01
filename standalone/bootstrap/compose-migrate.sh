#!/usr/bin/env bash
# Idempotent wrapper for Compose: applies the shim and migrations once, then
# records completion so later starts skip them.
set -euo pipefail

DSN="${BINTU_STANDALONE_DSN:?BINTU_STANDALONE_DSN is required}"

done_marker="$(psql "$DSN" -Atc "select to_regclass('bintu_internal.bootstrap_done') is not null")"
if [[ "$done_marker" == "t" ]]; then
    echo "==> Schema already bootstrapped; skipping migrations"
    exit 0
fi

bash standalone/bootstrap/run-migrations.sh "$DSN" migrations

psql -v ON_ERROR_STOP=1 "$DSN" -c \
  "create schema if not exists bintu_internal;
   create table bintu_internal.bootstrap_done (applied_at timestamptz not null default now());
   insert into bintu_internal.bootstrap_done default values;"
echo "==> Bootstrap complete"
