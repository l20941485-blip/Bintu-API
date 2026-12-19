create table if not exists public.request_log (
    id uuid primary key default gen_random_uuid(),
    occurred_at timestamptz not null default now(),
    request_id text,
    user_id uuid not null references public.users(id) on delete cascade,
    organization_id uuid references public.organizations(id) on delete cascade,
    api_key_id uuid references public.api_keys(id) on delete set null,
    source text,
    method text not null,
    endpoint text not null,
    status_code integer not null,
    latency_ms integer not null check (latency_ms >= 0),
    feature text,
    quantity bigint check (quantity is null or quantity >= 0),
    cache_hit boolean not null default false,
    target_host text check (target_host is null or length(target_host) <= 253)
);

create index if not exists request_log_user_time_idx
    on public.request_log (user_id, occurred_at desc);
create index if not exists request_log_org_time_idx
    on public.request_log (organization_id, occurred_at desc)
    where organization_id is not null;
create index if not exists request_log_key_time_idx
    on public.request_log (api_key_id, occurred_at desc)
    where api_key_id is not null;
create index if not exists request_log_time_idx
    on public.request_log (occurred_at);

alter table public.request_log enable row level security;

create or replace function public.purge_request_log(p_days integer default 30)
returns bigint
language plpgsql
security definer
set search_path = public
as $$
declare
    v_deleted bigint;
begin
    delete from public.request_log
    where occurred_at < now() - make_interval(days => p_days);
    get diagnostics v_deleted = row_count;
    return v_deleted;
end;
$$;

revoke all on function public.purge_request_log(integer) from public, anon, authenticated;
grant execute on function public.purge_request_log(integer) to service_role;
