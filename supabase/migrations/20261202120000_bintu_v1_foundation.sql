-- Bintu-native identity, tenant, knowledge, billing, and metering baseline.

do $$
declare
    old_function record;
begin
    for old_function in
        select p.oid::regprocedure as signature
        from pg_proc p
        join pg_namespace n on n.oid = p.pronamespace
        where n.nspname = 'public'
          and p.proname in (
              'increment_developer_usage',
              'ingest_rag_revision',
              'search_rag_chunks',
              'list_rag_documents',
              'delete_rag_document',
              'get_rag_document_details'
          )
    loop
        execute format('drop function %s cascade', old_function.signature);
    end loop;
end
$$;

create table if not exists public.users (
    id uuid primary key references auth.users(id) on delete cascade,
    display_name text,
    created_at timestamptz not null default now()
);

insert into public.users (id)
select id from auth.users
on conflict (id) do nothing;

create or replace function public.handle_new_bintu_user()
returns trigger
language plpgsql
security definer
set search_path = ''
as $$
begin
    insert into public.users (id)
    values (new.id)
    on conflict (id) do nothing;
    return new;
end
$$;

drop trigger if exists on_auth_user_created on auth.users;
create trigger on_auth_user_created
    after insert on auth.users
    for each row execute function public.handle_new_bintu_user();

create table if not exists public.organizations (
    id uuid primary key default gen_random_uuid(),
    name text not null check (length(trim(name)) > 0),
    created_by uuid not null references public.users(id) on delete restrict,
    created_at timestamptz not null default now()
);

create table if not exists public.organization_members (
    organization_id uuid not null references public.organizations(id) on delete cascade,
    user_id uuid not null references public.users(id) on delete cascade,
    role text not null check (role in ('owner', 'admin', 'member', 'viewer')),
    created_at timestamptz not null default now(),
    primary key (organization_id, user_id)
);

create table if not exists public.collections (
    id uuid primary key default gen_random_uuid(),
    organization_id uuid references public.organizations(id) on delete cascade,
    owner_user_id uuid references public.users(id) on delete cascade,
    name text not null check (length(trim(name)) > 0),
    access_labels text[] not null default '{}',
    created_at timestamptz not null default now(),
    check (organization_id is not null or owner_user_id is not null)
);

create table if not exists public.collection_members (
    collection_id uuid not null references public.collections(id) on delete cascade,
    user_id uuid not null references public.users(id) on delete cascade,
    role text not null check (role in ('admin', 'member', 'viewer')),
    created_at timestamptz not null default now(),
    primary key (collection_id, user_id)
);

create schema if not exists bintu_private;
revoke all on schema bintu_private from public, anon, authenticated;

create or replace function bintu_private.is_organization_member(
    p_organization_id uuid,
    p_user_id uuid
)
returns boolean
language sql
stable
security definer
set search_path = ''
as $$
    select exists (
        select 1
        from public.organization_members m
        where m.organization_id = p_organization_id
          and m.user_id = p_user_id
    )
$$;

create or replace function bintu_private.can_write_organization(
    p_organization_id uuid,
    p_user_id uuid
)
returns boolean
language sql
stable
security definer
set search_path = ''
as $$
    select exists (
        select 1
        from public.organization_members m
        where m.organization_id = p_organization_id
          and m.user_id = p_user_id
          and m.role in ('owner', 'admin', 'member')
    )
$$;

create or replace function bintu_private.is_collection_member(
    p_collection_id uuid,
    p_user_id uuid
)
returns boolean
language sql
stable
security definer
set search_path = ''
as $$
    select exists (
        select 1
        from public.collection_members m
        where m.collection_id = p_collection_id
          and m.user_id = p_user_id
    )
$$;

create or replace function bintu_private.can_access_collection(
    p_collection_id uuid,
    p_user_id uuid
)
returns boolean
language sql
stable
security definer
set search_path = ''
as $$
    select exists (
        select 1
        from public.collections c
        where c.id = p_collection_id
          and (
              c.owner_user_id = p_user_id
              or bintu_private.is_collection_member(c.id, p_user_id)
              or bintu_private.is_organization_member(c.organization_id, p_user_id)
          )
    )
