"""SQLite state, field-level diffs, and baseline vs incremental report tests."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
import json

from src.activities.model import Event, Prize, SourceRecord
from src.activities.report import build_report, write_report
from src.activities.store import SQLiteEventStore

NOW = datetime(2026, 12, 23, 12, 0, tzinfo=timezone.utc)


def event(
    canonical_id: str = "devpost:100",
    title: str = "AI Hackathon 2026",
    url: str = "https://devpost.com/hackathons/ai-2026",
    *,
    deadline_at: datetime | None = None,
    prize: Prize | None = None,
    status: str = "upcoming",
    platform: str = "devpost",
    tags: list[str] | None = None,
) -> Event:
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
        sources=[SourceRecord(source=platform, native_id=canonical_id, url=url, seen_at=NOW, tier="official")],
        content_hash="",
    )
    from src.activities.model import content_hash, derive_status
    ev.status = derive_status(ev, NOW)
    ev.content_hash = content_hash(ev)
    return ev


def test_field_level_change_detection(tmp_path):
    deadline = NOW + timedelta(days=30)
    with SQLiteEventStore(tmp_path) as store:
        initial = event(deadline_at=deadline, prize=Prize(amount=1000, currency="USD", raw="$1,000"))
        stored, changes, is_new = store.upsert_event(initial, now=NOW)
        assert is_new and changes == []
        assert stored.first_seen_at == NOW

        later = NOW + timedelta(hours=6)
        updated = event(
            deadline_at=deadline + timedelta(days=7),
            prize=Prize(amount=5000, currency="USD", raw="$5,000"),
        )
        stored2, changes2, is_new2 = store.upsert_event(updated, now=later)
        assert not is_new2
        fields = {c.field for c in changes2}
        assert {"deadline_at", "prize"} <= fields
        assert stored2.first_seen_at == NOW and stored2.updated_at == later
        # Idempotent upsert produces no further changes.
        _, changes3, _ = store.upsert_event(updated, now=later + timedelta(minutes=1))
        assert changes3 == []
        assert len(store.recent_changes()) == 2


def test_status_change_is_detected(tmp_path):
    with SQLiteEventStore(tmp_path) as store:
        store.upsert_event(event(deadline_at=NOW + timedelta(days=10)), now=NOW)
        updated = event(deadline_at=NOW + timedelta(hours=12))
        _, changes, _ = store.upsert_event(updated, now=NOW)
        assert "status" in {c.field for c in changes}
        assert any(c.field == "status" and c.new_value == "closing_soon" for c in changes)


def test_baseline_records_state_without_emitting_and_incremental_only_emits_changes(tmp_path):
    initial = event(deadline_at=NOW + timedelta(days=20))
    soon = event("devpost:200", "T-20h Challenge", "https://devpost.com/hackathons/t20",
                 deadline_at=NOW + timedelta(hours=20), tags=["ai"])

    with SQLiteEventStore(tmp_path) as store:
        baseline = build_report(
            [initial, soon], store, NOW, label="[国外]", hours=24, baseline=True,
            source_status={"devpost": "ok:2"},
        )
        assert baseline.events_seen == 2 and baseline.items == []
        assert store.has_reminder("devpost:200", 24)
        assert store.recent_changes() == []
        paths = write_report(tmp_path, baseline)
        assert "基线状态已记录" in paths["latest"].read_text(encoding="utf-8")

        # Unchanged state emits nothing.
        same = build_report(
            [initial, soon], store, NOW + timedelta(hours=1), label="[国外]", hours=24,
            baseline=False, source_status={"devpost": "ok:2"},
        )
        assert same.items == []

        # Deadline change + brand new event emit only those two.
        changed = event(deadline_at=NOW + timedelta(days=14))
        new = event("devpost:300", "New Bounty", "https://devpost.com/hackathons/bounty",
                    deadline_at=NOW + timedelta(days=5), platform="devpost")
        incremental = build_report(
            [changed, soon, new], store, NOW + timedelta(hours=2), label="[国外]", hours=24,
            baseline=False, source_status={"devpost": "ok:3"},
        )
        assert incremental.events_seen == 3
        assert len(incremental.items) == 2
        by_id = {item.event.canonical_id: item for item in incremental.items}
        assert by_id["devpost:100"].reasons == ["changed"]
        assert any(c.field == "deadline_at" for c in by_id["devpost:100"].changes)
        assert by_id["devpost:300"].reasons == ["new"]

        paths = write_report(tmp_path, incremental)
        md = paths["latest"].read_text(encoding="utf-8")
        assert "# [国外] 活动增量报告" in md
        assert "## devpost / ai" in md
        assert "[changed]" in md and "[new]" in md
        assert "`deadline_at`" in md
        feed = json.loads(paths["feed"].read_text(encoding="utf-8"))
        assert feed["emitted"] == 2 and feed["baseline"] is False


def test_closing_soon_reminder_fires_once_per_tier(tmp_path):
    with SQLiteEventStore(tmp_path) as store:
        # Baseline with a far deadline; no reminders recorded.
        far = event(deadline_at=NOW + timedelta(days=10))
        build_report([far], store, NOW, label="[国外]", hours=24, baseline=True, source_status={})

        # Crosses T-72h tier -> one closing_soon item.
        tier72 = event(deadline_at=NOW + timedelta(hours=60))
        r1 = build_report([tier72], store, NOW, label="[国外]", hours=24, baseline=False, source_status={})
        assert len(r1.items) == 1 and "closing_soon" in r1.items[0].reasons
        assert r1.items[0].reminder_tier == 72

        # Same tier on next run -> no duplicate reminder.
        r2 = build_report([tier72], store, NOW, label="[国外]", hours=24, baseline=False, source_status={})
        assert r2.items == []

        # Crosses T-24h tier -> new reminder.
        tier24 = event(deadline_at=NOW + timedelta(hours=18))
        r3 = build_report([tier24], store, NOW, label="[国外]", hours=24, baseline=False, source_status={})
        assert len(r3.items) == 1 and r3.items[0].reminder_tier == 24


def test_fetch_run_health_log(tmp_path):
    from src.activities.store import FetchRun
    with SQLiteEventStore(tmp_path) as store:
        store.record_fetch_run(FetchRun(
            started_at="2026-12-23T11:00:00Z", finished_at="2026-12-23T12:00:00Z",
            label="[国外]", baseline=False, hours=24,
            source_status={"devpost": "ok:2", "kaggle": "skipped"}, events_seen=2, emitted=1,
        ))
        runs = store.recent_fetch_runs()
        assert len(runs) == 1 and runs[0].source_status["kaggle"] == "skipped"
