revoke all on function public.get_authorized_revision_source_text(uuid, uuid, uuid[], text[], uuid)
  from public, anon, authenticated;
grant execute on function public.get_authorized_revision_source_text(uuid, uuid, uuid[], text[], uuid)
  to service_role;

revoke all on function public.ingest_rag_revision(jsonb, jsonb, jsonb)
  from public, anon, authenticated;
grant execute on function public.ingest_rag_revision(jsonb, jsonb, jsonb)
  to service_role;