$$;

grant usage on schema bintu_private to authenticated, service_role;
grant execute on function bintu_private.is_organization_member(uuid, uuid),
    bintu_private.can_write_organization(uuid, uuid),
    bintu_private.is_collection_member(uuid, uuid),
    bintu_private.can_access_collection(uuid, uuid) to authenticated, service_role;

create table if not exists public.api_keys (
    id uuid primary key default gen_random_uuid(),
    user_id uuid not null references public.users(id) on delete cascade,
    key_hash text not null unique,
    name text not null check (length(trim(name)) > 0),
    scopes text[] not null default '{}',
    created_at timestamptz not null default now(),
    last_used_at timestamptz,
    revoked_at timestamptz
);

do $$
begin
    if to_regclass('public.documents') is null
       and to_regclass('public.rag_documents') is not null then
        alter table public.rag_documents rename to documents;
    end if;
    if to_regclass('public.document_revisions') is null
       and to_regclass('public.rag_document_revisions') is not null then
        alter table public.rag_document_revisions rename to document_revisions;
    end if;
end
$$;

create table if not exists public.documents (
    document_id uuid primary key default gen_random_uuid(),
    canonical_url text not null,
    source_type text not null default 'web',
    title text,
    owner_user_id uuid references public.users(id) on delete cascade,
    organization_id uuid references public.organizations(id) on delete cascade,
    collection_id uuid references public.collections(id) on delete set null,
    visibility text not null default 'personal'
        check (visibility in ('personal', 'organization', 'public')),
    created_at timestamptz not null default now(),
    updated_at timestamptz not null default now(),
    check (
        (visibility = 'public')
        or (visibility = 'personal' and owner_user_id is not null)
        or (visibility = 'organization' and organization_id is not null)
    )
);

alter table public.documents
    add column if not exists owner_user_id uuid references public.users(id) on delete cascade,
    add column if not exists organization_id uuid references public.organizations(id) on delete cascade,
    add column if not exists collection_id uuid references public.collections(id) on delete set null,
    add column if not exists visibility text not null default 'personal';

do $$
begin
    if exists (
        select 1 from information_schema.columns
        where table_schema = 'public'
          and table_name = 'documents'
          and column_name = 'owner_identity'
    ) then
        update public.documents
        set owner_user_id = owner_identity::uuid
        where owner_identity ~* '^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$'
          and exists (
              select 1 from public.users u
              where u.id::text = public.documents.owner_identity
          );
        delete from public.documents
        where owner_identity is not null and owner_user_id is null;
        update public.documents
        set visibility = case
            when owner_user_id is null then 'public'
            else 'personal'
        end;
        alter table public.documents drop column owner_identity;
    end if;
end
$$;

alter table public.documents
    drop constraint if exists rag_documents_canonical_url_source_type_key;

create unique index if not exists documents_personal_source_key
    on public.documents (owner_user_id, canonical_url, source_type)
    where visibility = 'personal';
create unique index if not exists documents_collection_source_key
    on public.documents (collection_id, canonical_url, source_type)
    where collection_id is not null;
create unique index if not exists documents_public_source_key
    on public.documents (canonical_url, source_type)
    where visibility = 'public';
create unique index if not exists documents_organization_source_key
    on public.documents (organization_id, canonical_url, source_type)
    where visibility = 'organization' and collection_id is null;

do $$
begin
    if not exists (
        select 1
        from pg_constraint
        where conrelid = 'public.documents'::regclass
          and conname = 'documents_visibility_owner_check'
    ) then
        alter table public.documents
            add constraint documents_visibility_owner_check check (
                (visibility = 'public'
                    and owner_user_id is null
                    and organization_id is null)
                or (visibility = 'personal'
                    and owner_user_id is not null
                    and organization_id is null)
                or (visibility = 'organization'
                    and organization_id is not null)
            );
    end if;
end
$$;
create unique index if not exists documents_public_source_key
    on public.documents (canonical_url, source_type)
    where visibility = 'public';

