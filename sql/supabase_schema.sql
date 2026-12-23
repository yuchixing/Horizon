-- Optional Supabase shared-state schema for Horizon.
--
-- Run in the Supabase SQL editor (or `supabase db push`). All tables use
-- natural unique keys so PostgREST upserts (`Prefer: resolution=merge-duplicates`)
-- are idempotent. Row Level Security is enabled with no policies for anon or
-- authenticated roles: only the server-side service role key can read/write.
--
-- Clients: src/storage/supabase_store.py (Horizon shared state) and
-- src/activities/store.py::SupabaseEventStore (horizon-activities state).
-- Both use env vars SUPABASE_URL and SUPABASE_SERVICE_KEY. The service key is
-- server-side only: never commit it or expose it to browsers. RLS is enabled
-- with no policies for anon/authenticated; set explicit RLS policies before
-- exposing any table to clients. Local state remains the default backend.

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

-- Canonical tables for horizon-activities (unified activity schema).
-- All upserts use natural unique keys with PostgREST
-- `Prefer: resolution=merge-duplicates` / `resolution=ignore-duplicates`.

create table if not exists public.activities (
  canonical_id text primary key,
  title text not null,
  organizer text,
  platform text,
  prize_amount double precision,
  prize_currency text,
  prize_raw text,
  start_at timestamptz,
  deadline_at timestamptz,
  result_at timestamptz,
  timezone text,
  status text,
  format text,
  location text,
  eligibility text,
  registration_url text,
  normalized_url text,
  sources_json jsonb not null default '[]'::jsonb,
  tags jsonb not null default '[]'::jsonb,
  schema_version integer not null default 1,
  content_hash text not null,
  first_seen_at timestamptz not null default now(),
  last_seen_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  raw_payload jsonb not null default '{}'::jsonb
);

create unique index if not exists activities_normalized_url_idx
  on public.activities (normalized_url)
  where normalized_url is not null and normalized_url != '';
create index if not exists activities_deadline_status_idx
  on public.activities (deadline_at, status);
create index if not exists activities_last_seen_idx
  on public.activities (last_seen_at desc);
create index if not exists activities_content_hash_idx
  on public.activities (content_hash);

create table if not exists public.activity_sources (
  canonical_id text not null references public.activities (canonical_id) on delete cascade,
  source text not null,
  native_id text,
  url text not null,
  seen_at timestamptz not null default now(),
  raw_json jsonb,
  unique (canonical_id, source, url)
);

create index if not exists activity_sources_canonical_idx
  on public.activity_sources (canonical_id);
create index if not exists activity_sources_seen_idx
  on public.activity_sources (seen_at desc);

create table if not exists public.activity_changes (
  id bigint generated always as identity primary key,
  canonical_id text not null,
  field text not null,
  old_value text not null default '',
  new_value text not null default '',
  detected_at timestamptz not null default now(),
  unique (canonical_id, field, old_value, new_value)
);

create index if not exists activity_changes_detected_idx
  on public.activity_changes (detected_at desc);
create index if not exists activity_changes_canonical_idx
  on public.activity_changes (canonical_id);

create table if not exists public.activity_fetch_runs (
  id bigint generated always as identity primary key,
  source text not null,
  started_at timestamptz not null,
  finished_at timestamptz,
  status text not null default 'success',
  item_count integer not null default 0,
  error text,
  label text,
  baseline boolean not null default false,
  hours integer not null default 24,
  source_status_json jsonb not null default '{}'::jsonb,
  events_seen integer not null default 0,
  emitted integer not null default 0,
  created_at timestamptz not null default now()
);

create index if not exists activity_fetch_runs_started_idx
  on public.activity_fetch_runs (started_at desc);
create index if not exists activity_fetch_runs_source_idx
  on public.activity_fetch_runs (source, started_at desc);

-- Supporting tables for alias-based dedup, closing-soon reminders, and short-link cache.
create table if not exists public.activity_aliases (
  alias_key text primary key,
  canonical_id text not null,
  created_at timestamptz not null default now()
);

create index if not exists activity_aliases_canonical_idx
  on public.activity_aliases (canonical_id);

create table if not exists public.closing_reminders (
  canonical_id text not null,
  tier_hours integer not null,
  reminded_at timestamptz not null default now(),
  primary key (canonical_id, tier_hours)
);

create table if not exists public.url_cache (
  short_url text primary key,
  expanded_url text not null,
  cached_at timestamptz not null default now()
);

alter table public.events enable row level security;
alter table public.event_sources enable row level security;
alter table public.event_changes enable row level security;
alter table public.fetch_runs enable row level security;
alter table public.deliveries enable row level security;
alter table public.activities enable row level security;
alter table public.activity_sources enable row level security;
alter table public.activity_changes enable row level security;
alter table public.activity_fetch_runs enable row level security;
alter table public.activity_aliases enable row level security;
alter table public.closing_reminders enable row level security;
alter table public.url_cache enable row level security;
