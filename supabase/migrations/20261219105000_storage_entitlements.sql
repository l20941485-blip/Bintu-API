insert into public.plan_entitlements (plan_id, feature, quantity_limit)
select p.id, 'storage_bytes', v.quantity_limit
from public.plans p
join (values
    ('free',      536870912::bigint),
    ('hobby',    1073741824::bigint),
    ('standard', 4294967296::bigint),
    ('scale',    6442450944::bigint)
) as v(plan_name, quantity_limit) on v.plan_name = p.name
on conflict (plan_id, feature) do nothing;

create or replace function public.check_bintu_storage(
    p_user_id uuid,
    p_organization_id uuid,
    p_additional_bytes bigint
)
returns jsonb
language plpgsql
security definer
set search_path = ''
as $$
declare
    v_sub public.subscriptions%rowtype;
    v_plan uuid;
    v_base bigint;
    v_addon bigint := 0;
    v_limit bigint;
    v_used bigint;
    v_add bigint := greatest(coalesce(p_additional_bytes, 0), 0);
begin
    if auth.role() <> 'service_role' then
        raise insufficient_privilege using message = 'service_role_required';
    end if;

    select * into v_sub from public.subscriptions s
    where s.status in ('active', 'trialing')
      and (s.current_period_end is null or s.current_period_end > now())
      and ((p_organization_id is not null and s.organization_id = p_organization_id)
        or (p_organization_id is null and s.user_id = p_user_id and s.organization_id is null))
    order by s.created_at desc limit 1;

    if found then
        v_plan := v_sub.plan_id;
        select e.quantity_limit into v_base from public.entitlements e
        where e.subscription_id = v_sub.id and e.feature = 'storage_bytes';
        select coalesce(sum(e.quantity_limit), 0) into v_addon from public.entitlements e
        where e.subscription_id = v_sub.id and e.feature = 'storage_addon_bytes';
    else
        select pl.id into v_plan from public.plans pl where pl.name = 'free' and pl.active;
    end if;

    if v_base is null then
        select pe.quantity_limit into v_base from public.plan_entitlements pe
        where pe.plan_id = v_plan and pe.feature = 'storage_bytes';
    end if;
    if v_base is null then
        return jsonb_build_object('allowed', false, 'reason', 'feature_not_entitled');
    end if;

    v_limit := v_base + v_addon;

    select coalesce(sum(octet_length(r.source_text)), 0)::bigint into v_used
    from public.document_revisions r
    join public.documents d on d.document_id = r.document_id
    where (p_organization_id is not null and d.organization_id = p_organization_id)
       or (p_organization_id is null and d.owner_user_id = p_user_id and d.organization_id is null);

    return jsonb_build_object(
        'allowed', v_used + v_add <= v_limit,
        'reason', case when v_used + v_add <= v_limit then 'ok' else 'storage_exceeded' end,
        'used', v_used,
        'limit', v_limit,
        'base_limit', v_base,
        'addon', v_addon,
        'remaining', greatest(v_limit - v_used, 0)
    );
end
$$;

revoke all on function public.check_bintu_storage(uuid, uuid, bigint) from public, anon, authenticated;
grant execute on function public.check_bintu_storage(uuid, uuid, bigint) to service_role;
