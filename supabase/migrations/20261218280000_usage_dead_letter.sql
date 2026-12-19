create table if not exists public.usage_event_dead_letter (
    id uuid primary key default gen_random_uuid(),
    identity uuid not null,
    idempotency_key text not null,
    organization_id uuid,
    source text not null,
    feature text not null,
    quantity bigint not null,
    occurred_at timestamptz not null,
    reason text not null,
    attempts integer not null default 0,
    last_error text,
    created_at timestamptz not null default now(),
    last_attempt_at timestamptz,
    replayed_at timestamptz,
    unique (identity, idempotency_key)
);

create index if not exists usage_event_dead_letter_pending_idx
    on public.usage_event_dead_letter (created_at)
    where replayed_at is null;

alter table public.usage_event_dead_letter enable row level security;
revoke all on public.usage_event_dead_letter from public, anon, authenticated;
grant select, insert, update on public.usage_event_dead_letter to service_role;

create or replace function public.record_usage_dead_letter(
    p_identity uuid,
    p_idempotency_key text,
    p_organization_id uuid,
    p_source text,
    p_feature text,
    p_quantity bigint,
    p_occurred_at timestamptz,
    p_reason text,
    p_error text default null
)
returns void
language sql
security definer
set search_path = ''
as $$
    insert into public.usage_event_dead_letter (
        identity, idempotency_key, organization_id, source, feature,
        quantity, occurred_at, reason, attempts, last_error, last_attempt_at
    )
    values (
        p_identity, p_idempotency_key, p_organization_id, p_source, p_feature,
        greatest(coalesce(p_quantity, 0), 0), p_occurred_at, p_reason, 1, p_error, now()
    )
    on conflict (identity, idempotency_key) do update
        set attempts = public.usage_event_dead_letter.attempts + 1,
            last_error = excluded.last_error,
            last_attempt_at = now()
        where public.usage_event_dead_letter.replayed_at is null;
$$;

create or replace function public.list_usage_dead_letters(p_limit integer default 100)
returns setof public.usage_event_dead_letter
language sql
security definer
set search_path = ''
as $$
    select * from public.usage_event_dead_letter
    where replayed_at is null
    order by created_at
    limit greatest(least(coalesce(p_limit, 100), 1000), 1);
$$;

create or replace function public.mark_usage_dead_letter(
    p_id uuid,
    p_replayed boolean,
    p_error text default null
)
returns void
language sql
security definer
set search_path = ''
as $$
    update public.usage_event_dead_letter
    set attempts = attempts + 1,
        last_attempt_at = now(),
        last_error = case when p_replayed then null else p_error end,
        replayed_at = case when p_replayed then now() else null end
    where id = p_id;
$$;

revoke all on function public.record_usage_dead_letter(uuid, text, uuid, text, text, bigint, timestamptz, text, text) from public, anon, authenticated;
revoke all on function public.list_usage_dead_letters(integer) from public, anon, authenticated;
revoke all on function public.mark_usage_dead_letter(uuid, boolean, text) from public, anon, authenticated;
grant execute on function public.record_usage_dead_letter(uuid, text, uuid, text, text, bigint, timestamptz, text, text) to service_role;
grant execute on function public.list_usage_dead_letters(integer) to service_role;
grant execute on function public.mark_usage_dead_letter(uuid, boolean, text) to service_role;
