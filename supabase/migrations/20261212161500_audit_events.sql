create table if not exists public.audit_events (
    id uuid primary key default gen_random_uuid(),
    occurred_at timestamptz not null default now(),
    actor_user_id text not null,
    actor_type text not null check (actor_type in ('user', 'api_key', 'service')),
    action text not null check (length(trim(action)) > 0),
    outcome text not null check (outcome in ('allowed', 'denied')),
    reason text not null,
    organization_id text,
    collection_id text,
    resource_type text,
    resource_id text,
    detail jsonb not null default '{}'::jsonb,
    policy_version text not null
);

create index if not exists audit_events_org_time_idx
    on public.audit_events (organization_id, occurred_at desc);
create index if not exists audit_events_actor_time_idx
    on public.audit_events (actor_user_id, occurred_at desc);
create index if not exists audit_events_outcome_time_idx
    on public.audit_events (outcome, occurred_at desc);

alter table public.audit_events enable row level security;
revoke all on public.audit_events from anon, authenticated;

create or replace function public.audit_events_reject_change()
returns trigger
language plpgsql
as $$
begin
    raise exception 'audit_events is append-only';
end;
$$;

drop trigger if exists audit_events_no_row_change on public.audit_events;
create trigger audit_events_no_row_change
    before update or delete on public.audit_events
    for each row execute function public.audit_events_reject_change();

drop trigger if exists audit_events_no_truncate on public.audit_events;
create trigger audit_events_no_truncate
    before truncate on public.audit_events
    for each statement execute function public.audit_events_reject_change();
