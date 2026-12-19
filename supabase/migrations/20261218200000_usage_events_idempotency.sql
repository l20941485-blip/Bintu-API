alter table public.usage_events
    add column if not exists idempotency_key text;

create unique index if not exists usage_events_identity_idempotency_uidx
    on public.usage_events (identity, idempotency_key)
    where idempotency_key is not null;

drop function if exists public.record_bintu_usage(uuid, uuid, text, text, bigint, timestamptz);

create or replace function public.record_bintu_usage(
    p_identity uuid,
    p_organization_id uuid,
    p_source text,
    p_feature text,
    p_quantity bigint,
    p_occurred_at timestamptz,
    p_idempotency_key text default null
)
returns uuid
language plpgsql
security definer
set search_path = ''
as $$
declare
    v_id uuid;
begin
    if auth.role() <> 'service_role' and auth.uid() is distinct from p_identity then
        raise insufficient_privilege using message = 'principal_mismatch';
    end if;

    insert into public.usage_events (
        identity, organization_id, source, feature, quantity, occurred_at, idempotency_key
    )
    values (
        p_identity, p_organization_id, p_source, p_feature,
        greatest(coalesce(p_quantity, 0), 0), coalesce(p_occurred_at, now()),
        p_idempotency_key
    )
    on conflict (identity, idempotency_key) where idempotency_key is not null
    do nothing
    returning id into v_id;

    if v_id is null then
        select u.id into v_id
        from public.usage_events u
        where u.identity = p_identity and u.idempotency_key = p_idempotency_key;
    end if;
    return v_id;
end
$$;

revoke all on function public.record_bintu_usage(uuid, uuid, text, text, bigint, timestamptz, text) from public, anon, authenticated;
grant execute on function public.record_bintu_usage(uuid, uuid, text, text, bigint, timestamptz, text) to service_role;
