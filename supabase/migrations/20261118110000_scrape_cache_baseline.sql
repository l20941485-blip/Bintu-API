-- Baseline for the pre-existing scrape cache table.
-- This migration establishes the table required by later cache migrations.
create table if not exists public.scrape_cache (
    url text not null,
    render_js boolean not null default false,
    include_nav boolean not null default false,
    include_header boolean not null default false,
    include_footer boolean not null default false,
    markdown text not null,
    truncated boolean not null default false,
    created_at timestamptz not null default now(),
    html_tokens integer,
    tokens_saved_estimate integer,
    limiting_factor text,
    extracted_at timestamptz,
    extractor_version text not null default 'legacy',
    page_title text,
    content_fingerprint text,
    content_hash text,
    content_cleaning jsonb,
    page_title_source text not null default 'none',
    constraint scrape_cache_pkey
        primary key (url, render_js, include_nav, include_header, include_footer)
);

alter table public.scrape_cache enable row level security;

grant all privileges on table public.scrape_cache to postgres;
grant all privileges on table public.scrape_cache to service_role;
