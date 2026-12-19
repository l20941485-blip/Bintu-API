create or replace function public.enforce_organization_owner()
returns trigger
language plpgsql
as $$
declare
    v_other_owners integer;
begin
    if old.role <> 'owner'
       or (tg_op = 'UPDATE' and new.role = 'owner')
       or not exists (select 1 from public.organizations o where o.id = old.organization_id)
       or not exists (select 1 from public.users u where u.id = old.user_id) then
        if tg_op = 'DELETE' then
            return old;
        end if;
        return new;
    end if;

    perform 1
    from public.organization_members m
    where m.organization_id = old.organization_id and m.role = 'owner'
    for update;

    select count(*) into v_other_owners
    from public.organization_members m
    where m.organization_id = old.organization_id
      and m.role = 'owner'
      and m.user_id <> old.user_id;

    if v_other_owners = 0 then
        raise exception 'An organization must keep at least one owner'
            using errcode = '23514';
    end if;

    if tg_op = 'DELETE' then
        return old;
    end if;
    return new;
end;
$$;

drop trigger if exists organization_members_keep_owner on public.organization_members;
create trigger organization_members_keep_owner
    before update or delete on public.organization_members
    for each row execute function public.enforce_organization_owner();
