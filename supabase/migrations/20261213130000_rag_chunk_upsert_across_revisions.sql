-- Re-ingesting a changed document created a new revision whose chunks reused
-- chunk_ids from the archived one, violating rag_chunks_document_chunk_pkey
-- (document_id, chunk_id) and failing the whole RPC. Unchanged chunks are now
-- reassigned to the newest revision via ON CONFLICT, as ingest_rag_revision did
-- before the bintu_* rewrite. Otherwise identical to 20261212180000.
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
    v_document public.documents;
    v_revision public.document_revisions;
    v_chunk jsonb;
    v_user_id uuid;
    v_organization_id uuid;
    v_collection_id uuid;
    v_visibility text;
    v_canonical_url text;
    v_source_type text;
    v_result_chunks jsonb := '[]'::jsonb;
begin
    v_user_id := nullif(p_document->>'owner_user_id', '')::uuid;
    v_organization_id := nullif(p_document->>'organization_id', '')::uuid;
    v_collection_id := nullif(p_document->>'collection_id', '')::uuid;
    v_visibility := coalesce(nullif(p_document->>'visibility', ''), 'personal');
    v_canonical_url := nullif(btrim(p_document->>'canonical_url'), '');
    v_source_type := coalesce(nullif(btrim(p_document->>'source_type'), ''), 'web');

    if v_canonical_url is null then
        raise exception 'canonical_url is required';
    end if;
    if jsonb_typeof(p_chunks) <> 'array' or jsonb_array_length(p_chunks) = 0 then
        raise exception 'at least one RAG chunk is required';
    end if;
    if v_visibility not in ('personal', 'organization', 'public') then
        raise exception 'invalid document visibility';
    end if;
    if (v_visibility = 'personal' and v_user_id is null)
       or (v_visibility = 'organization' and v_organization_id is null)
       or (v_visibility = 'public' and (v_user_id is not null or v_organization_id is not null)) then
        raise exception 'document visibility and ownership do not match';
    end if;
    if auth.role() <> 'service_role' and auth.uid() is distinct from v_user_id then
        raise insufficient_privilege using message = 'principal_mismatch';
    end if;
    if v_organization_id is not null
       and not bintu_private.is_organization_member(v_organization_id, v_user_id) then
        raise insufficient_privilege using message = 'organization_membership_required';
    end if;
    if v_collection_id is not null and not exists (
        select 1
        from public.collections c
        where c.id = v_collection_id
          and (
              (v_organization_id is not null and c.organization_id = v_organization_id)
              or (v_organization_id is null and c.owner_user_id = v_user_id)
          )
    ) then
        raise insufficient_privilege using message = 'collection_scope_mismatch';
    end if;
    if v_organization_id is not null and v_collection_id is null
       and not bintu_private.can_administer_organization(v_organization_id, v_user_id) then
        raise insufficient_privilege using message = 'organization_admin_role_required';
    end if;
    if v_organization_id is not null and v_collection_id is not null
       and not bintu_private.can_write_collection(v_collection_id, v_user_id) then
        raise insufficient_privilege using message = 'collection_write_role_required';
    end if;

    if v_visibility = 'personal' then
        insert into public.documents (
            canonical_url, source_type, title, owner_user_id,
            organization_id, collection_id, visibility
        )
        values (
            v_canonical_url, v_source_type, p_document->>'title', v_user_id,
            v_organization_id, v_collection_id, v_visibility
        )
        on conflict (owner_user_id, canonical_url, source_type)
            where visibility = 'personal'
        do update set
            title = coalesce(excluded.title, public.documents.title),
            collection_id = coalesce(excluded.collection_id, public.documents.collection_id),
            updated_at = pg_catalog.now()
        returning * into v_document;
    elsif v_visibility = 'public' then
        insert into public.documents (
            canonical_url, source_type, title, visibility
        )
        values (v_canonical_url, v_source_type, p_document->>'title', 'public')
        on conflict (canonical_url, source_type) where visibility = 'public'
        do update set
            title = coalesce(excluded.title, public.documents.title),
            updated_at = pg_catalog.now()
        returning * into v_document;
    else
        select d.* into v_document
        from public.documents d
        where d.visibility = 'organization'
          and d.organization_id = v_organization_id
          and d.collection_id is not distinct from v_collection_id
          and d.canonical_url = v_canonical_url
          and d.source_type = v_source_type
        for update;
        if not found then
            insert into public.documents (
                canonical_url, source_type, title, owner_user_id,
                organization_id, collection_id, visibility
            )
            values (
                v_canonical_url, v_source_type, p_document->>'title', v_user_id,
                v_organization_id, v_collection_id, 'organization'
            )
            returning * into v_document;
        else
            update public.documents d
            set title = coalesce(p_document->>'title', d.title),
                updated_at = pg_catalog.now()
            where d.document_id = v_document.document_id
            returning * into v_document;
        end if;
    end if;

    update public.document_revisions
    set status = 'archived'
    where document_id = v_document.document_id
      and status = 'active';

    insert into public.document_revisions (
        document_id, source_url, final_url, content_sha256,
        content_fingerprint, extracted_at, language, status,
        chunk_strategy, chunk_max_tokens, chunk_overlap_tokens, source_text
    )
    values (
        v_document.document_id,
        p_revision->>'source_url',
        p_revision->>'final_url',
        p_revision->>'content_sha256',
        p_revision->>'content_fingerprint',
        (p_revision->>'extracted_at')::timestamptz,
        p_revision->>'language',
        coalesce(p_revision->>'status', 'active'),
        p_revision->>'chunk_strategy',
        nullif(p_revision->>'chunk_max_tokens', '')::integer,
        nullif(p_revision->>'chunk_overlap_tokens', '')::integer,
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

    delete from public.rag_chunks c where c.revision_id = v_revision.revision_id;
    for v_chunk in select value from jsonb_array_elements(p_chunks)
    loop
        insert into public.rag_chunks (
            chunk_id, revision_id, document_id, chunk_index, chunk_strategy,
            text, chunk_sha256, heading_path, section_path, char_start, char_end,
            source_url, final_url, content_sha256, content_fingerprint,
            extracted_at, access_labels, quote, citation_origin
        )
        values (
            v_chunk->>'chunk_id',
            v_revision.revision_id,
            v_document.document_id,
            (v_chunk->>'chunk_index')::integer,
            v_chunk->>'chunk_strategy',
            v_chunk->>'text',
            v_chunk->>'chunk_sha256',
            array(select jsonb_array_elements_text(coalesce(v_chunk->'heading_path', '[]'::jsonb))),
            v_chunk->>'section_path',
            nullif(v_chunk->>'char_start', '')::integer,
            nullif(v_chunk->>'char_end', '')::integer,
            v_chunk->>'source_url',
            v_chunk->>'final_url',
            v_chunk->>'content_sha256',
            v_chunk->>'content_fingerprint',
            (v_chunk->>'extracted_at')::timestamptz,
            array(select jsonb_array_elements_text(coalesce(v_chunk->'access_labels', '[]'::jsonb))),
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
        v_result_chunks := v_result_chunks || jsonb_build_array(
            jsonb_build_object(
                'chunk_id', v_chunk->>'chunk_id',
                'chunk_sha256', v_chunk->>'chunk_sha256'
            )
        );
    end loop;

    return jsonb_build_object(
        'document_id', v_document.document_id,
        'revision_id', v_revision.revision_id,
        'chunks', v_result_chunks
    );
end
$$;
