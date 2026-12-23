# Data directories

Each deployment uses its own self-contained data directory so config, summaries,
subscribers and runtime state never collide:

- `data/overseas/config.json` — overseas sources (GitHub releases, Hacker News,
  RSS, Reddit), `display.label = "[国外]"`. Run with `horizon -d data/overseas`.
- `data/domestic/config.json` — starting config for domestic Chinese channels
  (RSS feeds, optional Google News CN search), `display.label = "[国内]"`,
  `ai.enabled = false` (pure-collection mode: no model or API key needed;
  deterministic digest by published date and `digest.category_groups` quotas).
  Run with `horizon -d data/domestic`. Add domestic communities such as
  DoraHacks CN feeds as needed; no credentials are stored in these files.

`data/config.example.json` and `data/config.github.json` remain as templates /
existing fallback for the default `data` directory (`horizon` with no `-d`).

Generated Markdown posts are written to `docs/_posts/`. When `display.label` is
set, the post filename includes the data-directory name (for example
`2026-12-23-overseas-summary-zh.md`), so separate deployments can publish to the
same `gh-pages` branch without overwriting each other.

Optional shared state: `src/storage/supabase_store.py` plus `sql/supabase_schema.sql`
provide a Supabase REST backend for seen events and field-level change detection.
It is opt-in and not wired into the main pipeline; local JSON files remain the
default. Configure `SUPABASE_URL` and `SUPABASE_SERVICE_KEY` in the environment
if you use it (service key is server-side only, never commit it).

### Supabase state for `horizon-activities`

`horizon-activities` defaults to SQLite (`state.backend: "sqlite"` in
`data/{overseas,domestic}/activities.json`, overridable with `--state-backend`).
To share state between overseas (GitHub Actions) and domestic (Aliyun) runs:

1. Apply `sql/supabase_schema.sql` in the Supabase SQL editor; it creates the
   `activities`, `activity_sources`, `activity_changes`, `activity_fetch_runs`
   and supporting tables with RLS enabled.
2. Set `state.backend` to `"supabase"` in the deployment's `activities.json`
   (or pass `--state-backend supabase`), and export `SUPABASE_URL` and
   `SUPABASE_SERVICE_KEY` in the server/CI environment. Missing variables fail
   loudly; there is no silent fallback to SQLite.
3. Keep `SUPABASE_SERVICE_KEY` server-side only, never in config files or git,
   and set explicit RLS policies before exposing any table to clients. Reports
   are still written locally under `data/{overseas,domestic}/activities/`.

Connectivity from mainland China to Supabase is still unverified; validate it
before relying on Supabase for the domestic deployment.
