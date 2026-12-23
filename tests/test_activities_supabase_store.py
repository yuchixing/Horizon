"""Mocked Supabase REST parity tests for the activity EventStore backends."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
import json
import re

import httpx
import pytest

from src.activities.cli import DEFAULT_CONFIG, build_event_store, main
from src.activities.model import Prize, SourceRecord, content_hash, derive_status
from src.activities.report import build_report, write_report
from src.activities.store import FetchRun, SQLiteEventStore, SupabaseEventStore

NOW = datetime(2026, 12, 23, 12, 0, tzinfo=timezone.utc)
TEST_KEY = "test-service-key"
URL = "https://example.supabase.co"


def _event(
    canonical_id: str = "devpost:100",
    title: str = "AI Hackathon 2026",
    url: str = "https://devpost.com/hackathons/ai-2026",
    *,
    deadline_at: datetime | None = None,
    prize: Prize | None = None,
    status: str = "upcoming",
    platform: str = "devpost",
    tags: list[str] | None = None,
    raw_json: dict | None = None,
):
    from src.activities.model import Event

    ev = Event(
        canonical_id=canonical_id,
        title=title,
        organizer="Devpost",
        platform=platform,
        deadline_at=deadline_at,
        prize=prize,
        status=status,  # type: ignore[arg-type]
        registration_url=url,
        tags=tags or ["ai"],
        sources=[
            SourceRecord(
                source=platform,
                native_id=canonical_id,
                url=url,
                seen_at=NOW,
                raw_json=raw_json,
                tier="official",
            )
        ],
        content_hash="",
    )
    ev.status = derive_status(ev, NOW)
    ev.content_hash = content_hash(ev)
    return ev


def _coerce(value: str):
    if value == "null":
        return None
    if re.fullmatch(r"-?\d+", value):
        return int(value)
    if value in {"true", "false"}:
        return value == "true"
    return value


class FakePostgREST:
    """Minimal in-memory stand-in for PostgREST used by SupabaseEventStore."""

    UNIQUE_KEYS = {
        "activities": ("canonical_id",),
        "activity_sources": ("canonical_id", "source", "url"),
        "activity_changes": ("canonical_id", "field", "old_value", "new_value"),
        "activity_fetch_runs": (),
        "activity_aliases": ("alias_key",),
        "closing_reminders": ("canonical_id", "tier_hours"),
        "url_cache": ("short_url",),
    }

    IDENTITY_TABLES = {"activity_changes", "activity_fetch_runs"}

    def __init__(self):
        self.tables: dict[str, list[dict]] = {name: [] for name in self.UNIQUE_KEYS}
        self.requests: list[tuple[str, str, str | None, object]] = []
        self._next_id = 1

    def handler(self, request: httpx.Request) -> httpx.Response:
        assert request.headers["apikey"] == TEST_KEY
        assert request.headers["Authorization"] == f"Bearer {TEST_KEY}"
        table = request.url.path.rsplit("/", 1)[-1]
        assert table in self.tables, table
        params = request.url.params
        prefer = request.headers.get("Prefer")
        rows = self.tables[table]
        body = json.loads(request.content) if request.content else None
        self.requests.append((request.method, table, prefer, body))

        if request.method == "GET":
            result = [dict(row) for row in rows]
            for key, value in params.items():
                if key in {"select", "order", "limit", "offset"}:
                    continue
                op, _, raw = value.partition(".")
                target = _coerce(raw)
                if op == "eq":
                    result = [row for row in result if row.get(key) == target]
                elif op == "neq":
                    result = [row for row in result if row.get(key) != target]
                else:
                    raise AssertionError(f"unsupported operator: {value}")
            order = params.get("order")
            if order:
                column, _, direction = order.rpartition(".")
                result.sort(
                    key=lambda row: (row.get(column) is None, row.get(column) or ""),
                    reverse=(direction == "desc"),
                )
            offset = int(params.get("offset", "0"))
            limit = int(params.get("limit", "1000"))
            return httpx.Response(200, json=result[offset:offset + limit])

        if request.method == "POST":
            if table == "activity_sources" and "resolution=merge-duplicates" in (prefer or ""):
                assert params.get("on_conflict") == "canonical_id,source,url"
            incoming = body if isinstance(body, list) else [body]
            unique = self.UNIQUE_KEYS[table]
            ignore = "resolution=ignore-duplicates" in (prefer or "")
            for row in incoming:
                index = next(
                    (
                        i for i, existing in enumerate(rows)
                        if unique and all(existing.get(k) == row.get(k) for k in unique)
                    ),
                    None,
                )
                if index is not None:
                    if ignore:
                        continue
                    rows[index] = {**rows[index], **row}
                else:
                    new_row = dict(row)
                    if table in self.IDENTITY_TABLES:
                        new_row.setdefault("id", self._next_id)
                        self._next_id += 1
                    rows.append(new_row)
            if "return=representation" in (prefer or ""):
                return httpx.Response(201, json=incoming)
            return httpx.Response(201)
        raise AssertionError(request.method)


def _make_store(fake: FakePostgREST) -> SupabaseEventStore:
    return SupabaseEventStore(
        url=URL,
        service_key=TEST_KEY,
        client=httpx.Client(transport=httpx.MockTransport(fake.handler)),
    )


def _scenario(factory, output_dir):
    """Run baseline + unchanged + incremental + closing-soon against one store."""
    deadline = NOW + timedelta(days=20)
    with factory() as store:
        baseline = build_report(
            [_event(deadline_at=deadline), _event(
                "devpost:200", "T-20h Challenge", "https://devpost.com/hackathons/t20",
                deadline_at=NOW + timedelta(hours=20),
            )],
            store, NOW, label="[国外]", hours=24, baseline=True,
            source_status={"devpost": "ok:2"},
        )
        baseline_paths = write_report(output_dir, baseline)

        same = build_report(
            [_event(deadline_at=deadline), _event(
                "devpost:200", "T-20h Challenge", "https://devpost.com/hackathons/t20",
                deadline_at=NOW + timedelta(hours=20),
            )],
            store, NOW + timedelta(hours=1), label="[国外]", hours=24,
            baseline=False, source_status={"devpost": "ok:2"},
        )
        changed = _event(deadline_at=NOW + timedelta(days=14),
                         prize=Prize(amount=5000, currency="USD", raw="$5,000"))
        new = _event("devpost:300", "New Bounty", "https://devpost.com/hackathons/bounty",
                     deadline_at=NOW + timedelta(days=5))
        urgent = _event("devpost:400", "T-18h Sprint", "https://devpost.com/hackathons/t18",
                        deadline_at=NOW + timedelta(hours=18))
        incremental = build_report(
            [changed, _event(
                "devpost:200", "T-20h Challenge", "https://devpost.com/hackathons/t20",
                deadline_at=NOW + timedelta(hours=20),
            ), new, urgent],
            store, NOW + timedelta(hours=2), label="[国外]", hours=24,
            baseline=False, source_status={"devpost": "ok:4"},
        )
        incremental_paths = write_report(output_dir, incremental)
        store.record_fetch_run(FetchRun(
            started_at="2026-12-23T11:00:00Z", finished_at=incremental.generated_at,
            label="[国外]", baseline=False, hours=24,
            source_status={"devpost": "ok:4"}, events_seen=4, emitted=len(incremental.items),
        ))
        return {
            "baseline": baseline.to_feed(),
            "same": same.to_feed(),
            "incremental": incremental.to_feed(),
            "baseline_md": baseline_paths["latest"].read_text(encoding="utf-8"),
            "incremental_md": incremental_paths["latest"].read_text(encoding="utf-8"),
            "feed_json": incremental_paths["feed"].read_text(encoding="utf-8"),
            "changes": [(c.canonical_id, c.field, c.old_value, c.new_value)
                        for c in store.recent_changes()],
            "runs": [(r.label, r.baseline, r.hours, r.source_status, r.events_seen, r.emitted)
                     for r in store.recent_fetch_runs()],
            "aliases": store.alias_map(),
        }


def test_missing_env_vars_fail_without_sqlite_fallback(monkeypatch, tmp_path, capsys):
    monkeypatch.delenv("SUPABASE_URL", raising=False)
    monkeypatch.delenv("SUPABASE_SERVICE_KEY", raising=False)
    config_path = DEFAULT_CONFIG
    with pytest.raises(ValueError, match=r"SUPABASE_URL and SUPABASE_SERVICE_KEY"):
        build_event_store({"state": {"backend": "supabase"}}, tmp_path)
    with pytest.raises(ValueError, match="SUPABASE_URL"):
        SupabaseEventStore()

    with pytest.raises(SystemExit) as exc:
        main(["-c", str(config_path), "-d", str(tmp_path), "--state-backend", "supabase"])
    assert exc.value.code == 2
    assert "SUPABASE_URL" in capsys.readouterr().err
    assert not (tmp_path / "activities" / "activities.sqlite3").exists()


def test_backend_selection_defaults_to_sqlite_and_cli_overrides(tmp_path):
    assert isinstance(build_event_store({}, tmp_path), SQLiteEventStore)
    assert isinstance(build_event_store({"state": {"backend": "sqlite"}}, tmp_path), SQLiteEventStore)
    assert isinstance(
        build_event_store({"state": {"backend": "supabase"}}, tmp_path, state_backend="sqlite"),
        SQLiteEventStore,
    )
    with pytest.raises(ValueError, match="unknown state.backend"):
        build_event_store({"state": {"backend": "redis"}}, tmp_path)


def test_upsert_canonical_dedup_and_sanitized_payload():
    fake = FakePostgREST()
    with _make_store(fake) as store:
        first = _event(raw_json={"api_key": "should-not-persist", "rank": 1})
        stored, changes, is_new = store.upsert_event(first, now=NOW)
        assert is_new and changes == []
        assert stored.canonical_id == "devpost:100" and stored.first_seen_at == NOW
        assert len(fake.tables["activities"]) == 1
        assert len(fake.tables["activity_sources"]) == 1
        assert "url:https://devpost.com/hackathons/ai-2026" in store.alias_map()
        assert "api_key" not in json.dumps(fake.tables["activities"][0]["raw_payload"])
        assert "should-not-persist" not in json.dumps(fake.tables["activities"][0])

        # Same normalized URL with a tracking parameter must dedup onto the same canonical ID.
        duplicate = _event(
            canonical_id="other:999",
            title="AI Hackathon 2026 (updated)",
            url="https://devpost.com/hackathons/ai-2026?utm_source=newsletter",
            prize=Prize(amount=2000, currency="USD", raw="$2,000"),
        )
        stored2, changes2, is_new2 = store.upsert_event(duplicate, now=NOW + timedelta(hours=1))
        assert not is_new2
        assert stored2.canonical_id == "devpost:100"
        assert {"title", "prize", "registration_url"} <= {c.field for c in changes2}
        assert len(fake.tables["activities"]) == 1
        assert len(store.recent_changes()) == 3


def test_field_level_changes_are_idempotent():
    fake = FakePostgREST()
    with _make_store(fake) as store:
        initial = _event(deadline_at=NOW + timedelta(days=30),
                         prize=Prize(amount=1000, currency="USD", raw="$1,000"))
        _, changes, is_new = store.upsert_event(initial, now=NOW)
        assert is_new and changes == []

        later = NOW + timedelta(hours=6)
        updated = _event(deadline_at=NOW + timedelta(days=37),
                         prize=Prize(amount=5000, currency="USD", raw="$5,000"))
        stored, changes2, is_new2 = store.upsert_event(updated, now=later)
        assert not is_new2
        assert {"deadline_at", "prize"} <= {c.field for c in changes2}
        assert stored.first_seen_at == NOW and stored.updated_at == later

        _, changes3, _ = store.upsert_event(updated, now=later + timedelta(minutes=1))
        assert changes3 == []
        assert len(store.recent_changes()) == 2
        assert fake.tables["activity_changes"][0]["detected_at"].endswith("Z")


def test_parity_with_sqlite_for_baseline_incremental_and_reports(tmp_path):
    sqlite_dir = tmp_path / "sqlite"
    supabase_dir = tmp_path / "supabase"
    sqlite_dir.mkdir()
    supabase_dir.mkdir()
    fake = FakePostgREST()

    sqlite_result = _scenario(lambda: SQLiteEventStore(sqlite_dir), sqlite_dir)
    supabase_result = _scenario(
        lambda: SupabaseEventStore(
            url=URL,
            service_key=TEST_KEY,
            client=httpx.Client(transport=httpx.MockTransport(fake.handler)),
        ),
        supabase_dir,
    )

    assert sqlite_result["baseline"]["items"] == []
    assert supabase_result["baseline"]["items"] == []
    assert sqlite_result["same"]["items"] == []
    assert supabase_result["same"]["items"] == []
    emitted = sqlite_result["incremental"]
    reasons = {item["event"]["canonical_id"]: item["reasons"] for item in emitted["items"]}
    assert reasons["devpost:100"] == ["changed"]
    assert reasons["devpost:300"] == ["new"]
    assert "closing_soon" in reasons["devpost:400"]
    for key in ("baseline", "same", "incremental", "baseline_md", "incremental_md",
                "feed_json", "changes", "runs", "aliases"):
        assert supabase_result[key] == sqlite_result[key], key

    assert len(fake.tables["activities"]) == 4
    assert any(call[1] == "activity_fetch_runs" for call in fake.requests)
    assert all(
        call[2] in {"resolution=merge-duplicates", "resolution=ignore-duplicates", None}
        for call in fake.requests if call[0] == "POST"
    )


def test_reminders_and_url_cache_match_sqlite(tmp_path):
    fake = FakePostgREST()
    stores = [
        SQLiteEventStore(tmp_path / "sqlite-income"),
        SupabaseEventStore(
            url=URL,
            service_key=TEST_KEY,
            client=httpx.Client(transport=httpx.MockTransport(fake.handler)),
        ),
    ]
    for store in stores:
        assert not store.has_reminder("devpost:100", 72)
        store.record_reminder("devpost:100", 72, now=NOW)
        assert store.has_reminder("devpost:100", 72)
        assert not store.has_reminder("devpost:100", 24)
        assert store.url_cache_get("https://bit.ly/abc") is None
        store.url_cache_set("https://bit.ly/abc", "https://devpost.com/hackathons/ai-2026", now=NOW)
        assert store.url_cache_get("https://bit.ly/abc") == "https://devpost.com/hackathons/ai-2026"
        store.close()
