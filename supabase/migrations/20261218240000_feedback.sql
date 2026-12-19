create table if not exists public.feedback (
    id uuid primary key default gen_random_uuid(),
    user_id uuid not null references public.users(id) on delete cascade,
    organization_id uuid references public.organizations(id) on delete set null,
    category text not null check (category in ('bug', 'idea', 'question', 'other')),
    message text not null check (length(trim(message)) between 3 and 2000),
    page text check (page is null or length(page) <= 200),
    status text not null default 'new' check (status in ('new', 'triaged', 'closed')),
    created_at timestamptz not null default now()
);

create index if not exists feedback_user_time_idx
    on public.feedback (user_id, created_at desc);
create index if not exists feedback_status_time_idx
    on public.feedback (status, created_at desc);

alter table public.feedback enable row level security;