create table if not exists public.document_revisions (
    revision_id uuid primary key default gen_random_uuid(),
    document_id uuid not null references public.documents(document_id) on delete cascade,
    source_url text not null,
    final_url text,
    content_sha256 text not null,
    content_fingerprint text,
    extracted_at timestamptz not null,
    language text,
    status text not null default 'active',
    chunk_strategy text,
    chunk_max_tokens integer,
    chunk_overlap_tokens integer,
    created_at timestamptz not null default now(),
    unique (document_id, content_sha256)
);

alter table public.document_revisions
    add column if not exists chunk_strategy text,
    add column if not exists chunk_max_tokens integer,
    add column if not exists chunk_overlap_tokens integer;

create table if not exists public.rag_chunks (
    chunk_id text primary key,
    revision_id uuid not null references public.document_revisions(revision_id) on delete cascade,
    document_id uuid not null references public.documents(document_id) on delete cascade,
    chunk_index integer not null,
    chunk_strategy text not null,
    text text not null,
    chunk_sha256 text not null,
    heading_path text[] not null default '{}',
    section_path text,
    char_start integer,
    char_end integer,
    source_url text not null,
    final_url text,
    content_sha256 text not null,
    content_fingerprint text,
    extracted_at timestamptz not null,
    access_labels text[] not null default '{}',
    quote text not null default '',
    citation_origin text not null default 'chunk_evidence',
    created_at timestamptz not null default now()
);

alter table public.rag_chunks
    add column if not exists quote text not null default '',
    add column if not exists citation_origin text not null default 'chunk_evidence';

do $$
begin
    if exists (
        select 1 from information_schema.columns
        where table_schema = 'public'
          and table_name = 'rag_chunks'
          and column_name = 'owner_identity'
    ) then
        alter table public.rag_chunks drop column owner_identity;
    end if;
end
$$;

create index if not exists rag_chunks_revision_id_idx
    on public.rag_chunks (revision_id, chunk_index);
create index if not exists rag_chunks_document_id_idx
    on public.rag_chunks (document_id);
create index if not exists rag_chunks_access_labels_idx
    on public.rag_chunks using gin (access_labels);

create table if not exists public.plans (
    id uuid primary key default gen_random_uuid(),
    name text not null unique,
    description text,
    active boolean not null default true,
    created_at timestamptz not null default now()
);

create table if not exists public.subscriptions (
    id uuid primary key default gen_random_uuid(),
    user_id uuid references public.users(id) on delete cascade,
    organization_id uuid references public.organizations(id) on delete cascade,
    plan_id uuid not null references public.plans(id) on delete restrict,
    status text not null check (status in ('trialing', 'active', 'past_due', 'canceled', 'expired')),
    current_period_start timestamptz not null,
    current_period_end timestamptz not null,
    created_at timestamptz not null default now(),
    check ((user_id is null) <> (organization_id is null))
);

create table if not exists public.entitlements (
    id uuid primary key default gen_random_uuid(),
    subscription_id uuid not null references public.subscriptions(id) on delete cascade,
    feature text not null,
    quantity_limit bigint,
    created_at timestamptz not null default now(),
    unique (subscription_id, feature),
    check (quantity_limit is null or quantity_limit >= 0)
);

create table if not exists public.usage_events (
    id uuid primary key default gen_random_uuid(),
    identity uuid not null references public.users(id) on delete cascade,
    organization_id uuid references public.organizations(id) on delete cascade,
    source text not null,
    feature text not null,
    quantity bigint not null check (quantity >= 0),
    occurred_at timestamptz not null default now()
);

create index if not exists usage_events_identity_feature_time_idx
    on public.usage_events (identity, feature, occurred_at);
create index if not exists usage_events_org_feature_time_idx
    on public.usage_events (organization_id, feature, occurred_at);

alter table public.users enable row level security;
alter table public.organizations enable row level security;
alter table public.organization_members enable row level security;
alter table public.collections enable row level security;
alter table public.collection_members enable row level security;
alter table public.api_keys enable row level security;
alter table public.documents enable row level security;
alter table public.document_revisions enable row level security;
alter table public.rag_chunks enable row level security;
alter table public.plans enable row level security;
alter table public.subscriptions enable row level security;
alter table public.entitlements enable row level security;
alter table public.usage_events enable row level security;

