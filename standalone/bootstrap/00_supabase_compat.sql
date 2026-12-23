-- This file is for standalone (non-Supabase) PostgreSQL installs only.
-- It must NEVER be run against a Supabase project. It provides the minimal
-- Supabase-compatible shims that the Bintu migrations expect when running on
-- plain PostgreSQL 16 + pgvector.
--
-- This is temporary scaffolding for workstream 1. It will be replaced by
-- workstream 3's native auth implementation.

-- ============================================================================
-- Roles (NOLOGIN, created only if they do not already exist)
-- ============================================================================
DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'postgres') THEN
        CREATE ROLE postgres NOLOGIN;
    END IF;
    IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'anon') THEN
        CREATE ROLE anon NOLOGIN;
    END IF;
    IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'authenticated') THEN
        CREATE ROLE authenticated NOLOGIN;
    END IF;
    IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'service_role') THEN
        CREATE ROLE service_role NOLOGIN;
    END IF;
END $$;

-- ============================================================================
-- Schemas
-- ============================================================================
CREATE SCHEMA IF NOT EXISTS auth;
CREATE SCHEMA IF NOT EXISTS extensions;

GRANT USAGE ON SCHEMA auth TO anon, authenticated, service_role;
GRANT USAGE ON SCHEMA extensions TO anon, authenticated, service_role;

-- ============================================================================
-- Table auth.users (columns referenced by Bintu migrations)
--
-- Columns referenced:
--   id uuid primary key            -- referenced as FK target from public.users.id
--                                    (20261202120000_bintu_v1_foundation.sql:27)
--   email text                     -- read by privacy_controls (20261220150000:240)
--                                    and deleted by privacy_controls (20261220150000:263)
-- ============================================================================
CREATE TABLE IF NOT EXISTS auth.users (
    id    uuid primary key,
    email text
);

-- ============================================================================
-- auth.uid() -- returns the current request's user id (uuid) or NULL
--
-- Mirrors Supabase behavior:
--   1. current_setting('request.jwt.claim.sub', true)
--   2. Fall back to request.jwt.claims JSON ->> 'sub'
--   3. Return NULL when unset
-- STABLE
-- ============================================================================
CREATE OR REPLACE FUNCTION auth.uid()
RETURNS uuid
LANGUAGE plpgsql
STABLE
SET search_path = ''
AS $$
DECLARE
    v_sub text;
BEGIN
    v_sub := current_setting('request.jwt.claim.sub', true);
    IF v_sub IS NULL THEN
        v_sub := current_setting('request.jwt.claims', true);
        IF v_sub IS NOT NULL THEN
            v_sub := (v_sub::jsonb ->> 'sub');
        END IF;
    END IF;
    IF v_sub IS NULL OR v_sub = '' THEN
        RETURN NULL;
    END IF;
    RETURN v_sub::uuid;
EXCEPTION WHEN OTHERS THEN
    RETURN NULL;
END;
$$;

-- ============================================================================
-- auth.role() -- returns the current request's role (text) or NULL
--
-- Mirrors Supabase behavior:
--   1. current_setting('request.jwt.claim.role', true)
--   2. Fall back to request.jwt.claims JSON ->> 'role'
--   3. Return NULL when unset
-- STABLE
-- ============================================================================
CREATE OR REPLACE FUNCTION auth.role()
RETURNS text
LANGUAGE plpgsql
STABLE
SET search_path = ''
AS $$
DECLARE
    v_role text;
BEGIN
    v_role := current_setting('request.jwt.claim.role', true);
    IF v_role IS NULL THEN
        v_role := current_setting('request.jwt.claims', true);
        IF v_role IS NOT NULL THEN
            v_role := (v_role::jsonb ->> 'role');
        END IF;
    END IF;
    RETURN v_role;
EXCEPTION WHEN OTHERS THEN
    RETURN NULL;
END;
$$;

-- ============================================================================
-- Grants
-- ============================================================================
GRANT EXECUTE ON FUNCTION auth.uid() TO anon, authenticated, service_role;
GRANT EXECUTE ON FUNCTION auth.role() TO anon, authenticated, service_role;
