alter table public.documents
  add column if not exists source_metadata jsonb not null default '{}'::jsonb;