drop policy if exists users_read_self on public.users;
create policy users_read_self on public.users
    for select to authenticated using (id = auth.uid());
drop policy if exists organizations_read_member on public.organizations;
create policy organizations_read_member on public.organizations
    for select to authenticated using (
        bintu_private.is_organization_member(organizations.id, auth.uid())
    );
drop policy if exists organization_members_read_member on public.organization_members;
create policy organization_members_read_member on public.organization_members
    for select to authenticated using (
        user_id = auth.uid()
        or bintu_private.is_organization_member(organization_members.organization_id, auth.uid())
    );
drop policy if exists collections_read_permitted on public.collections;
create policy collections_read_permitted on public.collections
    for select to authenticated using (
        owner_user_id = auth.uid()
        or bintu_private.can_access_collection(collections.id, auth.uid())
    );
drop policy if exists collection_members_read_self_or_org on public.collection_members;
create policy collection_members_read_self_or_org on public.collection_members
    for select to authenticated using (
        user_id = auth.uid()
        or exists (
            select 1
            from public.collections c
            where c.id = collection_members.collection_id
              and bintu_private.is_organization_member(c.organization_id, auth.uid())
        )
    );
drop policy if exists api_keys_manage_self on public.api_keys;
create policy api_keys_read_self on public.api_keys
    for select to authenticated
    using (user_id = auth.uid());
drop policy if exists documents_read_permitted on public.documents;
create policy documents_read_permitted on public.documents
    for select to authenticated using (
        visibility = 'public'
        or owner_user_id = auth.uid()
        or (
            documents.organization_id is not null
            and bintu_private.can_write_organization(documents.organization_id, auth.uid())
        )
        or bintu_private.can_access_collection(documents.collection_id, auth.uid())
    );
drop policy if exists documents_write_owner_or_collection on public.documents;
create policy documents_write_owner_or_collection on public.documents
    for all to authenticated
    using (
        owner_user_id = auth.uid()
        or (
            documents.organization_id is not null
            and bintu_private.can_write_organization(documents.organization_id, auth.uid())
        )
    )
    with check (
        owner_user_id = auth.uid()
        or (
            documents.organization_id is not null
            and bintu_private.can_write_organization(documents.organization_id, auth.uid())
        )
    );
drop policy if exists revisions_access_document on public.document_revisions;
create policy revisions_read_permitted on public.document_revisions
    for select to authenticated using (
        exists (
            select 1 from public.documents d
            where d.document_id = document_revisions.document_id
        )
    );
drop policy if exists chunks_access_document on public.rag_chunks;
create policy chunks_read_permitted on public.rag_chunks
    for select to authenticated using (
        exists (
            select 1 from public.documents d
            where d.document_id = rag_chunks.document_id
        )
    );
drop policy if exists plans_read_active on public.plans;
create policy plans_read_active on public.plans
    for select to authenticated using (active);
drop policy if exists subscriptions_read_owner on public.subscriptions;
create policy subscriptions_read_owner on public.subscriptions
    for select to authenticated using (
        user_id = auth.uid()
        or exists (
            select 1 from public.organization_members om
            where om.organization_id = subscriptions.organization_id
              and om.user_id = auth.uid()
        )
    );
drop policy if exists entitlements_read_subscriber on public.entitlements;
create policy entitlements_read_subscriber on public.entitlements
    for select to authenticated using (
        exists (
            select 1 from public.subscriptions s
            where s.id = subscription_id
              and (
                  s.user_id = auth.uid()
                  or bintu_private.is_organization_member(s.organization_id, auth.uid())
              )
        )
    );
drop policy if exists usage_events_read_owner on public.usage_events;
create policy usage_events_read_owner on public.usage_events
    for select to authenticated using (
        identity = auth.uid()
        or bintu_private.is_organization_member(usage_events.organization_id, auth.uid())
    );

revoke all on public.users, public.organizations, public.organization_members,
    public.collections, public.collection_members, public.api_keys,
    public.documents, public.document_revisions, public.rag_chunks,
    public.plans, public.subscriptions, public.entitlements, public.usage_events
    from anon;
