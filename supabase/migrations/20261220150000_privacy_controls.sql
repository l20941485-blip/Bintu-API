-- Privacy controls: policy acceptance, data-request ledger, export, deletion, retention purge.
-- All functions are executable by service_role only; the API enforces roles before calling them.

create table if not exists public.policy_acceptances (
    user_id uuid not null references public.users(id) on delete cascade,
    document text not null check (document in ('terms', 'privacy')),
    version text not null check (length(trim(version)) > 0),
    accepted_at timestamptz not null default now(),
    primary key (user_id, document, version)
);
alter table public.policy_acceptances enable row level security;

create table if not exists public.data_requests (
    id uuid primary key default gen_random_uuid(),
    kind text not null check (
        kind in ('export_user', 'export_organization', 'delete_organization',
                 'delete_account', 'retention_purge')
    ),
    subject_hash text,
    detail jsonb not null default '{}'::jsonb,
    requested_at timestamptz not null default now()
);
alter table public.data_requests enable row level security;

create or replace function public.audit_events_reject_change()
returns trigger
language plpgsql
as $$
begin
    if tg_op in ('UPDATE', 'DELETE')
       and current_setting('bintu.privacy_job', true) = 'on' then
        if tg_op = 'DELETE' then
            return old;
        end if;
        return new;
    end if;
    raise exception 'audit_events is append-only';
end;
$$;

create or replace function public.privacy_hash(p_value text)
returns text
language sql
immutable
as $$
    select encode(sha256(convert_to(p_value, 'utf8')), 'hex')
$$;

create or replace function public.export_user_data(p_user_id uuid)
returns jsonb
language plpgsql
security definer
set search_path = public
as $$
declare
    result jsonb;
    v_knowledge jsonb := '[]'::jsonb;
begin
    if not exists (select 1 from public.users where id = p_user_id) then
        raise exception 'user_not_found';
    end if;

    if to_regclass('public.rag_documents') is not null then
        execute 'select coalesce(jsonb_agg(jsonb_build_object('
            || '''document_id'', g.document_id, ''canonical_url'', g.canonical_url, '
            || '''title'', g.title, ''created_at'', g.created_at)), ''[]''::jsonb) '
            || 'from public.rag_documents g where g.owner_identity = $1'
            into v_knowledge using p_user_id::text;
    end if;

    select jsonb_build_object(
        'exported_at', now(),
        'profile', (select to_jsonb(u) from public.users u where u.id = p_user_id),
        'memberships', coalesce((
            select jsonb_agg(to_jsonb(m))
            from public.organization_members m where m.user_id = p_user_id), '[]'::jsonb),
        'api_keys', coalesce((
            select jsonb_agg(jsonb_build_object(
                'id', k.id, 'name', k.name, 'scopes', k.scopes,
                'created_at', k.created_at, 'last_used_at', k.last_used_at,
                'revoked_at', k.revoked_at))
            from public.api_keys k where k.user_id = p_user_id), '[]'::jsonb),
        'feedback', coalesce((
            select jsonb_agg(to_jsonb(f))
            from public.feedback f where f.user_id = p_user_id), '[]'::jsonb),
        'request_log', coalesce((
            select jsonb_agg(to_jsonb(r)) from (
                select * from public.request_log where user_id = p_user_id
                order by occurred_at desc limit 10000) r), '[]'::jsonb),
        'usage_events', coalesce((
            select jsonb_agg(to_jsonb(e)) from (
                select * from public.usage_events where identity = p_user_id
                order by occurred_at desc limit 10000) e), '[]'::jsonb),
        'documents', coalesce((
            select jsonb_agg(to_jsonb(d))
            from public.documents d where d.owner_user_id = p_user_id), '[]'::jsonb),
        'collections', coalesce((
            select jsonb_agg(to_jsonb(c))
            from public.collections c where c.owner_user_id = p_user_id), '[]'::jsonb),
        'subscriptions', coalesce((
            select jsonb_agg(to_jsonb(s))
            from public.subscriptions s where s.user_id = p_user_id), '[]'::jsonb),
        'knowledge_documents', v_knowledge,
        'policy_acceptances', coalesce((
            select jsonb_agg(to_jsonb(a))
            from public.policy_acceptances a where a.user_id = p_user_id), '[]'::jsonb)
    ) into result;

    insert into public.data_requests (kind, subject_hash)
    values ('export_user', public.privacy_hash(p_user_id::text));
    return result;
