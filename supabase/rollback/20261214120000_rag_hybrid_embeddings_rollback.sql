do $$
declare r record;
begin
  for r in
    select p.oid::regprocedure as sig
    from pg_proc p
    join pg_namespace n on n.oid = p.pronamespace
    where n.nspname = 'public'
      and p.proname in ('search_authorized_rag_chunks_hybrid', 'store_rag_chunk_embeddings')
  loop
    execute format('drop function if exists %s', r.sig);
  end loop;
end $$;

drop table if exists public.rag_chunk_embeddings;
