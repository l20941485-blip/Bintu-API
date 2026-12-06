alter table public.document_revisions
    add column if not exists source_text text;
