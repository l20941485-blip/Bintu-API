create table if not exists public.organization_invites (
    id uuid primary key default gen_random_uuid(),
    organization_id uuid not null references public.organizations(id) on delete cascade,
    email text not null check (length(trim(email)) > 0),
    role text not null check (role in ('admin', 'member', 'viewer')),
    token_hash text not null unique,
    invited_by uuid not null references public.users(id) on delete cascade,
    status text not null default 'pending'
        check (status in ('pending', 'accepted', 'revoked')),
    expires_at timestamptz not null default now() + interval '7 days',
    created_at timestamptz not null default now()
);

create unique index if not exists organization_invites_one_pending
    on public.organization_invites (organization_id, lower(email))
    where status = 'pending';

-- No policies on purpose: only the service role (which bypasses RLS) may touch invites.
alter table public.organization_invites enable row level security;

create or replace function public.create_organization(p_name text, p_user_id uuid)
returns uuid
language plpgsql
security definer
set search_path = public, pg_temp
as $$
declare
    v_org uuid;
begin
    if length(trim(coalesce(p_name, ''))) = 0 then
        raise exception 'Organization name is required' using errcode = '22023';
    end if;
    if (select count(*) from public.organizations where created_by = p_user_id) >= 10 then
        raise exception 'Organization limit reached' using errcode = '53400';
    end if;
    insert into public.organizations (name, created_by)
    values (trim(p_name), p_user_id)
    returning id into v_org;
    insert into public.organization_members (organization_id, user_id, role)
    values (v_org, p_user_id, 'owner');
    return v_org;
end;
$$;

create or replace function public.accept_organization_invite(
    p_token_hash text, p_user_id uuid, p_email text)
returns uuid
language plpgsql
security definer
set search_path = public, pg_temp
as $$
declare
    v_invite public.organization_invites%rowtype;
begin
    select * into v_invite
    from public.organization_invites
    where token_hash = p_token_hash and status = 'pending' and expires_at > now()
    for update;
    if not found then
        raise exception 'Invite is invalid or expired' using errcode = 'P0002';
    end if;
    if lower(v_invite.email) <> lower(coalesce(p_email, '')) then
        raise exception 'Invite was sent to a different email' using errcode = '42501';
    end if;
    insert into public.organization_members (organization_id, user_id, role)
    values (v_invite.organization_id, p_user_id, v_invite.role)
    on conflict (organization_id, user_id) do nothing;
    update public.organization_invites set status = 'accepted' where id = v_invite.id;
    return v_invite.organization_id;
end;
$$;

revoke all on function public.create_organization(text, uuid) from public, anon, authenticated;
revoke all on function public.accept_organization_invite(text, uuid, text) from public, anon, authenticated;
grant execute on function public.create_organization(text, uuid) to service_role;
grant execute on function public.accept_organization_invite(text, uuid, text) to service_role;
