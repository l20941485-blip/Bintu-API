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

    if p_feature = any (array['rag.answer', 'rag.ingest']) then
        return jsonb_build_object(
            'allowed', true,
            'reason', 'unmetered',
            'remaining', null,
            'limit', null
        );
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
        select pe.quantity_limit into v_limit
        from public.plan_entitlements pe
        join public.plans pl on pl.id = pe.plan_id
        where pl.name = 'free' and pl.active and pe.feature = p_feature;

        if not found then
            return jsonb_build_object(
                'allowed', false,
                'reason', 'feature_not_entitled',
                'remaining', 0,
                'limit', 0
            );
        end if;

        v_period_start := date_trunc('month', now() at time zone 'utc') at time zone 'utc';
        v_period_end := v_period_start + interval '1 month';
    else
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
