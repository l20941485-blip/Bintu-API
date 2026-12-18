create table if not exists public.plan_entitlements (
    plan_id uuid not null references public.plans(id) on delete cascade,
    feature text not null,
    quantity_limit bigint,
    primary key (plan_id, feature),
    check (quantity_limit is null or quantity_limit >= 0)
);

create table if not exists public.cache_usage_weights (
    feature text primary key,
    multiplier numeric not null check (multiplier >= 0 and multiplier <= 1)
);

alter table public.plan_entitlements enable row level security;
alter table public.cache_usage_weights enable row level security;
revoke all on public.plan_entitlements, public.cache_usage_weights from public, anon, authenticated;

insert into public.plans (name, description) values
    ('free', 'Free plan'),
    ('hobby', 'Hobby plan'),
    ('standard', 'Standard plan'),
    ('scale', 'Scale plan')
on conflict (name) do nothing;

insert into public.plan_entitlements (plan_id, feature, quantity_limit)
select p.id, v.feature, v.quantity_limit
from public.plans p
join (values
    ('free',     'context_tokens',      500000::bigint),
    ('free',     'chunk_tokens',       4000000::bigint),
    ('hobby',    'context_tokens',    10000000::bigint),
    ('hobby',    'chunk_tokens',      80000000::bigint),
    ('standard', 'context_tokens',    60000000::bigint),
    ('standard', 'chunk_tokens',     480000000::bigint),
    ('scale',    'context_tokens',   300000000::bigint),
    ('scale',    'chunk_tokens',    2400000000::bigint)
) as v(plan_name, feature, quantity_limit) on v.plan_name = p.name
on conflict (plan_id, feature) do nothing;

insert into public.cache_usage_weights (feature, multiplier) values
    ('context_tokens', 0.2),
    ('chunk_tokens', 1.0)
on conflict (feature) do nothing;

create or replace function public.assign_bintu_plan(
    p_plan_name text,
    p_user_id uuid default null,
    p_organization_id uuid default null,
    p_period_days integer default 30
)
returns uuid
language plpgsql
security definer
set search_path = ''
as $$
declare
    v_plan_id uuid;
    v_subscription_id uuid;
begin
    if auth.role() <> 'service_role' then
        raise insufficient_privilege using message = 'service_role_required';
    end if;
    if (p_user_id is null) = (p_organization_id is null) then
        raise exception 'exactly_one_owner_required' using errcode = '22023';
    end if;

    select id into v_plan_id from public.plans where name = p_plan_name and active;
    if v_plan_id is null then
        raise exception 'unknown_plan' using errcode = '22023';
    end if;

    update public.subscriptions
    set status = 'canceled'
    where status in ('trialing', 'active')
      and (
          (p_organization_id is not null and organization_id = p_organization_id)
          or (p_user_id is not null and user_id = p_user_id)
      );

    insert into public.subscriptions (
        user_id, organization_id, plan_id, status, current_period_start, current_period_end
    )
    values (
        p_user_id, p_organization_id, v_plan_id, 'active',
        now(), now() + make_interval(days => greatest(p_period_days, 1))
    )
    returning id into v_subscription_id;

    insert into public.entitlements (subscription_id, feature, quantity_limit)
    select v_subscription_id, pe.feature, pe.quantity_limit
    from public.plan_entitlements pe
    where pe.plan_id = v_plan_id;

    return v_subscription_id;
end
$$;

create or replace function public.renew_bintu_subscriptions()
returns integer
language plpgsql
security definer
set search_path = ''
as $$
declare
    v_count integer;
begin
    if auth.role() <> 'service_role' then
        raise insufficient_privilege using message = 'service_role_required';
    end if;
    update public.subscriptions
    set current_period_start = now(),
        current_period_end = now() + interval '30 days'
    where status = 'active' and current_period_end <= now();
    get diagnostics v_count = row_count;
    return v_count;
end
$$;

create or replace function public.check_bintu_entitlement(
    p_user_id uuid,
    p_organization_id uuid,
    p_feature text
)
returns jsonb
language plpgsql
security definer
set search_path = ''
as $$
declare
    v_limit bigint;
    v_used bigint;
    v_subscription_id uuid;
    v_period_start timestamptz;
    v_period_end timestamptz;
begin
    if auth.role() <> 'service_role' then
        if auth.uid() is distinct from p_user_id then
            raise insufficient_privilege using message = 'principal_mismatch';
        end if;
        if p_organization_id is not null
           and not bintu_private.is_organization_member(p_organization_id, p_user_id) then
            raise insufficient_privilege using message = 'organization_membership_required';
        end if;
    end if;

    select s.id, s.current_period_start, s.current_period_end
    into v_subscription_id, v_period_start, v_period_end
    from public.subscriptions s
    where s.status in ('trialing', 'active')
      and now() >= s.current_period_start
      and now() < s.current_period_end
      and (
          (p_organization_id is not null and s.organization_id = p_organization_id)
          or (p_organization_id is null and s.user_id = p_user_id)
      )
    order by s.created_at desc
    limit 1;

    if v_subscription_id is null then
        return jsonb_build_object(
            'allowed', false,
            'reason', 'subscription_required',
            'remaining', 0,
            'limit', 0
        );
    end if;

    select e.quantity_limit into v_limit
    from public.entitlements e
    where e.subscription_id = v_subscription_id and e.feature = p_feature;

    if not found then
        return jsonb_build_object(
            'allowed', false,
            'reason', 'feature_not_entitled',
            'remaining', 0,
            'limit', 0
        );
    end if;

    select coalesce(ceil(sum(
        case
            when u.feature = p_feature then u.quantity::numeric
            else u.quantity::numeric * coalesce(w.multiplier, 1)
        end
    )), 0)::bigint
    into v_used
    from public.usage_events u
    left join public.cache_usage_weights w on w.feature = p_feature
    where u.feature in (p_feature, p_feature || '_cached')
      and u.occurred_at >= v_period_start
      and (
          (p_organization_id is not null and u.organization_id = p_organization_id)
          or (p_organization_id is null and u.identity = p_user_id)
      );

    return jsonb_build_object(
        'allowed', v_limit is null or v_used < v_limit,
        'reason', case when v_limit is null or v_used < v_limit then 'within_limit' else 'quota_exhausted' end,
        'remaining', case when v_limit is null then null else greatest(v_limit - v_used, 0) end,
        'limit', v_limit,
        'period_end', v_period_end
    );
end
$$;

revoke all on function public.assign_bintu_plan(text, uuid, uuid, integer) from public, anon, authenticated;
revoke all on function public.renew_bintu_subscriptions() from public, anon, authenticated;
grant execute on function public.assign_bintu_plan(text, uuid, uuid, integer) to service_role;
grant execute on function public.renew_bintu_subscriptions() to service_role;