end;
$$;

create or replace function public.export_organization_data(p_org_id uuid)
returns jsonb
language plpgsql
security definer
set search_path = public
as $$
declare
    result jsonb;
begin
    if not exists (select 1 from public.organizations where id = p_org_id) then
        raise exception 'organization_not_found';
    end if;

    select jsonb_build_object(
        'exported_at', now(),
        'organization', (select to_jsonb(o) from public.organizations o where o.id = p_org_id),
        'members', coalesce((
            select jsonb_agg(jsonb_build_object(
                'user_id', m.user_id, 'role', m.role, 'created_at', m.created_at))
            from public.organization_members m where m.organization_id = p_org_id), '[]'::jsonb),
        'invites', coalesce((
            select jsonb_agg(jsonb_build_object(
                'id', i.id, 'email', i.email, 'role', i.role, 'status', i.status,
                'expires_at', i.expires_at, 'created_at', i.created_at))
            from public.organization_invites i where i.organization_id = p_org_id), '[]'::jsonb),
        'collections', coalesce((
            select jsonb_agg(to_jsonb(c))
            from public.collections c where c.organization_id = p_org_id), '[]'::jsonb),
        'documents', coalesce((
            select jsonb_agg(to_jsonb(d))
            from public.documents d where d.organization_id = p_org_id), '[]'::jsonb),
        'subscriptions', coalesce((
            select jsonb_agg(to_jsonb(s))
            from public.subscriptions s where s.organization_id = p_org_id), '[]'::jsonb),
        'usage_by_feature', coalesce((
            select jsonb_agg(jsonb_build_object('feature', t.feature, 'total', t.total))
            from (select feature, sum(quantity) as total from public.usage_events
                  where organization_id = p_org_id group by feature) t), '[]'::jsonb)
    ) into result;

    insert into public.data_requests (kind, subject_hash)
    values ('export_organization', public.privacy_hash(p_org_id::text));
    return result;
end;
$$;

create or replace function public.delete_organization_data(p_org_id uuid)
returns jsonb
language plpgsql
security definer
set search_path = public
as $$
declare
    org_hash text;
    counts jsonb;
begin
    if not exists (select 1 from public.organizations where id = p_org_id) then
        raise exception 'organization_not_found';
    end if;
    org_hash := public.privacy_hash(p_org_id::text);

    counts := jsonb_build_object(
        'members', (select count(*) from public.organization_members
                    where organization_id = p_org_id),
        'invites', (select count(*) from public.organization_invites
                    where organization_id = p_org_id),
        'documents', (select count(*) from public.documents
                      where organization_id = p_org_id),
        'collections', (select count(*) from public.collections
                        where organization_id = p_org_id)
    );

    perform set_config('bintu.privacy_job', 'on', true);
    update public.audit_events
    set actor_user_id = 'deleted:' || left(public.privacy_hash(actor_user_id), 16),
        organization_id = 'deleted:' || left(org_hash, 16),
        collection_id = null,
        resource_id = case when resource_id is null then null
                           else 'deleted:' || left(public.privacy_hash(resource_id), 16) end,
        detail = '{}'::jsonb
    where organization_id = p_org_id::text;

    delete from public.organizations where id = p_org_id;

    insert into public.data_requests (kind, subject_hash, detail)
    values ('delete_organization', org_hash, counts);
    perform set_config('bintu.privacy_job', 'off', true);
    return counts;
end;
$$;

create or replace function public.delete_account_data(p_user_id uuid)
returns jsonb
language plpgsql
security definer
set search_path = public
as $$
declare
    v_email text;
    v_hash text;