grant select on public.users, public.organizations,
    public.organization_members, public.collections, public.collection_members,
    public.api_keys, public.documents, public.document_revisions, public.rag_chunks,
    public.plans, public.subscriptions, public.entitlements, public.usage_events
    to authenticated;
grant all on public.users, public.organizations, public.organization_members,
    public.collections, public.collection_members, public.api_keys,
    public.documents, public.document_revisions, public.rag_chunks,
    public.plans, public.subscriptions, public.entitlements, public.usage_events
    to service_role;

drop table if exists public.developer_usage;

create or replace function public.ingest_bintu_rag_revision(
    p_document jsonb,
    p_revision jsonb,
    p_chunks jsonb
)
returns jsonb
language plpgsql
security definer
set search_path = ''
as $$
declare
    v_document public.documents;
    v_revision public.document_revisions;
    v_chunk jsonb;
    v_user_id uuid;
    v_organization_id uuid;
    v_collection_id uuid;
    v_visibility text;
    v_canonical_url text;
    v_source_type text;
    v_result_chunks jsonb := '[]'::jsonb;
begin
    v_user_id := nullif(p_document->>'owner_user_id', '')::uuid;
    v_organization_id := nullif(p_document->>'organization_id', '')::uuid;
    v_collection_id := nullif(p_document->>'collection_id', '')::uuid;
    v_visibility := coalesce(nullif(p_document->>'visibility', ''), 'personal');
    v_canonical_url := nullif(btrim(p_document->>'canonical_url'), '');
    v_source_type := coalesce(nullif(btrim(p_document->>'source_type'), ''), 'web');

    if v_canonical_url is null then
        raise exception 'canonical_url is required';
    end if;
    if jsonb_typeof(p_chunks) <> 'array' or jsonb_array_length(p_chunks) = 0 then
        raise exception 'at least one RAG chunk is required';
    end if;
    if v_visibility not in ('personal', 'organization', 'public') then
        raise exception 'invalid document visibility';
    end if;
    if (v_visibility = 'personal' and v_user_id is null)
       or (v_visibility = 'organization' and v_organization_id is null)
       or (v_visibility = 'public' and (v_user_id is not null or v_organization_id is not null)) then
        raise exception 'document visibility and ownership do not match';
    end if;
    if auth.role() <> 'service_role' and auth.uid() is distinct from v_user_id then
        raise insufficient_privilege using message = 'principal_mismatch';
    end if;
    if v_organization_id is not null
       and auth.role() <> 'service_role'
       and not bintu_private.is_organization_member(v_organization_id, v_user_id) then
        raise insufficient_privilege using message = 'organization_membership_required';
    end if;
    if v_collection_id is not null and not exists (
        select 1
        from public.collections c
        where c.id = v_collection_id
          and (
              (v_organization_id is not null and c.organization_id = v_organization_id)
              or (v_organization_id is null and c.owner_user_id = v_user_id)
          )
    ) then
        raise insufficient_privilege using message = 'collection_scope_mismatch';
    end if;

    if v_visibility = 'personal' then
        insert into public.documents (
            canonical_url, source_type, title, owner_user_id,
            organization_id, collection_id, visibility
        )
        values (
            v_canonical_url, v_source_type, p_document->>'title', v_user_id,
            v_organization_id, v_collection_id, v_visibility
        )
        on conflict (owner_user_id, canonical_url, source_type)
            where visibility = 'personal'
        do update set
            title = coalesce(excluded.title, public.documents.title),
            collection_id = coalesce(excluded.collection_id, public.documents.collection_id),
            updated_at = pg_catalog.now()
        returning * into v_document;
    elsif v_visibility = 'public' then
        insert into public.documents (
            canonical_url, source_type, title, visibility
        )
        values (v_canonical_url, v_source_type, p_document->>'title', 'public')
        on conflict (canonical_url, source_type) where visibility = 'public'
        do update set
            title = coalesce(excluded.title, public.documents.title),
            updated_at = pg_catalog.now()
        returning * into v_document;
    else
        select d.* into v_document
        from public.documents d
        where d.visibility = 'organization'
          and d.organization_id = v_organization_id
          and d.collection_id is not distinct from v_collection_id
          and d.canonical_url = v_canonical_url
          and d.source_type = v_source_type
        for update;
        if not found then
            insert into public.documents (
                canonical_url, source_type, title, owner_user_id,
                organization_id, collection_id, visibility
            )
            values (
                v_canonical_url, v_source_type, p_document->>'title', v_user_id,
                v_organization_id, v_collection_id, 'organization'
            )
            returning * into v_document;
        else
            update public.documents d
            set title = coalesce(p_document->>'title', d.title),
                updated_at = pg_catalog.now()
            where d.document_id = v_document.document_id
            returning * into v_document;
        end if;
    end if;

    update public.document_revisions
    set status = 'archived'
    where document_id = v_document.document_id
      and status = 'active';

    insert into public.document_revisions (
        document_id, source_url, final_url, content_sha256,
        content_fingerprint, extracted_at, language, status,
        chunk_strategy, chunk_max_tokens, chunk_overlap_tokens
    )
    values (
        v_document.document_id,
        p_revision->>'source_url',
        p_revision->>'final_url',
        p_revision->>'content_sha256',
        p_revision->>'content_fingerprint',
        (p_revision->>'extracted_at')::timestamptz,
        p_revision->>'language',
        coalesce(p_revision->>'status', 'active'),
        p_revision->>'chunk_strategy',
        nullif(p_revision->>'chunk_max_tokens', '')::integer,
        nullif(p_revision->>'chunk_overlap_tokens', '')::integer
    )
    on conflict (document_id, content_sha256) do update
    set final_url = excluded.final_url,
        content_fingerprint = excluded.content_fingerprint,
        extracted_at = excluded.extracted_at,
        language = excluded.language,
        status = excluded.status,
        chunk_strategy = excluded.chunk_strategy,
        chunk_max_tokens = excluded.chunk_max_tokens,
        chunk_overlap_tokens = excluded.chunk_overlap_tokens
    returning * into v_revision;

    delete from public.rag_chunks c where c.revision_id = v_revision.revision_id;
    for v_chunk in select value from jsonb_array_elements(p_chunks)
    loop
        insert into public.rag_chunks (
            chunk_id, revision_id, document_id, chunk_index, chunk_strategy,
            text, chunk_sha256, heading_path, section_path, char_start, char_end,
            source_url, final_url, content_sha256, content_fingerprint,
            extracted_at, access_labels, quote, citation_origin
        )
        values (
            v_chunk->>'chunk_id',
            v_revision.revision_id,
            v_document.document_id,
            (v_chunk->>'chunk_index')::integer,
            v_chunk->>'chunk_strategy',
            v_chunk->>'text',
            v_chunk->>'chunk_sha256',
            array(select jsonb_array_elements_text(coalesce(v_chunk->'heading_path', '[]'::jsonb))),
            v_chunk->>'section_path',
            nullif(v_chunk->>'char_start', '')::integer,
            nullif(v_chunk->>'char_end', '')::integer,
            v_chunk->>'source_url',
            v_chunk->>'final_url',
            v_chunk->>'content_sha256',
            v_chunk->>'content_fingerprint',
            (v_chunk->>'extracted_at')::timestamptz,
            array(select jsonb_array_elements_text(coalesce(v_chunk->'access_labels', '[]'::jsonb))),
            coalesce(v_chunk->>'quote', ''),
            coalesce(v_chunk->>'citation_origin', 'chunk_evidence')
        );
        v_result_chunks := v_result_chunks || jsonb_build_array(
            jsonb_build_object(
                'chunk_id', v_chunk->>'chunk_id',
                'chunk_sha256', v_chunk->>'chunk_sha256'
            )
        );
    end loop;

    return jsonb_build_object(
        'document_id', v_document.document_id,
        'revision_id', v_revision.revision_id,
        'chunks', v_result_chunks
    );
