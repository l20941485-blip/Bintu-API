create or replace function public.admin_plan_status(
    p_user_id uuid,
    p_organization_id uuid
)
returns jsonb
language plpgsql
security definer
set search_path = ''
as $$
declare
    v_subscription_id uuid;
    v_plan_id uuid;
    v_status text;
    v_period_start timestamptz;
    v_period_end timestamptz;
    v_source text := 'subscription';
    v_plan_name text;
    v_features jsonb;
    v_storage jsonb;
begin
    if auth.role() <> 'service_role' then
        raise insufficient_privilege using message = 'service_role_required';
    end if;

    select s.id, s.plan_id, s.status, s.current_period_start, s.current_period_end
    into v_subscription_id, v_plan_id, v_status, v_period_start, v_period_end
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
        select pl.id into v_plan_id from public.plans pl where pl.name = 'free' and pl.active;
        v_source := 'fallback';
        v_status := 'active';
        v_period_start := date_trunc('month', now() at time zone 'utc') at time zone 'utc';
        v_period_end := v_period_start + interval '1 month';
    end if;

    select pl.name into v_plan_name from public.plans pl where pl.id = v_plan_id;

    v_storage := public.check_bintu_storage(p_user_id, p_organization_id, 0);

    select coalesce(jsonb_agg(jsonb_build_object(
        'feature', f.feature,
        'limit', f.eff_limit,
        'used', x.used,
        'remaining', case when f.eff_limit is null then null
                          else greatest(f.eff_limit - x.used, 0) end
    ) order by f.feature), '[]'::jsonb)
    into v_features
    from (
        select g.feature,
               case when g.feature = 'storage_bytes'
                    then (v_storage->>'limit')::bigint
                    else g.quantity_limit end as eff_limit
        from (
            select e.feature, e.quantity_limit
            from public.entitlements e
            where e.subscription_id = v_subscription_id
            union all
            select pe.feature, pe.quantity_limit
            from public.plan_entitlements pe
            where v_subscription_id is null and pe.plan_id = v_plan_id
        ) g
        where g.feature <> 'storage_addon_bytes'
    ) f
    cross join lateral (
        select case
            when f.feature = 'storage_bytes'
                then coalesce((v_storage->>'used')::bigint, 0)
            else (
                select coalesce(ceil(sum(
                    case
                        when u.feature = f.feature then u.quantity::numeric
                        else u.quantity::numeric * coalesce(w.multiplier, 1)
                    end
                )), 0)::bigint
                from public.usage_events u
                left join public.cache_usage_weights w on w.feature = f.feature
                where u.feature in (f.feature, f.feature || '_cached')
                  and u.occurred_at >= v_period_start
                  and (
                      (p_organization_id is not null and u.organization_id = p_organization_id)
                      or (p_organization_id is null and u.identity = p_user_id)
                  )
            )
        end as used
    ) x;

    return jsonb_build_object(
        'plan', v_plan_name,
        'status', v_status,
        'source', v_source,
        'period_start', v_period_start,
        'period_end', v_period_end,
        'features', v_features
    );
end
$$;

revoke all on function public.admin_plan_status(uuid, uuid) from public, anon, authenticated;
grant execute on function public.admin_plan_status(uuid, uuid) to service_role;
