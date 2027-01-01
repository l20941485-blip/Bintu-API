# Standalone PostgreSQL bootstrap for Bintu

This directory contains temporary scaffolding (workstream 1) that lets the Bintu
Supabase migrations apply on vanilla PostgreSQL 16 + pgvector, without any
Supabase project, auth service, or edge functions.

## Why

Supabase migrations reference `auth.users`, `auth.uid()`, `auth.role()`, and the
`extensions.vector` extension. On plain PostgreSQL these do not exist, so the
migrations fail. The files here provide minimal Supabase-compatible shims so CI
can verify migration compatibility against `pgvector/pgvector:pg16`.

## Files

| File | Purpose |
|------|---------|
| `standalone/bootstrap/00_supabase_compat.sql` | Roles, `auth.users` table, `auth.uid()`, `auth.role()` |
| `standalone/bootstrap/run-migrations.sh` | Applies the shim then each migration in filename order |
| `standalone/tests/smoke.sql` | Transaction-scoped smoke test (rolled back at end) |
| `.github/workflows/standalone-postgres.yml` | CI job using `pgvector/pgvector:pg16` |

## Rules (hard constraints)

- Never modify `supabase/migrations/`.
- Never modify Python, `web/`, or `mobile-app/`.
- Never touch `.kilo/`.
- Never connect to production or a remote database.
- If a migration fails on plain Postgres, record it — do NOT edit the migration.
- Do not push to `main`; open a PR from the feature branch.

## How it works

1. `00_supabase_compat.sql` creates:
   - `anon`, `authenticated`, `service_role` roles
   - `auth` schema with `auth.users(id uuid pk, email text)`
   - `auth.uid()` returning `uuid` from `request.jwt.claim.sub` (falls back to
     `request.jwt.claims` JSON `->> 'sub'`)
   - `auth.role()` returning `text` from `request.jwt.claim.role` (falls back to
     `request.jwt.claims` JSON `->> 'role'`)
   - `extensions.vector` is expected to be installed by the service image
     (`pgvector/pgvector:pg16`)

2. `run-migrations.sh` applies the shim in one transaction, then each migration
   file in `supabase/migrations/` in its own transaction, failing fast on error.

3. `smoke.sql` runs inside a single transaction that is rolled back at the end.
   It asserts RLS is enabled on all public tables, the `on_auth_user_created`
   trigger creates a matching `public.users` row, `auth.uid()`/`auth.role()`
   return the expected values, and `extensions.vector` supports distance queries.

## Limitations

- `auth.uid()` / `auth.role()` read from PostgreSQL custom GUC settings
  (`request.jwt.claim.*`), not from a real JWT. The application layer must set
  these GUCs per request to emulate Supabase's JWT claims.
- This is temporary scaffolding for workstream 1. Workstream 3 replaces it with
  a native auth implementation.

## Running with Docker Compose

```bash
docker compose -f docker-compose.yml -f docker-compose.standalone.yml up --build
```

This starts `pgvector/pgvector:pg16`, applies the shim and migrations once
(`standalone/bootstrap/compose-migrate.sh` records completion in
`bintu_internal.bootstrap_done`), then starts the API with `BINTU_DATABASE_URL`
pointing at the database. The database listens on `127.0.0.1:5432` only and uses
`BINTU_POSTGRES_PASSWORD` (default `bintu`; keep it URL-safe). The image is built
with `INSTALL_STANDALONE=true` so the Postgres driver is included.

Supabase Auth is still used for user sign-in, so session-based routes need
`SUPABASE_URL` and `SUPABASE_ANON_KEY`. API-key authentication works without it.
