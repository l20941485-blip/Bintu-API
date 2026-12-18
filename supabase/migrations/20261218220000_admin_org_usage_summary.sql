create or replace function public.admin_org_usage_summary(
    p_organization_id uuid,
    p_from timestamptz,
    p_to timestamptz
)
returns table (day date, source text, feature text, quantity bigint, events bigint)
language sql
stable
security definer
set search_path = public
as $$
    select (e.occurred_at at time zone 'utc')::date,
           e.source,
           e.feature,
           sum(e.quantity)::bigint,
           count(*)::bigint
    from public.usage_events e
    where e.organization_id = p_organization_id
      and e.occurred_at >= p_from
      and e.occurred_at < p_to
    group by 1, 2, 3
    order by 1, 2, 3;
$$;

revoke all on function public.admin_org_usage_summary(uuid, timestamptz, timestamptz)
    from public, anon, authenticated;
grant execute on function public.admin_org_usage_summary(uuid, timestamptz, timestamptz)
    to service_role;
