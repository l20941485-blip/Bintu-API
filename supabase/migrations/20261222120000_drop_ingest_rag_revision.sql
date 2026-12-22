-- Drop the legacy ingest_rag_revision function. All ingestion now routes through
-- ingest_bintu_rag_revision (security definer, owner_user_id based). The live DB
-- wrapper called ingest_rag_revision_before_source_text which does not exist;
-- this function is unused by the app after PR 1a.
--
-- Idempotent: DROP FUNCTION IF EXISTS with exact signature. No cascade.

drop function if exists public.ingest_rag_revision(jsonb, jsonb, jsonb);
