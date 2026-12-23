-- Standalone Postgres smoke test for Bintu migration compatibility.
--
-- Every statement here is wrapped in a single transaction that is rolled back
-- at the end, so nothing is persisted. This file is run by
-- standalone/bootstrap/run-migrations.sh in CI.

\set ON_ERROR_STOP on

BEGIN;

-- ---------------------------------------------------------------------------
-- 1. Assert RLS is enabled on all public tables
-- ---------------------------------------------------------------------------
DO $$
DECLARE
    rls_off text[];
BEGIN
    SELECT array_agg(c.relname)
    INTO rls_off
    FROM pg_class c
    JOIN pg_namespace n ON n.oid = c.relnamespace
    WHERE n.nspname = 'public'
      AND c.relkind = 'r'
      AND NOT c.relrowsecurity;

    IF array_length(rls_off, 1) IS NOT NULL THEN
        RAISE EXCEPTION 'Tables without RLS enabled: %', rls_off;
    END IF;
END $$;

-- ---------------------------------------------------------------------------
-- 2. Insert a row into auth.users and assert the trigger created
--    the matching public.users row
-- ---------------------------------------------------------------------------
INSERT INTO auth.users (id, email)
VALUES ('11111111-1111-1111-1111-111111111111', 'test@example.com');

DO $$
DECLARE
    v_user_count integer;
BEGIN
    SELECT count(*) INTO STRICT v_user_count
    FROM public.users
    WHERE id = '11111111-1111-1111-1111-111111111111'::uuid;

    IF v_user_count <> 1 THEN
        RAISE EXCEPTION 'Trigger did not create public.users row for auth.users insert';
    END IF;
END $$;

-- ---------------------------------------------------------------------------
-- 3. set_config('request.jwt.claim.sub', ...) and confirm auth.uid()
--    set_config('request.jwt.claim.role', ...) and confirm auth.role()
-- ---------------------------------------------------------------------------
SELECT set_config('request.jwt.claim.sub', '11111111-1111-1111-1111-111111111111', true);
SELECT set_config('request.jwt.claim.role', 'service_role', true);

DO $$
DECLARE
    v_uid uuid;
    v_role text;
BEGIN
    SELECT auth.uid() INTO STRICT v_uid;
    IF v_uid <> '11111111-1111-1111-1111-111111111111'::uuid THEN
        RAISE EXCEPTION 'auth.uid() returned %, expected 11111111-1111-1111-1111-111111111111', v_uid;
    END IF;

    SELECT auth.role() INTO STRICT v_role;
    IF v_role <> 'service_role' THEN
        RAISE EXCEPTION 'auth.role() returned %, expected service_role', v_role;
    END IF;
END $$;

-- ---------------------------------------------------------------------------
-- 4. Assert extensions.vector exists and one vector distance query runs
-- ---------------------------------------------------------------------------
DO $$
DECLARE
    v_ext_count integer;
    v_dist double precision;
BEGIN
    SELECT count(*) INTO STRICT v_ext_count
    FROM pg_extension ext
    JOIN pg_namespace n ON n.oid = ext.extnamespace
    WHERE ext.extname = 'vector' AND n.nspname = 'extensions';

    IF v_ext_count <> 1 THEN
        RAISE EXCEPTION 'extensions.vector extension not found';
    END IF;

    SELECT (e.embedding OPERATOR(extensions.<=>) e.embedding) INTO STRICT v_dist
    FROM (SELECT '[1,2,3]'::extensions.vector(3) AS embedding) e;

    IF v_dist IS NULL THEN
        RAISE EXCEPTION 'vector distance query returned NULL';
    END IF;
END $$;

-- ---------------------------------------------------------------------------
-- 5. Check client write privileges on public tables
--    If no INSERT/UPDATE/DELETE grants exist for anon/authenticated,
--    B12 is effectively applied. Otherwise issue a NOTICE (B12 may not be
--    present yet).
-- ---------------------------------------------------------------------------
DO $$
DECLARE
    bad_grants text[];
BEGIN
    SELECT array_agg(r.privilege_type || ' on ' || r.table_schema || '.' || r.table_name || ' to ' || r.grantee)
    INTO bad_grants
    FROM information_schema.role_table_grants r
    WHERE r.table_schema = 'public'
      AND r.grantee IN ('anon', 'authenticated')
      AND r.privilege_type IN ('INSERT', 'UPDATE', 'DELETE');

    IF array_length(bad_grants, 1) IS NOT NULL THEN
        RAISE NOTICE 'B12 migration not detected; remaining write grants: %', bad_grants;
    END IF;
END $$;

-- ---------------------------------------------------------------------------
-- Roll back everything
-- ---------------------------------------------------------------------------
ROLLBACK;
