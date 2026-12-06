alter table public.document_revisions
    add column if not exists source_text text;

alter table public.rag_document_revisions
    add column if not exists source_text text;

alter function public.ingest_bintu_rag_revision(jsonb, jsonb, jsonb)
    rename to ingest_bintu_rag_revision_before_source_text;

create or replace function public.ingest_bintu_rag_revision(
    p_document jsonb,
    p_revision jsonb,
    p_chunks jsonb
)
returns jsonb
language plpgsql
security definer
set search_path = ''
as $$
declare
    v_result jsonb;
begin
    v_result := public.ingest_bintu_rag_revision_before_source_text(
        p_document,
        p_revision,
        p_chunks
    );

    update public.document_revisions r
    set source_text = p_revision->>'source_text'
    where r.revision_id = nullif(v_result->>'revision_id', '')::uuid;

    return v_result;
end
$$;

revoke execute on function public.ingest_bintu_rag_revision(jsonb, jsonb, jsonb)
    from anon, authenticated;
grant execute on function public.ingest_bintu_rag_revision(jsonb, jsonb, jsonb)
    to service_role;

create or replace function public.get_authorized_revision_source_text(
    p_user_id uuid,
    p_organization_id uuid,
    p_permitted_collection_ids uuid[],
    p_permitted_access_labels text[],
    p_revision_id uuid
)
returns text
language sql
security definer
set search_path = ''
as $$
    select r.source_text
    from public.document_revisions r
    join public.documents d on d.document_id = r.document_id
    where r.revision_id = p_revision_id
      and (
          d.owner_user_id = p_user_id
          or (
              d.organization_id = p_organization_id
              and (
                  d.collection_id is null
                  or d.collection_id = any(coalesce(p_permitted_collection_ids, '{}'::uuid[]))
              )
          )
          or (
              d.visibility = 'public'
              and (
                  coalesce(cardinality(p_permitted_access_labels), 0) = 0
                  or exists (
                      select 1
                      from public.rag_chunks c
                      where c.revision_id = r.revision_id
                        and c.access_labels && p_permitted_access_labels
                  )
              )
          )
      )
    limit 1;
$$;

revoke execute on function public.get_authorized_revision_source_text(uuid, uuid, uuid[], text[], uuid)
    from anon, authenticated;
grant execute on function public.get_authorized_revision_source_text(uuid, uuid, uuid[], text[], uuid)
    to service_role;

alter function public.ingest_rag_revision(jsonb, jsonb, jsonb)
    rename to ingest_rag_revision_before_source_text;

create or replace function public.ingest_rag_revision(
    p_document jsonb,
    p_revision jsonb,
    p_chunks jsonb
)
returns jsonb
language plpgsql
security definer
set search_path = ''
as $$
declare
    v_result jsonb;
begin
    v_result := public.ingest_rag_revision_before_source_text(
        p_document,
        p_revision,
        p_chunks
    );

    update public.rag_document_revisions r
    set source_text = p_revision->>'source_text'
    where r.revision_id = nullif(v_result->>'revision_id', '')::uuid;

    return v_result;
end
$$;

revoke execute on function public.ingest_rag_revision(jsonb, jsonb, jsonb)
    from anon, authenticated;
grant execute on function public.ingest_rag_revision(jsonb, jsonb, jsonb)
    to service_role;