end
$$;

create or replace function public.search_authorized_rag_chunks(
    p_query text,
    p_limit integer,
    p_access_labels text[],
    p_user_id uuid,
    p_permitted_collection_ids uuid[],
    p_organization_id uuid,
    p_document_id uuid default null
)
returns table (
    chunk_id text,
    revision_id uuid,
    document_id uuid,
    text text,
    score double precision,
    source_url text,
    final_url text,
    heading_path text[],
    access_labels text[],
    char_start integer,
    char_end integer,
    quote text,
    citation_origin text
)
language sql
security definer
set search_path = ''
as $$
    with query_terms as (
        select term
        from unnest(regexp_split_to_array(lower(trim(p_query)), '\W+')) as term
        where term <> ''
    ),
    scored_chunks as (
        select
            c.chunk_id,
            c.revision_id,
            c.document_id,
            c.text,
            c.source_url,
            c.final_url,
            c.heading_path,
            c.access_labels,
            c.char_start,
            c.char_end,
            c.quote,
            c.citation_origin,
            (
                select count(*)
                from query_terms q
                where lower(c.text) ~* ('\m' || q.term || '\M')
                   or exists (
                       select 1
                       from unnest(c.heading_path) h
                       where lower(h) ~* ('\m' || q.term || '\M')
                   )
            )::double precision / greatest((select count(*) from query_terms), 1) as score
        from public.rag_chunks c
        join public.documents d on d.document_id = c.document_id
        where (
            (
                d.visibility = 'public'
                and (
                    coalesce(cardinality(p_access_labels), 0) = 0
                    or c.access_labels && p_access_labels
                )
            )
            or d.owner_user_id = p_user_id
            or (
                d.organization_id = p_organization_id
                and (
                    d.collection_id is null
                    or d.collection_id = any(coalesce(p_permitted_collection_ids, '{}'::uuid[]))
                )
            )
        )
        and (p_document_id is null or c.document_id = p_document_id)
        and c.revision_id = (
            select r.revision_id
            from public.document_revisions r
            where r.document_id = c.document_id
              and r.status = 'active'
            order by r.extracted_at desc, r.created_at desc
            limit 1
        )
    )
    select
        s.chunk_id,
        s.revision_id,
        s.document_id,
        s.text,
        s.score,
        s.source_url,
        s.final_url,
        s.heading_path,
        s.access_labels,
        s.char_start,
        s.char_end,
        s.quote,
        s.citation_origin
    from scored_chunks s
    where s.score > 0
    order by s.score desc, s.chunk_id asc
    limit greatest(coalesce(p_limit, 8), 1);
