"""``horizon-activities`` CLI: pure-collection incremental event monitor."""

from __future__ import annotations

import argparse
import asyncio
import json
import logging
from datetime import timedelta
from pathlib import Path
from typing import Any

import httpx

from .base import USER_AGENT
from .collectors import build_collector
from .model import (
    Canonicalizer,
    Event,
    expand_short_url,
    iso_utc,
    normalize_url,
    utc_now,
)
from .report import RunReport, build_report, write_report
from .store import EventStore, FetchRun, SQLiteEventStore, SupabaseEventStore

logger = logging.getLogger("horizon.activities")
REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_CONFIG = REPO_ROOT / "data" / "overseas" / "activities.json"


def load_config(path: Path) -> dict[str, Any]:
    raw = json.loads(Path(path).read_text(encoding="utf-8"))
    if not isinstance(raw, dict):
        raise ValueError(f"activities config must be a JSON object: {path}")
    return raw


def build_event_store(
    config: dict[str, Any], data_dir: Path, state_backend: str | None = None
) -> EventStore:
    """Select the state backend from CLI flag or config ``state.backend`` (default sqlite)."""
    selected = (state_backend or (config.get("state") or {}).get("backend") or "sqlite").lower()
    if selected == "sqlite":
        return SQLiteEventStore(data_dir)
    if selected == "supabase":
        try:
            return SupabaseEventStore(deployment=(config.get("display") or {}).get("label", "default"))
        except ValueError as exc:
            raise ValueError(
                "state.backend=supabase requires SUPABASE_URL and SUPABASE_SERVICE_KEY "
                "environment variables (never store keys in config files)"
            ) from exc
    raise ValueError(f"unknown state.backend {selected!r}: expected 'sqlite' or 'supabase'")


def build_alias_map(config: dict[str, Any], store: EventStore) -> dict[str, str]:
    aliases = store.alias_map()
    for entry in config.get("aliases") or []:
        if not isinstance(entry, dict):
            continue
        source = entry.get("from") or entry.get("url") or entry.get("native_id") or entry.get("title")
        target = entry.get("canonical_id") or entry.get("to")
        if source and target:
            key = normalize_url(str(source)) if str(source).startswith("http") else str(source)
            aliases[key or str(source)] = str(target)
    return aliases


async def _expand_event_urls(event: Event, client: httpx.AsyncClient, store: EventStore) -> Event:
    """Expand cached short links once, then canonicalize all URLs."""
    cache_get, cache_set = store.url_cache_get, lambda url, exp: store.url_cache_set(url, exp, now=utc_now())
    expanded = []
    for source in event.sources:
        url = await expand_short_url(client, source.url, cache_get, cache_set)
        source.url = normalize_url(url) or url
        expanded.append(source)
    if event.registration_url:
        url = await expand_short_url(client, event.registration_url, cache_get, cache_set)
        event.registration_url = normalize_url(url) or url
    return event


async def run_once(
    config: dict[str, Any],
    data_dir: Path,
    *,
    now=None,
    hours: int | None = None,
    label: str | None = None,
    baseline: bool = False,
    state_backend: str | None = None,
) -> RunReport:
    moment = now or utc_now()
    collection = config.get("collection") or {}
    window_hours = int(hours if hours is not None else collection.get("hours", 24))
    since = moment - timedelta(hours=window_hours)
    display_label = label or (config.get("display") or {}).get("label") or ""
    tiers = tuple(int(t) for t in (collection.get("closing_soon_hours") or [72, 24]))
    expand_links = bool(collection.get("expand_short_links", True))
    timeout = httpx.Timeout(15.0, connect=8.0)

    with build_event_store(config, data_dir, state_backend) as store:
        specs = [s for s in (config.get("sources") or []) if isinstance(s, dict) and s.get("enabled", False)]
        async with httpx.AsyncClient(timeout=timeout, follow_redirects=False, headers={"User-Agent": USER_AGENT}) as client:
            results = await asyncio.gather(
                *(build_collector(spec, client, now=moment).run(since) for spec in specs)
            )
            status: dict[str, str] = {}
            raw_events: list[Event] = []
            for result in results:
                detail = f"{result.status}:{len(result.events)}"
                if result.message:
                    detail += f" ({result.message[:160]})"
                status[result.source] = detail
                raw_events.extend(result.events)
            if expand_links:
                for event in raw_events:
                    try:
                        await _expand_event_urls(event, client, store)
                    except Exception as exc:
                        logger.debug("short-link expansion skipped: %s", exc)

        canonicalizer = Canonicalizer(
            alias_map=build_alias_map(config, store),
            closing_soon_hours=max(tiers) if tiers else 72.0,
        )
        canonical_events = canonicalizer.canonicalize(raw_events, now=moment)
        report = build_report(
            canonical_events,
            store,
            moment,
            label=display_label,
            hours=window_hours,
            baseline=baseline,
            source_status=status,
            tiers=tiers,
        )
        paths = write_report(data_dir, report)
        store.record_fetch_run(
            FetchRun(
                started_at=iso_utc(since) or "",
                finished_at=report.generated_at,
                label=display_label or None,
                baseline=baseline,
                hours=window_hours,
                source_status=status,
                events_seen=report.events_seen,
                emitted=len(report.items),
            )
        )
        logger.info(
            "run complete: %d canonical events, %d emitted, report=%s",
            report.events_seen, len(report.items), paths["markdown"],
        )
        return report


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="horizon-activities",
        description="Collect cross-platform hackathons/events and emit incremental reports (no AI).",
    )
    parser.add_argument("-d", "--data-dir", type=Path, default=None, help="State/output directory (default: config dir)")
    parser.add_argument("-c", "--config", type=Path, default=DEFAULT_CONFIG, help="Activities JSON config")
    parser.add_argument("--hours", type=int, default=None, help="Collector lookback window in hours")
    parser.add_argument("--label", type=str, default=None, help="Display label (e.g. [国外] / [国内])")
    parser.add_argument("--baseline", action="store_true", help="Cold-start: record state without emitting history")
    parser.add_argument("--state-backend", choices=["sqlite", "supabase"], default=None,
                        help="State backend override (default: config state.backend or sqlite)")
    parser.add_argument("--json", action="store_true", help="Print JSON feed to stdout")
    args = parser.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")

    config = load_config(args.config)
    data_dir = args.data_dir or args.config.parent
    try:
        report = asyncio.run(
            run_once(
                config,
                data_dir,
                hours=args.hours,
                label=args.label,
                baseline=args.baseline,
                state_backend=args.state_backend,
            )
        )
    except ValueError as exc:
        parser.error(str(exc))
    if args.json:
        print(json.dumps(report.to_feed(), ensure_ascii=False, indent=2, sort_keys=True))
    else:
        print(f"{report.label} events={report.events_seen} emitted={len(report.items)} report={data_dir / 'activities' / 'latest.md'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
