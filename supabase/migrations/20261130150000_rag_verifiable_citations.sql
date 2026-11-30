-- Add verifiable, document-anchored RAG citations.
--
-- exact_source_span: quote and offsets were validated against revision source text.
-- chunk_evidence: retrieved chunk is evidence, but no exact source span is claimed.
-- bounded_excerpt: bounded real chunk prefix; no precise source anchoring is claimed.

begin;

alter table public.rag_chunks
    add column if not exists quote text not null default '',
    add column if not exists citation_origin text not null default 'chunk_evidence';

create or replace function public.ingest_rag_revision(
    p_document jsonb,
    p_revision jsonb,
    p_chunks jsonb
)
returns jsonb
language plpgsql
security invoker
set search_path = ''
as $$
declare
    v_document public.rag_documents;
    v_revision public.rag_document_revisions;
    v_chunk jsonb;
    v_chunk_id text;
    v_chunk_sha256 text;
    v_owner_identity text;
    v_canonical_url text;
    v_source_type text;
    v_chunk_count integer;
    v_all_chunks_are_docs boolean;
begin
    v_owner_identity := nullif(btrim(p_document->>'owner_identity'), '');
    v_canonical_url := nullif(btrim(p_document->>'canonical_url'), '');
    v_source_type := coalesce(nullif(btrim(p_document->>'source_type'), ''), 'web');

    if v_canonical_url is null then
        raise exception 'canonical_url is required for knowledge ingestion';
    end if;

    select
        count(*)::integer,
        coalesce(
            bool_and(
                exists (
                    select 1
                    from jsonb_array_elements_text(coalesce(elem->'access_labels', '[]'::jsonb)) as lbl
                    where lbl = 'docs'
                )
            ),
            false
        )
    into v_chunk_count, v_all_chunks_are_docs
    from jsonb_array_elements(coalesce(p_chunks, '[]'::jsonb)) as elem;

    if v_owner_identity is null then
        if v_chunk_count = 0 or not v_all_chunks_are_docs then
            raise exception 'owner_identity is required for user-owned knowledge ingestion';
        end if;
    end if;

    select *
    into v_document
    from public.rag_documents
    where coalesce(owner_identity, '') = coalesce(v_owner_identity, '')
      and canonical_url = v_canonical_url
      and source_type = v_source_type
    for update;

    if not found then
        insert into public.rag_documents (
            canonical_url,
            source_type,
            title,
            owner_identity
        )
        values (
            v_canonical_url,
            v_source_type,
            p_document->>'title',
            v_owner_identity
        )
        returning * into v_document;
    else
        update public.rag_documents
        set title = coalesce(p_document->>'title', public.rag_documents.title),
            updated_at = pg_catalog.now()
        where document_id = v_document.document_id
        returning * into v_document;
    end if;

    insert into public.rag_document_revisions (
        document_id,
        source_url,
        final_url,
        content_sha256,
        content_fingerprint,
        extracted_at,
        language,
        status,
        chunk_strategy,
        chunk_max_tokens,
        chunk_overlap_tokens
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
        nullif(btrim(coalesce(p_revision->>'chunk_strategy', '')), ''),
        (p_revision->>'chunk_max_tokens')::integer,
        (p_revision->>'chunk_overlap_tokens')::integer
    )
    on conflict (document_id, content_sha256) do update
    set final_url = excluded.final_url,
        content_fingerprint = excluded.content_fingerprint,
        extracted_at = excluded.extracted_at,
        language = excluded.language,
        status = excluded.status,
        chunk_strategy = excluded.chunk_strategy,
        chunk_max_tokens = excluded.chunk_max_tokens,
        chunk_overlap_tokens = excluded.chunk_overlap_tokens
    returning * into v_revision;

    delete from public.rag_chunks
    where revision_id = v_revision.revision_id;

    for v_chunk in select * from jsonb_array_elements(p_chunks)
    loop
        v_chunk_id := v_chunk->>'chunk_id';
        v_chunk_sha256 := v_chunk->>'chunk_sha256';

        insert into public.rag_chunks (
            chunk_id,
            revision_id,
            document_id,
            owner_identity,
            chunk_index,
            chunk_strategy,
            text,
            chunk_sha256,
            heading_path,
            section_path,
            char_start,
            char_end,
            quote,
            citation_origin,
            source_url,
            final_url,
            content_sha256,
            content_fingerprint,
            extracted_at,
            access_labels
        )
        values (
            v_chunk_id,
            v_revision.revision_id,
            v_document.document_id,
            v_document.owner_identity,
            (v_chunk->>'chunk_index')::integer,
            v_chunk->>'chunk_strategy',
            v_chunk->>'text',
            v_chunk_sha256,
            (
                select coalesce(array_agg(value::text), '{}')
                from jsonb_array_elements_text(v_chunk->'heading_path') as value
            ),
            v_chunk->>'section_path',
            (v_chunk->>'char_start')::integer,
            (v_chunk->>'char_end')::integer,
            coalesce(v_chunk->>'quote', ''),
            coalesce(v_chunk->>'citation_origin', 'chunk_evidence'),
            v_chunk->>'source_url',
            v_chunk->>'final_url',
            v_chunk->>'content_sha256',
            v_chunk->>'content_fingerprint',
            (v_chunk->>'extracted_at')::timestamptz,
            (
                select coalesce(array_agg(value::text), '{}')
                from jsonb_array_elements_text(v_chunk->'access_labels') as value
            )
        )
        on conflict (document_id, chunk_id) do update
        set revision_id = excluded.revision_id,
            owner_identity = excluded.owner_identity,
            chunk_index = excluded.chunk_index,
            chunk_strategy = excluded.chunk_strategy,
            text = excluded.text,
            chunk_sha256 = excluded.chunk_sha256,
            heading_path = excluded.heading_path,
            section_path = excluded.section_path,
            char_start = excluded.char_start,
            char_end = excluded.char_end,
            quote = excluded.quote,
            citation_origin = excluded.citation_origin,
            source_url = excluded.source_url,
            final_url = excluded.final_url,
            content_sha256 = excluded.content_sha256,
            content_fingerprint = excluded.content_fingerprint,
            extracted_at = excluded.extracted_at,
            access_labels = excluded.access_labels;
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

