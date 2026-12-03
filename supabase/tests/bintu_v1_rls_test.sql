-- Bintu v1 RLS and service-RPC security tests.

begin;
select plan(18);

create extension if not exists pgtap;

insert into auth.users (id, email)
values
    ('11111111-1111-1111-1111-111111111111', 'owner@example.com'),
    ('22222222-2222-2222-2222-222222222222', 'other@example.com')
on conflict (id) do nothing;

select is(
    (select count(*) from public.users where id in (
        '11111111-1111-1111-1111-111111111111',
        '22222222-2222-2222-2222-222222222222'
    )),
    2::bigint,
    'both auth users have Bintu user rows'
);

set local role service_role;

insert into public.organizations (id, name, created_by)
values (
    '33333333-3333-3333-3333-333333333333',
    'Bintu Test Organization',
    '11111111-1111-1111-1111-111111111111'
)
on conflict (id) do nothing;

insert into public.organization_members (organization_id, user_id, role)
values (
    '33333333-3333-3333-3333-333333333333',
    '11111111-1111-1111-1111-111111111111',
    'owner'
)
on conflict (organization_id, user_id) do nothing;

insert into public.collections (
    id, organization_id, owner_user_id, name, access_labels
)
values (
    '44444444-4444-4444-4444-444444444444',
    '33333333-3333-3333-3333-333333333333',
    '11111111-1111-1111-1111-111111111111',
    'Test Collection',
    '{docs}'
)
on conflict (id) do nothing;

insert into public.api_keys (
    id, user_id, key_hash, name, scopes
)
values (
    '55555555-5555-5555-5555-555555555555',
    '11111111-1111-1111-1111-111111111111',
    'test-key-hash',
    'Owner key',
    '{knowledge:read}'
)
on conflict (id) do nothing;

select public.ingest_bintu_rag_revision(
    '{"canonical_url":"https://example.com/bintu-test","source_type":"web","title":"Bintu test","visibility":"public"}'::jsonb,
    '{"source_url":"https://example.com/bintu-test","content_sha256":"a","extracted_at":"2026-12-03T00:00:00Z"}'::jsonb,
    '[
      {
        "chunk_id":"bintu-test-chunk",
        "chunk_index":0,
        "chunk_strategy":"sequential",
        "text":"Bintu public test content",
        "chunk_sha256":"b",
        "source_url":"https://example.com/bintu-test",
        "content_sha256":"a",
        "extracted_at":"2026-12-03T00:00:00Z",
        "access_labels":["docs"],
        "quote":"Bintu public test content",
        "citation_origin":"chunk_evidence"
      }
    ]'::jsonb
);

select isnt(
    public.record_bintu_usage(
        '11111111-1111-1111-1111-111111111111',
        null,
        'test',
        'test_feature',
        1,
        null
    ),
    null,
    'service role can record usage'
);

set local role authenticated;
set local request.jwt.claim.sub = '11111111-1111-1111-1111-111111111111';

select results_eq(
    $$
    select count(*)
    from public.api_keys
    where id = '55555555-5555-5555-5555-555555555555'
    $$,
    1::bigint,
    'owner can read their own API key'
);

select throws_ok(
    $$
    insert into public.api_keys (user_id, key_hash, name, scopes)
    values (
        '11111111-1111-1111-1111-111111111111',
        'forged-key-hash',
        'Forged key',
        '{admin}'
    )
    $$,
    '42501',
    null,
    'authenticated cannot insert an API key'
);

select throws_ok(
    $$
    update public.api_keys
    set scopes = '{admin}'
    where id = '55555555-5555-5555-5555-555555555555'
    $$,
    '42501',
    null,
    'authenticated cannot update an API key'
);

select throws_ok(
    $$
    delete from public.api_keys
    where id = '55555555-5555-5555-5555-555555555555'
    $$,
    '42501',
    null,
    'authenticated cannot delete an API key'
);

select lives_ok(
    $$
    select 1
    from public.document_revisions
    where content_sha256 = 'a'
    $$,
    'authenticated can read a public document revision'
);

select throws_ok(
    $$
    update public.document_revisions
    set status = 'archived'
    where content_sha256 = 'a'
    $$,
    '42501',
    null,
    'authenticated cannot update a public revision'
);

select lives_ok(
    $$
    select 1
    from public.rag_chunks
    where chunk_id = 'bintu-test-chunk'
    $$,
    'authenticated can read a public chunk'
);

select throws_ok(
    $$
    delete from public.rag_chunks
    where chunk_id = 'bintu-test-chunk'
    $$,
    '42501',
    null,
    'authenticated cannot delete a public chunk'
);

select ok(
    not has_function_privilege(
        'authenticated',
        'public.check_bintu_entitlement(uuid, uuid, text)',
        'execute'
    ),
    'authenticated cannot execute entitlement checks'
);

select ok(
    not has_function_privilege(
        'authenticated',
        'public.record_bintu_usage(uuid, uuid, text, text, bigint, timestamptz)',
        'execute'
    ),
    'authenticated cannot execute usage recording'
);

select throws_ok(
    $$
    select public.record_bintu_usage(
        '11111111-1111-1111-1111-111111111111',
        null,
        'test',
        'test_feature',
        1,
        null
    )
    $$,
    '42501',
    null,
    'authenticated cannot record usage'
);

set local request.jwt.claim.sub = '22222222-2222-2222-2222-222222222222';

select is_empty(
    $$
    select 1
    from public.api_keys
    where id = '55555555-5555-5555-5555-555555555555'
    $$,
    'unrelated user cannot read another user API key'
);

set local role service_role;

select * from finish();
rollback;
