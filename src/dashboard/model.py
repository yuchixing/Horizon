"""Pure matching and rollup for the hourly heat file."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

SHANGHAI = ZoneInfo("Asia/Shanghai")
SOURCES = ("github", "hackernews", "reddit")
PHRASES_PER_QUERY = 6
RETAIN_DAYS = 8
SEEN_HOURS = 6
BASELINE_DAYS = 7
MIN_BASELINE = 3


@dataclass(frozen=True)
class Term:
    id: str
    label: str
    phrases: tuple[str, ...]
    self_scoped: bool


@dataclass(frozen=True)
class HeatConfig:
    timezone: str
    reddit: tuple[str, ...]
    lexicon: tuple[str, ...]
    denylist: tuple[str, ...]
    terms: tuple[Term, ...]


@dataclass(frozen=True)
class Hit:
    source: str
    term_id: str
    observation_id: str
    seen_at: datetime


def load_heat_config(path: Path) -> HeatConfig:
    raw = json.loads(path.read_text(encoding="utf-8"))
    terms = tuple(
        Term(
            id=item["id"],
            label=item["label"],
            phrases=tuple(item["phrases"]),
            self_scoped=bool(item.get("selfScoped", False)),
        )
        for item in raw["terms"]
    )
    return HeatConfig(
        timezone=raw.get("timezone", "Asia/Shanghai"),
        reddit=tuple(raw["reddit"]),
        lexicon=tuple(raw["lexicon"]),
        denylist=tuple(raw["denylist"]),
        terms=terms,
    )


def _bounded(phrase: str) -> re.Pattern[str]:
    return re.compile(rf"(?<!\w){re.escape(phrase)}(?!\w)", re.IGNORECASE)


def contains_phrase(text: str, phrase: str) -> bool:
    return _bounded(phrase).search(text) is not None


def listed(text: str, phrases: tuple[str, ...] | list[str]) -> bool:
    return any(contains_phrase(text, phrase) for phrase in phrases)


def accept_text(title: str, body: str, context: str, term: Term, config: HeatConfig) -> bool:
    """Keep a hit when its own phrases match and it is not on the denylist."""
    blob = f"{title}\n{body}"
    if listed(f"{context}\n{blob}", config.denylist):
        return False
    if not any(contains_phrase(blob, phrase) for phrase in term.phrases):
        return False
    if term.self_scoped:
        return True
    return listed(blob, config.lexicon)


def quote_phrase(phrase: str) -> str:
    cleaned = phrase.replace('"', " ").strip()
    return f'"{cleaned}"'


def phrase_queries(phrases: tuple[str, ...] | list[str]) -> list[str]:
    """GitHub allows five explicit OR operators, so each query holds six phrases."""
    queries: list[str] = []
    items = [quote_phrase(phrase) for phrase in phrases if phrase.strip()]
    for start in range(0, len(items), PHRASES_PER_QUERY):
        queries.append(" OR ".join(items[start : start + PHRASES_PER_QUERY]))
    return queries


def zulu(value: datetime) -> str:
    return value.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def parse_time(value: str) -> datetime:
    parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(timezone.utc)


def shanghai_date_hour(value: datetime) -> tuple[str, int]:
    local = value.astimezone(SHANGHAI)
    return local.date().isoformat(), local.hour


def empty_bins() -> dict[str, list[int]]:
    return {source: [0] * 24 for source in SOURCES}


def empty_state(config: HeatConfig) -> dict[str, Any]:
    return {
        "version": 1,
        "timezone": config.timezone,
        "updatedAt": None,
        "sources": {source: "error" for source in SOURCES},
        "selectedId": None,
        "keywords": [],
        "days": [],
        "seen": [],
    }


def load_state(path: Path, config: HeatConfig) -> dict[str, Any]:
    if not path.exists():
        return empty_state(config)
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return empty_state(config)
    if not isinstance(raw, dict) or not isinstance(raw.get("days"), list):
        return empty_state(config)
    raw.setdefault("seen", [])
    raw.setdefault("sources", {})
    return raw


def _day(state: dict[str, Any], date: str, config: HeatConfig) -> dict[str, Any]:
    for item in state["days"]:
        if item.get("date") == date:
            terms = item.setdefault("terms", {})
            for term in config.terms:
                terms.setdefault(term.id, empty_bins())
            return item
    created = {
        "date": date,
        "terms": {term.id: empty_bins() for term in config.terms},
    }
    state["days"].append(created)
    return created


def apply_hits(
    state: dict[str, Any],
    config: HeatConfig,
    hits: list[Hit],
    *,
    now: datetime,
    source_status: dict[str, str],
) -> dict[str, Any]:
    """Fold new hits into per-source hour bins. Failed sources keep their bins."""
    seen = {
        item["id"]: item.get("at")
        for item in state.get("seen", [])
        if isinstance(item, dict) and isinstance(item.get("id"), str)
    }
    failed = {source for source, status in source_status.items() if status in {"blocked", "error"}}
    for hit in hits:
        if hit.source in failed:
            continue
        if hit.observation_id in seen:
            continue
        date, hour = shanghai_date_hour(hit.seen_at)
        day = _day(state, date, config)
        bins = day["terms"].setdefault(hit.term_id, empty_bins())
        source_bins = bins.setdefault(hit.source, [0] * 24)
        source_bins[hour] += 1
        seen[hit.observation_id] = hit.seen_at.astimezone(timezone.utc).isoformat()

    cutoff = now - timedelta(hours=SEEN_HOURS)
    kept_seen = []
    for observation_id, stamp in sorted(seen.items(), key=lambda item: (item[1] or "", item[0])):
        if not isinstance(stamp, str):
            continue
        try:
            seen_at = parse_time(stamp)
        except ValueError:
            continue
        if seen_at >= cutoff:
            kept_seen.append({"id": observation_id, "at": stamp})
    state["seen"] = kept_seen
    oldest = (now.astimezone(SHANGHAI).date() - timedelta(days=RETAIN_DAYS - 1)).isoformat()
    state["days"] = sorted(
        [day for day in state["days"] if day.get("date", "") >= oldest],
        key=lambda day: day["date"],
    )
    state["sources"] = {source: source_status.get(source, "error") for source in SOURCES}
    state["timezone"] = config.timezone
    state["version"] = 1
    _write_snapshot(state, config, now)
    return state


def _sum_bins(bins: dict[str, list[int]], hour: int) -> int:
    total = 0
    for source in SOURCES:
        hours = bins.get(source) or []
        if hour < len(hours):
            total += int(hours[hour])
    return total


def _lookup(state: dict[str, Any], date: str, term_id: str, hour: int) -> int | None:
    for day in state["days"]:
        if day.get("date") != date:
            continue
        bins = (day.get("terms") or {}).get(term_id)
        if not isinstance(bins, dict):
            return 0
        return _sum_bins(bins, hour)
    return None


def _write_snapshot(state: dict[str, Any], config: HeatConfig, now: datetime) -> None:
    local = now.astimezone(SHANGHAI)
    today = local.date().isoformat()
    current_hour = local.hour
    closed = local.replace(minute=0, second=0, microsecond=0) - timedelta(hours=1)
    closed_date, closed_hour = shanghai_date_hour(closed)
    previous = closed - timedelta(hours=1)
    previous_date, previous_hour = shanghai_date_hour(previous)

    keywords: list[dict[str, Any]] = []
    for term in config.terms:
        summed = [_lookup(state, today, term.id, hour) or 0 for hour in range(24)]
        hours: list[int | None] = [value if hour <= current_hour else None for hour, value in enumerate(summed)]
        count = _lookup(state, closed_date, term.id, closed_hour) or 0
        prev = _lookup(state, previous_date, term.id, previous_hour) or 0
        samples: list[int] = []
        for offset in range(1, BASELINE_DAYS + 1):
            sample_day = (closed.astimezone(SHANGHAI).date() - timedelta(days=offset)).isoformat()
            sample = _lookup(state, sample_day, term.id, closed_hour)
            if sample is not None:
                samples.append(sample)
        heat: float | None = None
        if len(samples) >= MIN_BASELINE:
            baseline = sum(samples) / len(samples)
            if baseline > 0:
                heat = round(count / baseline, 1)
        if count == 0 and prev == 0 and not any(value for value in hours if value):
            continue
        keywords.append(
            {
                "id": term.id,
                "label": term.label,
                "hours": hours,
                "count": count,
                "prevCount": prev,
                "heat": heat,
                "baselineSamples": len(samples),
            }
        )

    def rank(item: dict[str, Any]) -> tuple[float, int, int]:
        heat_value = item["heat"] if isinstance(item["heat"], (int, float)) else -1
        activity = sum(value or 0 for value in item["hours"])
        return (heat_value, item["count"], activity)

    pool = [item for item in keywords if item["count"] > 0] or keywords
    state["keywords"] = keywords
    state["selectedId"] = max(pool, key=rank)["id"] if pool else None
    state["updatedAt"] = now.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
