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