$$;

create or replace function public.list_bintu_documents(
    p_user_id uuid,
    p_organization_id uuid,
    p_collection_ids uuid[],
    p_limit integer default 20,
    p_offset integer default 0
)
returns table (
    document_id uuid,
    canonical_url text,
    title text,
    source_type text,
    created_at timestamptz,
    updated_at timestamptz,
    revision_count bigint,
    total bigint
)
language sql
security definer
set search_path = ''
as $$
    select
        d.document_id,
        d.canonical_url,
        d.title,
        d.source_type,
        d.created_at,
        d.updated_at,
        count(r.revision_id)::bigint,
        count(*) over ()::bigint
    from public.documents d
    left join public.document_revisions r on r.document_id = d.document_id
    where (
        (d.owner_user_id = p_user_id and d.organization_id is null)
        or (
            d.organization_id = p_organization_id
            and (
                d.collection_id is null
                or d.collection_id = any(coalesce(p_collection_ids, '{}'::uuid[]))
            )
        )
    )
    group by d.document_id
    order by d.updated_at desc, d.document_id asc
    limit greatest(coalesce(p_limit, 20), 1)
    offset greatest(coalesce(p_offset, 0), 0);
$$;

create or replace function public.delete_bintu_document(
    p_user_id uuid,
    p_organization_id uuid,
    p_collection_ids uuid[],
    p_document_id uuid
)
returns boolean
language plpgsql
security definer
set search_path = ''
as $$
declare
    v_deleted boolean;
begin
    delete from public.documents d
    where d.document_id = p_document_id
      and (
          (d.owner_user_id = p_user_id and d.organization_id is null)
          or (
              d.organization_id = p_organization_id
              and (
                  d.collection_id is null
                  or d.collection_id = any(coalesce(p_collection_ids, '{}'::uuid[]))
              )
          )
      )
    returning true into v_deleted;
    return coalesce(v_deleted, false);
end
$$;

