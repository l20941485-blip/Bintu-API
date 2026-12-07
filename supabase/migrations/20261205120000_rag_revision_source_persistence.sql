begin;

alter table public.document_revisions
    add column if not exists source_text text;

create or replace function public.ingest_rag_revision(
    p_document jsonb, p_revision jsonb, p_chunks jsonb
)
returns jsonb
language plpgsql
security invoker
set search_path = ''
as $$
declare
    v_document public.documents;
    v_revision public.document_revisions;
    v_chunk jsonb;
    v_owner_user_id uuid;
    v_organization_id uuid;
    v_collection_id uuid;
    v_visibility text;
    v_canonical_url text;
    v_source_type text;
    v_chunk_count integer;
    v_all_chunks_are_docs boolean;
begin
    v_canonical_url := nullif(btrim(p_document->>'canonical_url'), '');
    v_source_type := coalesce(nullif(btrim(p_document->>'source_type'), ''), 'web');

    if v_canonical_url is null then
        raise exception 'canonical_url is required for knowledge ingestion';
    end if;

    v_owner_user_id := nullif(btrim(coalesce(
        p_document->>'owner_user_id', p_document->>'owner_identity', ''
    )), '')::uuid;
    v_organization_id := nullif(btrim(coalesce(p_document->>'organization_id', '')), '')::uuid;
    v_collection_id := nullif(btrim(coalesce(p_document->>'collection_id', '')), '')::uuid;

    v_visibility := coalesce(nullif(btrim(p_document->>'visibility'), ''), case
        when v_organization_id is not null then 'organization'
        when v_owner_user_id is not null then 'personal'
        else 'public'
    end);

    select count(*)::integer, coalesce(bool_and(exists (
        select 1
        from jsonb_array_elements_text(coalesce(elem->'access_labels', '[]'::jsonb)) lbl
        where lbl = 'docs'
    )), false)
    into v_chunk_count, v_all_chunks_are_docs
    from jsonb_array_elements(coalesce(p_chunks, '[]'::jsonb)) elem;

    if v_owner_user_id is null and v_organization_id is null
       and (v_chunk_count = 0 or not v_all_chunks_are_docs) then
        raise exception 'owner_user_id or organization_id is required for user-owned knowledge ingestion';
    end if;

    select * into v_document
    from public.documents
    where canonical_url = v_canonical_url
      and source_type = v_source_type
      and (
          (v_visibility = 'personal' and visibility = 'personal'
              and owner_user_id = v_owner_user_id)
          or (v_visibility = 'organization' and visibility = 'organization'
              and organization_id = v_organization_id
              and collection_id is not distinct from v_collection_id)
          or (v_visibility = 'public' and visibility = 'public')
      )
    for update;

    if not found then
        insert into public.documents (
            canonical_url, source_type, title, owner_user_id,
            organization_id, collection_id, visibility
        ) values (
            v_canonical_url, v_source_type, p_document->>'title',
            v_owner_user_id, v_organization_id, v_collection_id, v_visibility
        ) returning * into v_document;
    else
        update public.documents
        set title = coalesce(p_document->>'title', public.documents.title),
            updated_at = pg_catalog.now()
        where document_id = v_document.document_id
        returning * into v_document;
    end if;

    insert into public.document_revisions (
        document_id, source_url, final_url, content_sha256,
        content_fingerprint, extracted_at, language, status,
        chunk_strategy, chunk_max_tokens, chunk_overlap_tokens, source_text
    ) values (
        v_document.document_id,
        p_revision->>'source_url',
        p_revision->>'final_url',
        p_revision->>'content_sha256',
        p_revision->>'content_fingerprint',
        (p_revision->>'extracted_at')::timestamptz,
        p_revision->>'language',
        coalesce(p_revision->>'status', 'active'),
        nullif(btrim(coalesce(p_revision->>'chunk_strategy', '')), ''),
        (p_revision->>'chunk_max_tokens')::integer,
        (p_revision->>'chunk_overlap_tokens')::integer,
        nullif(p_revision->>'source_text', '')
    )
    on conflict (document_id, content_sha256) do update
    set final_url = excluded.final_url,
        content_fingerprint = excluded.content_fingerprint,
        extracted_at = excluded.extracted_at,
        language = excluded.language,
        status = excluded.status,
        chunk_strategy = excluded.chunk_strategy,
        chunk_max_tokens = excluded.chunk_max_tokens,
        chunk_overlap_tokens = excluded.chunk_overlap_tokens,
        source_text = excluded.source_text
    returning * into v_revision;

    delete from public.rag_chunks
    where revision_id = v_revision.revision_id;

    for v_chunk in select * from jsonb_array_elements(p_chunks)
    loop
        insert into public.rag_chunks (
            chunk_id, revision_id, document_id, chunk_index, chunk_strategy,
            text, chunk_sha256, heading_path, section_path, char_start, char_end,
            source_url, final_url, content_sha256, content_fingerprint,
            extracted_at, access_labels, quote, citation_origin
        ) values (
            v_chunk->>'chunk_id',
            v_revision.revision_id,
            v_document.document_id,
            (v_chunk->>'chunk_index')::integer,
            v_chunk->>'chunk_strategy',
            v_chunk->>'text',
            v_chunk->>'chunk_sha256',
            coalesce((
                select array_agg(value::text)
                from jsonb_array_elements_text(v_chunk->'heading_path') value
            ), '{}'::text[]),
            v_chunk->>'section_path',
            (v_chunk->>'char_start')::integer,
            (v_chunk->>'char_end')::integer,
            v_chunk->>'source_url',
            v_chunk->>'final_url',
            v_chunk->>'content_sha256',
            v_chunk->>'content_fingerprint',
            (v_chunk->>'extracted_at')::timestamptz,
            coalesce((
                select array_agg(value::text)
                from jsonb_array_elements_text(v_chunk->'access_labels') value
            ), '{}'::text[]),
            coalesce(v_chunk->>'quote', ''),
            coalesce(v_chunk->>'citation_origin', 'chunk_evidence')
        )
        on conflict (document_id, chunk_id) do update
        set revision_id = excluded.revision_id,
            chunk_index = excluded.chunk_index,
            chunk_strategy = excluded.chunk_strategy,
            text = excluded.text,
            chunk_sha256 = excluded.chunk_sha256,
            heading_path = excluded.heading_path,
            section_path = excluded.section_path,
            char_start = excluded.char_start,
            char_end = excluded.char_end,
            source_url = excluded.source_url,
            final_url = excluded.final_url,
            content_sha256 = excluded.content_sha256,
            content_fingerprint = excluded.content_fingerprint,
            extracted_at = excluded.extracted_at,
            access_labels = excluded.access_labels,
            quote = excluded.quote,
            citation_origin = excluded.citation_origin;
    end loop;

    return jsonb_build_object(
        'document_id', v_document.document_id,
        'revision_id', v_revision.revision_id,
        'chunks', (
            select coalesce(jsonb_agg(jsonb_build_object(
                'chunk_id', chunk_id,
                'chunk_sha256', chunk_sha256,
                'chunk_index', chunk_index
            ) order by chunk_index), '[]'::jsonb)
            from public.rag_chunks
            where revision_id = v_revision.revision_id
        )
    );
end;
$$;

revoke execute on function public.ingest_rag_revision(jsonb, jsonb, jsonb)
    from anon, authenticated;

grant execute on function public.ingest_rag_revision(jsonb, jsonb, jsonb)
    to service_role;

create or replace function public.get_authorized_revision_source_text(
    p_user_id uuid, p_organization_id uuid,
    p_permitted_collection_ids uuid[], p_permitted_access_labels text[],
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
          or (d.organization_id = p_organization_id and (
              d.collection_id is null
              or d.collection_id = any(coalesce(p_permitted_collection_ids, '{}'::uuid[]))
          ))
          or (d.visibility = 'public' and (
              coalesce(cardinality(p_permitted_access_labels), 0) = 0
              or exists (
                  select 1
                  from public.rag_chunks c
                  where c.revision_id = r.revision_id
                    and c.access_labels && p_permitted_access_labels
              )
          ))
      )
    limit 1;
$$;

revoke execute on function public.get_authorized_revision_source_text(
    uuid, uuid, uuid[], text[], uuid
) from anon, authenticated;

grant execute on function public.get_authorized_revision_source_text(
    uuid, uuid, uuid[], text[], uuid
) to service_role;

commit;
