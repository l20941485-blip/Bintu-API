alter table public.api_keys
    add column if not exists organization_id uuid
    references public.organizations(id) on delete cascade;

create index if not exists api_keys_organization_id_idx
    on public.api_keys (organization_id)
    where organization_id is not null;
