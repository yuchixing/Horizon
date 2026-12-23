"""Optional Supabase REST shared-state store for Horizon.

Uses httpx (already a core dependency) against Supabase's auto-generated
PostgREST API. Requires ``SUPABASE_URL`` and ``SUPABASE_SERVICE_KEY`` in the
environment; the service key must stay server-side.

This is a ready-to-use, opt-in module — not wired into the main pipeline.
Local JSON files under ``data_dir`` remain the default state backend.
See ``sql/supabase_schema.sql`` for the expected tables.
"""

from __future__ import annotations

import json
import os
from datetime import datetime, timezone
from typing import Any, Iterable

import httpx


# Event columns tracked for field-level change detection.
TRACKED_FIELDS = frozenset(
    {"title", "url", "source_type", "published_at", "content_hash", "metadata"}
)


def _text(value: Any) -> str:
    """Normalize a column value to a comparable, non-null string."""
    if value is None:
        return ""
    if isinstance(value, (dict, list)):
        return json.dumps(value, sort_keys=True, ensure_ascii=False)
    return str(value)


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


class SupabaseStore:
    """Upsert/query seen events and log field-level changes via Supabase REST."""

    def __init__(
        self,
        url: str | None = None,
        service_key: str | None = None,
        deployment: str = "default",
        *,
        client: httpx.Client | None = None,
        timeout: float = 15.0,
    ):
        self.url = (url if url is not None else os.environ.get("SUPABASE_URL", "")).rstrip("/")
        self.service_key = (
            service_key
            if service_key is not None
            else os.environ.get("SUPABASE_SERVICE_KEY", "")
        )
        if not self.url or not self.service_key:
            raise ValueError(
                "SUPABASE_URL and SUPABASE_SERVICE_KEY are required to use SupabaseStore"
            )
        self.deployment = deployment
        self._client = client
        self._owns_client = client is None
        self._timeout = timeout

    @property
    def client(self) -> httpx.Client:
        if self._client is None:
            self._client = httpx.Client(timeout=self._timeout)
        return self._client

    def close(self) -> None:
        if self._owns_client and self._client is not None:
            self._client.close()
            self._client = None

    def __enter__(self) -> "SupabaseStore":
        return self

    def __exit__(self, *exc: object) -> None:
        self.close()

    def _request(
        self,
        method: str,
        table: str,
        *,
        params: dict[str, str] | None = None,
        payload: Any = None,
        prefer: str | None = None,
    ) -> Any:
        headers = {
            "apikey": self.service_key,
            "Authorization": f"Bearer {self.service_key}",
            "Content-Type": "application/json",
            "Accept": "application/json",
        }
        if prefer:
            headers["Prefer"] = prefer
        response = self.client.request(
            method,
            f"{self.url}/rest/v1/{table}",
            params=params,
            json=payload,
            headers=headers,
        )
        response.raise_for_status()
        if not response.content:
            return None
        return response.json()

    def get_seen_events(
        self, *, deployment: str | None = None, limit: int = 1000
    ) -> dict[str, dict[str, Any]]:
        """Return seen events keyed by ``event_key``, newest first."""
        params = {
            "select": (
                "event_key,title,url,source_type,published_at,content_hash,"
                "metadata,first_seen_at,last_seen_at,deployment"
            ),
            "order": "last_seen_at.desc",
            "limit": str(limit),
        }
        if deployment is not None:
            params["deployment"] = f"eq.{deployment}"
        rows = self._request("GET", "events", params=params) or []
        return {row["event_key"]: row for row in rows}

    def get_event(self, event_key: str) -> dict[str, Any] | None:
        """Return one event row, or None if the key has not been seen."""
        rows = self._request(
            "GET",
            "events",
            params={"select": "*", "event_key": f"eq.{event_key}", "limit": "1"},
        ) or []
        return rows[0] if rows else None

    @staticmethod
    def _validate_fields(fields: dict[str, Any]) -> None:
        unknown = set(fields) - TRACKED_FIELDS
        if unknown:
            raise ValueError(f"unsupported event fields: {', '.join(sorted(unknown))}")

    def detect_changes(
        self, event_key: str, fields: dict[str, Any]
    ) -> list[dict[str, str]]:
        """Compare *fields* against the stored event and return changed fields.

        Returns change rows ready for ``record_changes``. A missing event
        produces a change row for every supplied field (old value empty).
        """
        self._validate_fields(fields)
        current = self.get_event(event_key)
        changes = []
        for field, value in fields.items():
            old_value = _text(current.get(field) if current else None)
            new_value = _text(value)
            if old_value != new_value:
                changes.append(
                    {
                        "event_key": event_key,
                        "deployment": self.deployment,
                        "field": field,
                        "old_value": old_value,
                        "new_value": new_value,
                    }
                )
        return changes

    def upsert_event(self, event_key: str, fields: dict[str, Any]) -> dict[str, Any]:
        """Insert or update a seen event, refreshing ``last_seen_at``."""
        self._validate_fields(fields)
        now = _utc_now()
        payload = {
            "event_key": event_key,
            "deployment": self.deployment,
            "last_seen_at": now,
            "updated_at": now,
            **fields,
        }
        rows = self._request(
            "POST",
            "events",
            payload=[payload],
            prefer="resolution=merge-duplicates,return=representation",
        )
        return rows[0] if rows else payload

    def record_event_source(self, event_key: str, source_name: str) -> None:
        """Record that *event_key* was observed via *source_name*."""
        self._request(
            "POST",
            "event_sources",
            payload=[
                {
                    "event_key": event_key,
                    "source_name": source_name,
                    "deployment": self.deployment,
                    "last_seen_at": _utc_now(),
                }
            ],
            prefer="resolution=merge-duplicates",
        )

    def record_changes(self, changes: Iterable[dict[str, str]]) -> list[dict[str, Any]]:
        """Log field-level changes idempotently (unique constraint on old/new)."""
        rows = list(changes)
        if not rows:
            return []
        return self._request(
            "POST",
            "event_changes",
            payload=rows,
            prefer="resolution=ignore-duplicates,return=representation",
        ) or []

    def sync_event(
        self,
        event_key: str,
        fields: dict[str, Any],
        *,
        source_name: str | None = None,
    ) -> tuple[dict[str, Any], list[dict[str, str]]]:
        """Detect field changes, upsert the event, and log sources/changes."""
        changes = self.detect_changes(event_key, fields)
        row = self.upsert_event(event_key, fields)
        if source_name:
            self.record_event_source(event_key, source_name)
        self.record_changes(changes)
        return row, changes

    def upsert_fetch_run(self, run_key: str, **fields: Any) -> dict[str, Any]:
        """Insert or update a fetch run summary."""
        payload = {
            "run_key": run_key,
            "deployment": self.deployment,
            "updated_at": _utc_now(),
            **fields,
        }
        rows = self._request(
            "POST",
            "fetch_runs",
            payload=[payload],
            prefer="resolution=merge-duplicates,return=representation",
        )
        return rows[0] if rows else payload

    def upsert_delivery(
        self, delivery_key: str, *, channel: str, date: str, **fields: Any
    ) -> dict[str, Any]:
        """Insert or update a delivery record."""
        payload = {
            "delivery_key": delivery_key,
            "deployment": self.deployment,
            "channel": channel,
            "date": date,
            "updated_at": _utc_now(),
            **fields,
        }
        rows = self._request(
            "POST",
            "deliveries",
            payload=[payload],
            prefer="resolution=merge-duplicates,return=representation",
        )
        return rows[0] if rows else payload
