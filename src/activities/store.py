"""State stores for canonical activities: local SQLite and optional Supabase REST.

``EventStore`` is the narrow interface both backends implement. SQLite is the
default and needs no credentials; ``SupabaseEventStore`` reuses the httpx-based
``SupabaseStore`` client and requires ``SUPABASE_URL`` and
``SUPABASE_SERVICE_KEY`` in the environment.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime
import json
from pathlib import Path
import sqlite3
from typing import Any

from ..storage.supabase_store import SupabaseStore
from .model import (
    Event,
    FieldChange,
    SourceRecord,
    diff_events,
    iso_utc,
    parse_dt,
    sanitize_raw,
)


@dataclass
class FetchRun:
    started_at: str
    finished_at: str
    label: str | None
    baseline: bool
    hours: int
    source_status: dict[str, str] = field(default_factory=dict)
    events_seen: int = 0
    emitted: int = 0


class EventStore(ABC):
    """Minimal persistence contract for canonical events and run health."""

    @abstractmethod
    def upsert_event(self, event: Event, *, now: datetime) -> tuple[Event, list[FieldChange], bool]:
        """Insert or update a canonical event; return (stored, changes, is_new)."""

    @abstractmethod
    def record_fetch_run(self, run: FetchRun) -> None:
        """Persist health/telemetry for one collection run."""

    @abstractmethod
    def alias_map(self) -> dict[str, str]:
        """Return learned alias key -> canonical_id mappings."""

    @abstractmethod
    def has_reminder(self, canonical_id: str, tier: int) -> bool:
        """Whether a closing-soon reminder was already emitted for this tier."""

    @abstractmethod
    def record_reminder(self, canonical_id: str, tier: int, *, now: datetime) -> None:
        """Mark a closing-soon reminder tier as emitted."""

    @abstractmethod
    def url_cache_get(self, short_url: str) -> str | None:
        """Return cached short-link expansion, if any."""

    @abstractmethod
    def url_cache_set(self, short_url: str, expanded_url: str, *, now: datetime) -> None:
        """Cache a short-link expansion."""

    @abstractmethod
    def close(self) -> None:
        """Release backing resources."""


SCHEMA = """
CREATE TABLE IF NOT EXISTS activities (
    canonical_id TEXT PRIMARY KEY,
    title TEXT NOT NULL,
    organizer TEXT,
    platform TEXT,
    prize_json TEXT,
    start_at TEXT,
    deadline_at TEXT,
    result_at TEXT,
    timezone TEXT,
    status TEXT,
    format TEXT,
    location TEXT,
    eligibility TEXT,
    registration_url TEXT,
    normalized_url TEXT,
    sources_json TEXT NOT NULL,
    tags_json TEXT NOT NULL,
    schema_version INTEGER NOT NULL,
    content_hash TEXT NOT NULL,
    first_seen_at TEXT NOT NULL,
    last_seen_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);
CREATE UNIQUE INDEX IF NOT EXISTS activities_normalized_url_idx
    ON activities (normalized_url) WHERE normalized_url IS NOT NULL AND normalized_url != '';
