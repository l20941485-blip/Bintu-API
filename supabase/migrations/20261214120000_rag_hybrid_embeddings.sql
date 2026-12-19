create extension if not exists vector with schema extensions;

create table if not exists public.rag_chunk_embeddings (
    document_id uuid not null,
    chunk_id text not null,
    window_index integer not null,
    embedding extensions.vector(384) not null,
    embedding_model text not null,
    chunk_sha256 text not null,
    created_at timestamptz not null default now(),
    primary key (document_id, chunk_id, window_index),
    foreign key (document_id, chunk_id)
        references public.rag_chunks (document_id, chunk_id) on delete cascade
);

create index if not exists rag_chunk_embeddings_model_idx
    on public.rag_chunk_embeddings (embedding_model);

alter table public.rag_chunk_embeddings enable row level security;

create or replace function public.search_authorized_rag_chunks_hybrid(
    p_query text,
    p_query_embedding extensions.vector(384),
    p_embedding_model text,
    p_limit integer,
    p_access_labels text[],
    p_user_id uuid,
    p_permitted_collection_ids uuid[],
    p_organization_id uuid,
    p_document_id uuid default null,
    p_keyword_weight double precision default 0.2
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
security definer
set search_path = ''
as $$
    with raw_terms as (
        select distinct term
        from unnest(regexp_split_to_array(lower(trim(p_query)), '\W+')) as term
        where term <> ''
    ),
    stop as (
        select array[
            'a','an','and','are','as','at','be','by','can','did','do','does',
            'for','from','how','i','if','in','is','it','of','on','or','so',
            'that','the','this','to','was','what','when','where','which',
            'who','why','will','with','you'
        ] as words
    ),
    query_terms as (
        select r.term
        from raw_terms r, stop s
        where r.term <> all (s.words)
        union all
        select r.term
        from raw_terms r, stop s
        where not exists (
            select 1 from raw_terms r2 where r2.term <> all (s.words)
        )
    ),
    authorized as (
        select
            c.chunk_id, c.revision_id, c.document_id, c.text, c.chunk_sha256,
            c.source_url, c.final_url, c.heading_path, c.access_labels,
            c.char_start, c.char_end, c.quote, c.citation_origin
        from public.rag_chunks c
        join public.documents d on d.document_id = c.document_id
        where (
            (
                d.visibility = 'public'
                and (
                    coalesce(cardinality(p_access_labels), 0) = 0
                    or c.access_labels && p_access_labels
                )
            )
            or d.owner_user_id = p_user_id
            or (
                d.organization_id = p_organization_id
                and (
                    d.collection_id is null
                    or d.collection_id = any(coalesce(p_permitted_collection_ids, '{}'::uuid[]))
                )
            )
        )
        and (p_document_id is null or c.document_id = p_document_id)
        and c.revision_id = (
            select r.revision_id
            from public.document_revisions r
            where r.document_id = c.document_id
              and r.status = 'active'
            order by r.extracted_at desc, r.created_at desc
            limit 1
        )
    ),
    matches as (
        select a.document_id, a.chunk_id, q.term
        from authorized a
        cross join query_terms q
        where lower(a.text) ~* ('\m' || q.term || '\M')
           or exists (
               select 1
               from unnest(a.heading_path) h
               where lower(h) ~* ('\m' || q.term || '\M')
           )
    ),
    corpus as (
        select count(*)::double precision as n from authorized
    ),
    term_weights as (
        select
            q.term,
            ln(1 + (corpus.n + 1) / (count(distinct (m.document_id, m.chunk_id)) + 1)) as w
        from query_terms q
        cross join corpus
        left join matches m on m.term = q.term
        group by q.term, corpus.n
    ),
    total_weight as (
        select greatest(coalesce(sum(w), 0), 1e-9) as total from term_weights
    ),
    chunk_scores as (
        select m.document_id, m.chunk_id, sum(w.w) as matched
        from matches m
        join term_weights w on w.term = m.term
        group by m.document_id, m.chunk_id
    ),
    semantic as (
        select
            e.document_id,
            e.chunk_id,
            max(1 - (e.embedding operator(extensions.<=>) p_query_embedding)) as cosine
        from public.rag_chunk_embeddings e
        join authorized a
          on a.document_id = e.document_id and a.chunk_id = e.chunk_id
         and a.chunk_sha256 = e.chunk_sha256
        where e.embedding_model = p_embedding_model
        group by e.document_id, e.chunk_id
    )
    select
        a.chunk_id, a.revision_id, a.document_id, a.text,
        (
            coalesce(s.cosine, 0)
            + greatest(coalesce(p_keyword_weight, 0.2), 0)
              * coalesce(cs.matched / t.total, 0)
        )::double precision as score,
        a.source_url, a.final_url, a.heading_path, a.access_labels,
        a.char_start, a.char_end, a.quote, a.citation_origin
    from authorized a
    left join chunk_scores cs
      on cs.document_id = a.document_id and cs.chunk_id = a.chunk_id
    left join semantic s
      on s.document_id = a.document_id and s.chunk_id = a.chunk_id
    cross join total_weight t
    where cs.matched > 0 or s.cosine is not null
    order by score desc, a.char_start asc nulls last, a.document_id asc, a.chunk_id asc
    limit greatest(coalesce(p_limit, 8), 1);
$$;

revoke all on function public.search_authorized_rag_chunks_hybrid(
    text, extensions.vector, text, integer, text[], uuid, uuid[], uuid, uuid, double precision
) from public, anon, authenticated;

grant execute on function public.search_authorized_rag_chunks_hybrid(
    text, extensions.vector, text, integer, text[], uuid, uuid[], uuid, uuid, double precision
) to service_role;

create or replace function public.store_rag_chunk_embeddings(p_rows jsonb)
returns integer
language plpgsql
security definer
set search_path = ''
as $$
declare
    v_count integer;
begin
    insert into public.rag_chunk_embeddings (document_id, chunk_id, window_index, embedding, embedding_model, chunk_sha256)
    select
        (r ->> 'document_id')::uuid,
        r ->> 'chunk_id',
        (r ->> 'window_index')::integer,
        (r ->> 'embedding')::extensions.vector(384),
        r ->> 'embedding_model',
        r ->> 'chunk_sha256'
    from jsonb_array_elements(p_rows) as r
    on conflict (document_id, chunk_id, window_index) do update
        set embedding = excluded.embedding,
            embedding_model = excluded.embedding_model,
            chunk_sha256 = excluded.chunk_sha256;
    get diagnostics v_count = row_count;
    return v_count;
end;
$$;

revoke all on function public.store_rag_chunk_embeddings(jsonb)
    from public, anon, authenticated;
grant execute on function public.store_rag_chunk_embeddings(jsonb) to service_role;
