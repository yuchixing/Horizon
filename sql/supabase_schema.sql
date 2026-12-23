-- Optional Supabase shared-state schema for Horizon.
--
-- Run in the Supabase SQL editor (or `supabase db push`). All tables use
-- natural unique keys so PostgREST upserts (`Prefer: resolution=merge-duplicates`)
-- are idempotent. Row Level Security is enabled with no policies for anon or
-- authenticated roles: only the server-side service role key can read/write.
--
-- Client: src/storage/supabase_store.py (env: SUPABASE_URL, SUPABASE_SERVICE_KEY).
-- The store is opt-in and not wired into the main pipeline; local JSON files
-- remain the default state backend.

create table if not exists public.events (
  id uuid primary key default gen_random_uuid(),
  event_key text not null unique,          -- stable id, e.g. "{source}:{subtype}:{native_id}"
  title text not null,
  url text not null,
  source_type text not null,
  deployment text not null default 'default',  -- e.g. 'overseas', 'domestic'
  published_at timestamptz,
  content_hash text,                       -- fingerprint of tracked fields for change detection
  metadata jsonb not null default '{}'::jsonb,
  first_seen_at timestamptz not null default now(),
  last_seen_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

create index if not exists events_deployment_last_seen_idx
  on public.events (deployment, last_seen_at desc);
create index if not exists events_source_type_published_idx
  on public.events (source_type, published_at desc);
create index if not exists events_content_hash_idx
  on public.events (content_hash);

create table if not exists public.event_sources (
  event_key text not null references public.events (event_key) on delete cascade,
  source_name text not null,               -- e.g. 'rss/少数派', 'github/owner/repo'
  deployment text not null default 'default',
  first_seen_at timestamptz not null default now(),
  last_seen_at timestamptz not null default now(),
  primary key (event_key, source_name, deployment)
);

create index if not exists event_sources_deployment_idx
  on public.event_sources (deployment, last_seen_at desc);

create table if not exists public.event_changes (
  id bigint generated always as identity primary key,
  event_key text not null references public.events (event_key) on delete cascade,
  deployment text not null default 'default',
  field text not null,                     -- e.g. 'title', 'content_hash', 'metadata'
  old_value text not null default '',
  new_value text not null default '',
  detected_at timestamptz not null default now(),
  unique (event_key, field, deployment, old_value, new_value)
);

create index if not exists event_changes_event_detected_idx
  on public.event_changes (event_key, detected_at desc);
create index if not exists event_changes_deployment_detected_idx
  on public.event_changes (deployment, detected_at desc);

create table if not exists public.fetch_runs (
  id uuid primary key default gen_random_uuid(),
  run_key text not null unique,            -- e.g. "{deployment}:{date}:{hours}"
  deployment text not null default 'default',
  status text not null default 'running',
  started_at timestamptz not null default now(),
  finished_at timestamptz,
  items_fetched integer not null default 0,
  items_new integer not null default 0,
  items_changed integer not null default 0,
  details jsonb not null default '{}'::jsonb,
  updated_at timestamptz not null default now()
);

create index if not exists fetch_runs_deployment_started_idx
  on public.fetch_runs (deployment, started_at desc);

create table if not exists public.deliveries (
  id uuid primary key default gen_random_uuid(),
  delivery_key text not null unique,       -- e.g. "{deployment}:{date}:{channel}:{lang}"
  deployment text not null default 'default',
  channel text not null,                   -- 'email', 'webhook', 'wechat', 'gh-pages'
  language text,
  date date not null,
  status text not null default 'pending',
  payload jsonb not null default '{}'::jsonb,
  sent_at timestamptz,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

create index if not exists deliveries_deployment_date_idx
  on public.deliveries (deployment, date desc);
create index if not exists deliveries_channel_status_idx
  on public.deliveries (channel, status);

alter table public.events enable row level security;
alter table public.event_sources enable row level security;
alter table public.event_changes enable row level security;
alter table public.fetch_runs enable row level security;
alter table public.deliveries enable row level security;