begin
    if not exists (select 1 from public.users where id = p_user_id) then
        raise exception 'user_not_found';
    end if;

    if exists (
        select 1 from public.organizations o
        where (o.created_by = p_user_id or exists (
                select 1 from public.organization_members m
                where m.organization_id = o.id and m.user_id = p_user_id and m.role = 'owner'))
          and not exists (
                select 1 from public.organization_members x
                where x.organization_id = o.id and x.role = 'owner' and x.user_id <> p_user_id)
    ) then
        raise exception 'sole_owner';
    end if;

    update public.organizations o
    set created_by = (
        select m.user_id from public.organization_members m
        where m.organization_id = o.id and m.role = 'owner' and m.user_id <> p_user_id
        order by m.created_at limit 1)
    where o.created_by = p_user_id;

    v_hash := public.privacy_hash(p_user_id::text);
    select lower(email) into v_email from auth.users where id = p_user_id;

    perform set_config('bintu.privacy_job', 'on', true);
    update public.audit_events
    set actor_user_id = 'deleted:' || left(v_hash, 16),
        resource_id = case when resource_id = p_user_id::text
                           then 'deleted:' || left(v_hash, 16) else resource_id end,
        detail = '{}'::jsonb
    where actor_user_id = p_user_id::text;

    if to_regclass('public.rag_documents') is not null then
        execute 'delete from public.rag_documents where owner_identity = $1'
            using p_user_id::text;
    end if;

    if v_email is not null then
        delete from public.organization_invites where lower(email) = v_email;
    end if;

    insert into public.data_requests (kind, subject_hash)
    values ('delete_account', v_hash);
    perform set_config('bintu.privacy_job', 'off', true);

    delete from auth.users where id = p_user_id;
    return jsonb_build_object('deleted', true);
end;
$$;

create or replace function public.purge_expired_data()
returns jsonb
language plpgsql
security definer
set search_path = public
as $$
declare
    n_requests bigint;
    n_usage bigint;
    n_cache bigint;
    n_invites bigint;
    n_audit bigint;
    result jsonb;
begin
    delete from public.request_log where occurred_at < now() - interval '90 days';
    get diagnostics n_requests = row_count;
    delete from public.usage_events where occurred_at < now() - interval '13 months';
    get diagnostics n_usage = row_count;
    delete from public.scrape_cache where created_at < now() - interval '30 days';
    get diagnostics n_cache = row_count;
    delete from public.organization_invites
    where (status <> 'pending' and created_at < now() - interval '30 days')
       or (status = 'pending' and expires_at < now() - interval '30 days');
    get diagnostics n_invites = row_count;
    perform set_config('bintu.privacy_job', 'on', true);
    delete from public.audit_events where occurred_at < now() - interval '12 months';
    perform set_config('bintu.privacy_job', 'off', true);
    get diagnostics n_audit = row_count;

    result := jsonb_build_object(
        'request_log', n_requests, 'usage_events', n_usage, 'scrape_cache', n_cache,
        'organization_invites', n_invites, 'audit_events', n_audit);
    insert into public.data_requests (kind, detail) values ('retention_purge', result);
    return result;
end;
$$;

revoke all on function public.privacy_hash(text) from public, anon, authenticated;
revoke all on function public.export_user_data(uuid) from public, anon, authenticated;
revoke all on function public.export_organization_data(uuid) from public, anon, authenticated;
revoke all on function public.delete_organization_data(uuid) from public, anon, authenticated;
revoke all on function public.delete_account_data(uuid) from public, anon, authenticated;
revoke all on function public.purge_expired_data() from public, anon, authenticated;
grant execute on function public.privacy_hash(text) to service_role;
grant execute on function public.export_user_data(uuid) to service_role;
grant execute on function public.export_organization_data(uuid) to service_role;
grant execute on function public.delete_organization_data(uuid) to service_role;
grant execute on function public.delete_account_data(uuid) to service_role;
grant execute on function public.purge_expired_data() to service_role;