create or replace function public.get_bintu_document_details(
    p_user_id uuid,
    p_organization_id uuid,
    p_collection_ids uuid[],
    p_document_id uuid
)
returns jsonb
language sql
security definer
set search_path = ''
as $$
    with selected_document as (
        select d.*
        from public.documents d
        where d.document_id = p_document_id
          and (
              (d.owner_user_id = p_user_id and d.organization_id is null)
              or (
                  d.organization_id = p_organization_id
                  and (
                      d.collection_id is null
                      or d.collection_id = any(coalesce(p_collection_ids, '{}'::uuid[]))
                  )
              )
          )
    ),
    selected_revision as (
        select r.*
        from public.document_revisions r
        where r.document_id = (select d.document_id from selected_document d)
        order by r.extracted_at desc, r.created_at desc
        limit 1
    )
    select jsonb_build_object(
        'document', to_jsonb(d),
        'revision', to_jsonb(r),
        'chunking', jsonb_build_object(
            'max_tokens', r.chunk_max_tokens,
            'overlap_tokens', r.chunk_overlap_tokens
        ),
        'chunks', coalesce(
            (
                select jsonb_agg(
                    jsonb_build_object(
                        'chunk_id', c.chunk_id,
                        'chunk_index', c.chunk_index,
                        'heading_path', c.heading_path,
                        'preview', left(c.text, 240)
                    ) order by c.chunk_index
                )
                from public.rag_chunks c
                where c.revision_id = r.revision_id
            ),
            '[]'::jsonb
        )
    )
    from selected_document d
    cross join selected_revision r
$$;

revoke all on function public.ingest_bintu_rag_revision(jsonb, jsonb, jsonb),
    public.search_authorized_rag_chunks(text, integer, text[], uuid, uuid[], uuid, uuid),
    public.list_bintu_documents(uuid, uuid, uuid[], integer, integer),
    public.delete_bintu_document(uuid, uuid, uuid[], uuid),
    public.get_bintu_document_details(uuid, uuid, uuid[], uuid)
    from public, anon, authenticated;
grant execute on function public.ingest_bintu_rag_revision(jsonb, jsonb, jsonb),
    public.search_authorized_rag_chunks(text, integer, text[], uuid, uuid[], uuid, uuid),
    public.list_bintu_documents(uuid, uuid, uuid[], integer, integer),
    public.delete_bintu_document(uuid, uuid, uuid[], uuid),
    public.get_bintu_document_details(uuid, uuid, uuid[], uuid)
    to service_role;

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

    select s.id into v_subscription_id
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

    select coalesce(sum(u.quantity), 0) into v_used
    from public.usage_events u
    where u.feature = p_feature
      and u.occurred_at >= (
          select s.current_period_start
          from public.subscriptions s where s.id = v_subscription_id
      )
      and (
          (p_organization_id is not null and u.organization_id = p_organization_id)
          or (p_organization_id is null and u.identity = p_user_id)
      );

    return jsonb_build_object(
        'allowed', v_limit is null or v_used < v_limit,
        'reason', case when v_limit is null or v_used < v_limit then 'within_limit' else 'quota_exhausted' end,
        'remaining', case when v_limit is null then null else greatest(v_limit - v_used, 0) end,
        'limit', v_limit
    );
end
$$;

create or replace function public.record_bintu_usage(
    p_identity uuid,
    p_organization_id uuid,
    p_source text,
    p_feature text,
    p_quantity bigint,
    p_occurred_at timestamptz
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
        identity, organization_id, source, feature, quantity, occurred_at
    )
    values (
        p_identity, p_organization_id, p_source, p_feature,
        greatest(coalesce(p_quantity, 0), 0), coalesce(p_occurred_at, now())
    )
    returning id into v_id;
    return v_id;
end
$$;

revoke all on function public.check_bintu_entitlement(uuid, uuid, text) from public, anon, authenticated;
revoke all on function public.record_bintu_usage(uuid, uuid, text, text, bigint, timestamptz) from public, anon, authenticated;
grant execute on function public.check_bintu_entitlement(uuid, uuid, text) to service_role;
grant execute on function public.record_bintu_usage(uuid, uuid, text, text, bigint, timestamptz) to service_role;