CREATE TABLE IF NOT EXISTS activity_sources (
    canonical_id TEXT NOT NULL REFERENCES activities (canonical_id) ON DELETE CASCADE,
    source TEXT NOT NULL,
    native_id TEXT,
    url TEXT NOT NULL,
    seen_at TEXT NOT NULL,
    PRIMARY KEY (canonical_id, source, url)
);
CREATE TABLE IF NOT EXISTS event_changes (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    canonical_id TEXT NOT NULL,
    field TEXT NOT NULL,
    old_value TEXT NOT NULL DEFAULT '',
    new_value TEXT NOT NULL DEFAULT '',
    detected_at TEXT NOT NULL,
    UNIQUE (canonical_id, field, old_value, new_value)
);
CREATE TABLE IF NOT EXISTS fetch_runs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    started_at TEXT NOT NULL,
    finished_at TEXT NOT NULL,
    label TEXT,
    baseline INTEGER NOT NULL DEFAULT 0,
    hours INTEGER NOT NULL,
    source_status_json TEXT NOT NULL,
    events_seen INTEGER NOT NULL,
    emitted INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS activity_aliases (
    alias_key TEXT PRIMARY KEY,
    canonical_id TEXT NOT NULL,
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS closing_reminders (
    canonical_id TEXT NOT NULL,
    tier_hours INTEGER NOT NULL,
    reminded_at TEXT NOT NULL,
    PRIMARY KEY (canonical_id, tier_hours)
);
CREATE TABLE IF NOT EXISTS url_cache (
    short_url TEXT PRIMARY KEY,
    expanded_url TEXT NOT NULL,
    cached_at TEXT NOT NULL
);
"""


def _json_dump(value: Any) -> str:
    return json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(",", ":"))


class SQLiteEventStore(EventStore):
    """Durable local state stored under ``data_dir/activities/activities.sqlite3``."""

    def __init__(self, data_dir: Path):
        self.data_dir = Path(data_dir)
        self.activities_dir = self.data_dir / "activities"
        self.activities_dir.mkdir(parents=True, exist_ok=True)
        self.path = self.activities_dir / "activities.sqlite3"
        self._conn = sqlite3.connect(self.path, timeout=30.0)
        self._conn.row_factory = sqlite3.Row
        self._conn.executescript(SCHEMA)
        self._conn.commit()

    @property
    def conn(self) -> sqlite3.Connection:
        return self._conn

    def close(self) -> None:
        self._conn.close()

    def __enter__(self) -> "SQLiteEventStore":
        return self

    def __exit__(self, *args: Any) -> None:
        self.close()

    def _row_to_event(self, row: sqlite3.Row) -> Event:
        return Event(
            canonical_id=row["canonical_id"],
            title=row["title"],
            organizer=row["organizer"],
            platform=row["platform"],
            prize=json.loads(row["prize_json"]) if row["prize_json"] else None,
            start_at=parse_dt(row["start_at"]),
            deadline_at=parse_dt(row["deadline_at"]),
            result_at=parse_dt(row["result_at"]),
            timezone=row["timezone"],
            status=row["status"],
            format=row["format"],
            location=row["location"],
            eligibility=row["eligibility"],
            registration_url=row["registration_url"],
            sources=[SourceRecord(**item) for item in json.loads(row["sources_json"])],
            tags=json.loads(row["tags_json"]),
            schema_version=row["schema_version"],
            content_hash=row["content_hash"],
            first_seen_at=parse_dt(row["first_seen_at"]),
            last_seen_at=parse_dt(row["last_seen_at"]),
            updated_at=parse_dt(row["updated_at"]),
        )

    def upsert_event(self, event: Event, *, now: datetime) -> tuple[Event, list[FieldChange], bool]:
        now_str = iso_utc(now) or ""
        canonical_id = event.canonical_id
        url_key = event.normalized_url()
        existing_by_url = (
            self._conn.execute(
                "SELECT canonical_id FROM activities WHERE normalized_url = ? AND canonical_id != ?",
                (url_key, canonical_id),
            ).fetchone()
            if url_key else None
        )
        if existing_by_url:
            canonical_id = existing_by_url["canonical_id"]
        row = self._conn.execute(
            "SELECT * FROM activities WHERE canonical_id = ?", (canonical_id,)
        ).fetchone()
        old = self._row_to_event(row) if row else None
        if old is not None:
            event.first_seen_at = old.first_seen_at
        else:
            event.first_seen_at = event.first_seen_at or now
        event.canonical_id = canonical_id
        event.last_seen_at = now
        event.updated_at = now
        changes = diff_events(old, event, now_str) if old is not None else []

        sources_dump = _json_dump([s.model_dump(mode="json") for s in event.sources])
        tags_dump = _json_dump(event.tags)
        prize_dump = _json_dump(event.prize.model_dump(mode="json")) if event.prize else None
        self._conn.execute(
            """
            INSERT INTO activities (
                canonical_id, title, organizer, platform, prize_json, start_at, deadline_at,
                result_at, timezone, status, format, location, eligibility, registration_url,
                normalized_url, sources_json, tags_json, schema_version, content_hash,
                first_seen_at, last_seen_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(canonical_id) DO UPDATE SET
                title=excluded.title, organizer=excluded.organizer, platform=excluded.platform,
                prize_json=excluded.prize_json, start_at=excluded.start_at,
                deadline_at=excluded.deadline_at, result_at=excluded.result_at,
                timezone=excluded.timezone, status=excluded.status, format=excluded.format,
                location=excluded.location, eligibility=excluded.eligibility,
                registration_url=excluded.registration_url, normalized_url=excluded.normalized_url,
                sources_json=excluded.sources_json, tags_json=excluded.tags_json,
                schema_version=excluded.schema_version, content_hash=excluded.content_hash,
                first_seen_at=COALESCE(activities.first_seen_at, excluded.first_seen_at),
                last_seen_at=excluded.last_seen_at, updated_at=excluded.updated_at
            """,
            (
                canonical_id, event.title, event.organizer, event.platform, prize_dump,
                iso_utc(event.start_at), iso_utc(event.deadline_at), iso_utc(event.result_at),
                event.timezone, event.status, event.format, event.location, event.eligibility,
                event.registration_url, url_key, sources_dump, tags_dump, event.schema_version,
                event.content_hash, iso_utc(event.first_seen_at), now_str, now_str,
            ),
        )
        for source in event.sources:
            self._conn.execute(
                """
                INSERT INTO activity_sources (canonical_id, source, native_id, url, seen_at)
                VALUES (?, ?, ?, ?, ?)
                ON CONFLICT(canonical_id, source, url) DO UPDATE SET
                    native_id=COALESCE(excluded.native_id, activity_sources.native_id),
                    seen_at=excluded.seen_at
                """,
                (canonical_id, source.source, source.native_id, source.url, iso_utc(source.seen_at)),
            )
        alias_keys = set(event.identity_keys())
        if url_key:
            alias_keys.add(f"url:{url_key}")
        for key in alias_keys - {""}:
            self._conn.execute(
                "INSERT OR IGNORE INTO activity_aliases (alias_key, canonical_id, created_at) VALUES (?, ?, ?)",
                (key, canonical_id, now_str),
            )
        for change in changes:
            self._conn.execute(
                """
                INSERT OR IGNORE INTO event_changes
                    (canonical_id, field, old_value, new_value, detected_at)
                VALUES (?, ?, ?, ?, ?)
                """,
                (change.canonical_id, change.field, change.old_value, change.new_value, change.detected_at),
            )
        self._conn.commit()
        return event, changes, old is None

    def record_fetch_run(self, run: FetchRun) -> None:
        self._conn.execute(
            """
            INSERT INTO fetch_runs (
                started_at, finished_at, label, baseline, hours, source_status_json,
                events_seen, emitted
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                run.started_at, run.finished_at, run.label, int(run.baseline), run.hours,
                _json_dump(run.source_status), run.events_seen, run.emitted,
            ),
        )
        self._conn.commit()

    def recent_fetch_runs(self, limit: int = 10) -> list[FetchRun]:
        rows = self._conn.execute(
            "SELECT * FROM fetch_runs ORDER BY id DESC LIMIT ?", (limit,)
        ).fetchall()
        return [
            FetchRun(
                started_at=row["started_at"],
                finished_at=row["finished_at"],
                label=row["label"],
                baseline=bool(row["baseline"]),
                hours=row["hours"],
                source_status=json.loads(row["source_status_json"]),
                events_seen=row["events_seen"],
                emitted=row["emitted"],
            )
            for row in rows
        ]

    def recent_changes(self, limit: int = 50) -> list[FieldChange]:
        rows = self._conn.execute(
            "SELECT * FROM event_changes ORDER BY id DESC LIMIT ?", (limit,)
        ).fetchall()
        return [
            FieldChange(
                canonical_id=row["canonical_id"],
                field=row["field"],
                old_value=row["old_value"],
                new_value=row["new_value"],
                detected_at=row["detected_at"],
            )
            for row in rows
        ]

    def alias_map(self) -> dict[str, str]:
        rows = self._conn.execute("SELECT alias_key, canonical_id FROM activity_aliases").fetchall()
        return {row["alias_key"]: row["canonical_id"] for row in rows}

    def has_reminder(self, canonical_id: str, tier: int) -> bool:
        row = self._conn.execute(
            "SELECT 1 FROM closing_reminders WHERE canonical_id = ? AND tier_hours = ?",
            (canonical_id, tier),
        ).fetchone()
        return row is not None

    def record_reminder(self, canonical_id: str, tier: int, *, now: datetime) -> None:
        self._conn.execute(
            "INSERT OR IGNORE INTO closing_reminders (canonical_id, tier_hours, reminded_at) VALUES (?, ?, ?)",
            (canonical_id, tier, iso_utc(now)),
        )
        self._conn.commit()

    def url_cache_get(self, short_url: str) -> str | None:
        row = self._conn.execute(
            "SELECT expanded_url FROM url_cache WHERE short_url = ?", (short_url,)
        ).fetchone()
        return row["expanded_url"] if row else None

    def url_cache_set(self, short_url: str, expanded_url: str, *, now: datetime) -> None:
        self._conn.execute(
            "INSERT INTO url_cache (short_url, expanded_url, cached_at) VALUES (?, ?, ?) "
            "ON CONFLICT(short_url) DO UPDATE SET expanded_url=excluded.expanded_url, cached_at=excluded.cached_at",
            (short_url, expanded_url, iso_utc(now)),
        )
        self._conn.commit()


class SupabaseEventStore(SupabaseStore, EventStore):
    """Supabase REST implementation of ``EventStore`` (see ``sql/supabase_schema.sql``).

    Credentials come only from ``SUPABASE_URL`` / ``SUPABASE_SERVICE_KEY`` (or
    explicit constructor arguments for tests); never from config files.
    """

    def __init__(
        self,
        url: str | None = None,
        service_key: str | None = None,
        deployment: str = "default",
        *,
        client: Any = None,
        timeout: float = 15.0,
    ):
        super().__init__(
            url=url,
            service_key=service_key,
            deployment=deployment,
            client=client,
            timeout=timeout,
        )

    @staticmethod
    def _row_to_event(row: dict[str, Any]) -> Event:
        payload = row.get("raw_payload") or {}
        data = dict(payload) if isinstance(payload, dict) else {}
        prize = None
        if row.get("prize_amount") is not None or row.get("prize_currency") or row.get("prize_raw"):
            prize = {
                "amount": row.get("prize_amount"),
                "currency": row.get("prize_currency"),
                "raw": row.get("prize_raw"),
            }
        data.update(
            {
                "canonical_id": row["canonical_id"],
                "title": row["title"],
                "organizer": row.get("organizer"),
                "platform": row.get("platform") or data.get("platform") or "unknown",
                "prize": prize if prize is not None else data.get("prize"),
                "start_at": row.get("start_at"),
                "deadline_at": row.get("deadline_at"),
                "result_at": row.get("result_at"),
                "timezone": row.get("timezone"),
                "status": row.get("status") or data.get("status") or "upcoming",
                "format": row.get("format"),
                "location": row.get("location"),
                "eligibility": row.get("eligibility"),
                "registration_url": row.get("registration_url"),
                "sources": row.get("sources_json") or data.get("sources") or [],
                "tags": row.get("tags") or data.get("tags") or [],
                "schema_version": row.get("schema_version") or data.get("schema_version") or 1,
                "content_hash": row.get("content_hash") or "",
                "first_seen_at": row.get("first_seen_at") or data.get("first_seen_at"),
                "last_seen_at": row.get("last_seen_at") or data.get("last_seen_at"),
                "updated_at": row.get("updated_at") or data.get("updated_at"),
            }
        )
        return Event(**data)

    def _select(self, table: str, params: dict[str, str]) -> list[dict[str, Any]]:
        return self._request("GET", table, params=params) or []

    def _insert(
        self,
        table: str,
        rows: list[dict[str, Any]],
        *,
        prefer: str | None = None,
        params: dict[str, str] | None = None,
    ) -> None:
        if not rows:
            return
        self._request("POST", table, payload=rows, prefer=prefer, params=params)

    def upsert_event(self, event: Event, *, now: datetime) -> tuple[Event, list[FieldChange], bool]:
        now_str = iso_utc(now) or ""
        canonical_id = event.canonical_id
        url_key = event.normalized_url()
        if url_key:
            matches = self._select(
                "activities",
                {
                    "select": "canonical_id",
                    "normalized_url": f"eq.{url_key}",
                    "canonical_id": f"neq.{canonical_id}",
                    "limit": "1",
                },
            )
            if matches:
                canonical_id = matches[0]["canonical_id"]
        rows = self._select(
            "activities", {"select": "*", "canonical_id": f"eq.{canonical_id}", "limit": "1"}
        )
        old = self._row_to_event(rows[0]) if rows else None
        if old is not None:
            event.first_seen_at = old.first_seen_at
        else:
            event.first_seen_at = event.first_seen_at or now
        event.canonical_id = canonical_id
        event.last_seen_at = now
        event.updated_at = now
        changes = diff_events(old, event, now_str) if old is not None else []

        payload = {
            "canonical_id": canonical_id,
            "title": event.title,
            "organizer": event.organizer,
            "platform": event.platform,
            "prize_amount": event.prize.amount if event.prize else None,
            "prize_currency": event.prize.currency if event.prize else None,
            "prize_raw": event.prize.raw if event.prize else None,
            "start_at": iso_utc(event.start_at),
            "deadline_at": iso_utc(event.deadline_at),
            "result_at": iso_utc(event.result_at),
            "timezone": event.timezone,
            "status": event.status,
            "format": event.format,
            "location": event.location,
            "eligibility": event.eligibility,
            "registration_url": event.registration_url,
            "normalized_url": url_key,
            "sources_json": sanitize_raw([s.model_dump(mode="json") for s in event.sources]),
            "tags": event.tags,
            "schema_version": event.schema_version,
            "content_hash": event.content_hash,
            "first_seen_at": iso_utc(event.first_seen_at),
            "last_seen_at": now_str,
            "updated_at": now_str,
            "raw_payload": sanitize_raw(event.model_dump(mode="json")),
        }
        self._insert("activities", [payload], prefer="resolution=merge-duplicates")

        self._insert(
            "activity_sources",
            [
                {
                    "canonical_id": canonical_id,
                    "source": source.source,
                    "native_id": source.native_id,
                    "url": source.url,
                    "seen_at": iso_utc(source.seen_at),
                    "raw_json": sanitize_raw(source.raw_json) if source.raw_json else None,
                }
                for source in event.sources
            ],
            prefer="resolution=merge-duplicates",
            params={"on_conflict": "canonical_id,source,url"},
        )
        alias_keys = set(event.identity_keys())
        if url_key:
            alias_keys.add(f"url:{url_key}")
        self._insert(
            "activity_aliases",
            [
                {"alias_key": key, "canonical_id": canonical_id, "created_at": now_str}
                for key in sorted(alias_keys - {""})
            ],
            prefer="resolution=ignore-duplicates",
        )
        self._insert(
            "activity_changes",
            [
                {
                    "canonical_id": c.canonical_id,
                    "field": c.field,
                    "old_value": c.old_value,
                    "new_value": c.new_value,
                    "detected_at": c.detected_at,
                }
                for c in changes
            ],
            prefer="resolution=ignore-duplicates",
        )
        return event, changes, old is None

    def record_fetch_run(self, run: FetchRun) -> None:
        self._insert(
            "activity_fetch_runs",
            [
                {
                    "source": run.label or "unknown",
                    "started_at": run.started_at,
                    "finished_at": run.finished_at,
                    "status": "success",
                    "item_count": run.events_seen,
                    "error": None,
                    "label": run.label,
                    "baseline": run.baseline,
                    "hours": run.hours,
                    "source_status_json": run.source_status,
                    "events_seen": run.events_seen,
                    "emitted": run.emitted,
                }
            ],
        )

    def recent_fetch_runs(self, limit: int = 10) -> list[FetchRun]:
        rows = self._select(
            "activity_fetch_runs",
            {"select": "*", "order": "created_at.desc", "limit": str(limit)},
        )
        return [
            FetchRun(
                started_at=row["started_at"],
                finished_at=row["finished_at"] or "",
                label=row.get("label"),
                baseline=bool(row.get("baseline")),
                hours=int(row.get("hours") or 24),
                source_status=row.get("source_status_json") or {},
                events_seen=int(row.get("events_seen") or 0),
                emitted=int(row.get("emitted") or 0),
            )
            for row in rows
        ]

    def recent_changes(self, limit: int = 50) -> list[FieldChange]:
        rows = self._select(
            "activity_changes",
            {"select": "*", "order": "id.desc", "limit": str(limit)},
        )
        return [
            FieldChange(
                canonical_id=row["canonical_id"],
                field=row["field"],
                old_value=row["old_value"],
                new_value=row["new_value"],
                detected_at=row["detected_at"],
            )
            for row in rows
        ]

    def alias_map(self) -> dict[str, str]:
        rows = self._select(
            "activity_aliases", {"select": "alias_key,canonical_id", "limit": "1000"}
        )
        return {row["alias_key"]: row["canonical_id"] for row in rows}

    def has_reminder(self, canonical_id: str, tier: int) -> bool:
        rows = self._select(
            "closing_reminders",
            {
                "select": "canonical_id",
                "canonical_id": f"eq.{canonical_id}",
                "tier_hours": f"eq.{tier}",
                "limit": "1",
            },
        )
        return bool(rows)

    def record_reminder(self, canonical_id: str, tier: int, *, now: datetime) -> None:
        self._insert(
            "closing_reminders",
            [{"canonical_id": canonical_id, "tier_hours": tier, "reminded_at": iso_utc(now)}],
            prefer="resolution=ignore-duplicates",
        )

    def url_cache_get(self, short_url: str) -> str | None:
        rows = self._select(
            "url_cache",
            {"select": "expanded_url", "short_url": f"eq.{short_url}", "limit": "1"},
        )
        return rows[0]["expanded_url"] if rows else None

    def url_cache_set(self, short_url: str, expanded_url: str, *, now: datetime) -> None:
        self._insert(
            "url_cache",
            [{"short_url": short_url, "expanded_url": expanded_url, "cached_at": iso_utc(now)}],
            prefer="resolution=merge-duplicates",
        )
