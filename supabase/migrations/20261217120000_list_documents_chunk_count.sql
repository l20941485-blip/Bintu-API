-- Add chunk_count (chunks of the newest revision) to list_bintu_documents.
-- The newest revision is chosen exactly as in get_bintu_document_details.

drop function if exists public.list_bintu_documents(uuid, uuid, uuid[], integer, integer);

create function public.list_bintu_documents(
    p_user_id uuid,
    p_organization_id uuid,
    p_collection_ids uuid[],
    p_limit integer default 20,
    p_offset integer default 0
)
returns table (
    document_id uuid,
    canonical_url text,
    title text,
    source_type text,
    created_at timestamptz,
    updated_at timestamptz,
    revision_count bigint,
    chunk_count bigint,
    total bigint
)
language sql
security definer
set search_path = ''
as $$
    select
        d.document_id,
        d.canonical_url,
        d.title,
        d.source_type,
        d.created_at,
        d.updated_at,
        count(r.revision_id)::bigint,
        coalesce((
            select count(*)
            from public.rag_chunks c
            where c.revision_id = (
                select lr.revision_id
                from public.document_revisions lr
                where lr.document_id = d.document_id
                order by lr.extracted_at desc, lr.created_at desc
                limit 1
            )
        ), 0)::bigint,
        count(*) over ()::bigint
    from public.documents d
    left join public.document_revisions r on r.document_id = d.document_id
    where (
        (d.owner_user_id = p_user_id and d.organization_id is null)
        or (
            d.organization_id = p_organization_id
            and (
                d.collection_id is null
                or d.collection_id = any(coalesce(p_collection_ids, '{}'::uuid[]))
            )
        )
    )
    group by d.document_id
    order by d.updated_at desc, d.document_id asc
    limit greatest(coalesce(p_limit, 20), 1)
    offset greatest(coalesce(p_offset, 0), 0);
$$;

revoke all on function public.list_bintu_documents(uuid, uuid, uuid[], integer, integer)
    from public, anon, authenticated;
grant execute on function public.list_bintu_documents(uuid, uuid, uuid[], integer, integer)
    to service_role;