drop function if exists public.search_rag_chunks(
    text,
    integer,
    text[],
    text,
    text
);

create or replace function public.search_rag_chunks(
    p_query text,
    p_limit integer,
    p_access_labels text[],
    p_owner_identity text,
    p_document_id text default null
)
returns table (
    chunk_id text,
    revision_id uuid,
    document_id uuid,
    text text,
    score double precision,
    source_url text,
    final_url text,
    heading_path text[],
    access_labels text[],
    char_start integer,
    char_end integer,
    quote text,
    citation_origin text
)
language sql
security invoker
set search_path = ''
as $$
    with query_terms as (
        select term
        from unnest(
            regexp_split_to_array(
                lower(trim(p_query)),
                '\W+'
            )
        ) as term
        where term <> ''
    ),
    scored_chunks as (
        select
            chunk.chunk_id,
            chunk.revision_id,
            chunk.document_id,
            chunk.text,
            chunk.source_url,
            chunk.final_url,
            chunk.heading_path,
            chunk.access_labels,
            chunk.char_start,
            chunk.char_end,
            chunk.quote,
            chunk.citation_origin,
            (
                select count(*)
                from query_terms
                where lower(chunk.text) ~* ('\m' || query_terms.term || '\M')
                   or exists (
                        select 1
                        from unnest(chunk.heading_path) as heading
                        where lower(heading) ~* ('\m' || query_terms.term || '\M')
                   )
            )::double precision / greatest(
                (select count(*) from query_terms),
                1
            ) as score
        from public.rag_chunks chunk
        join public.rag_documents document
          on document.document_id = chunk.document_id
        where
            (
                p_access_labels is null
                or cardinality(p_access_labels) = 0
                or chunk.access_labels && p_access_labels
            )
            and (
                document.owner_identity is null
                or document.owner_identity = p_owner_identity
            )
            and (
                p_document_id is null
                or chunk.document_id::text = p_document_id
            )
            and chunk.revision_id = (
                select revision.revision_id
                from public.rag_document_revisions revision
                where revision.document_id = chunk.document_id
                order by revision.extracted_at desc, revision.created_at desc
                limit 1
            )
    )
    select
        chunk_id,
        revision_id,
        document_id,
        text,
        score,
        source_url,
        final_url,
        heading_path,
        access_labels,
        char_start,
        char_end,
        quote,
        citation_origin
    from scored_chunks
    where score > 0
    order by score desc, chunk_id asc
    limit greatest(coalesce(p_limit, 8), 1);
$$;

grant execute on function public.search_rag_chunks(
    text,
    integer,
    text[],
    text,
    text
)
    to service_role;

commit;
