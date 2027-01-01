-- Minimal auth.users for plain-Postgres CI only (no GoTrue in the stack).
-- Never applied when BINTU_STANDALONE_AUTH_STUB=false.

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
