"""Tests for split theme configs, display labels, and optional Supabase store."""

from __future__ import annotations

import asyncio
from datetime import datetime, timezone
import json
from pathlib import Path

import httpx
import pytest

from src.ai.localization import apply_label
from src.ai.summarizer import DailySummarizer
from src.models import ContentItem, SourceType, WebhookConfig
from src.orchestrator import HorizonOrchestrator
from src.services.webhook import WebhookNotifier
from src.storage.manager import StorageManager
from src.storage.supabase_store import SupabaseStore


ROOT = Path(__file__).resolve().parents[1]


def _item() -> ContentItem:
    return ContentItem(
        id="rss:test:1",
        source_type=SourceType.RSS,
        title="Example story",
        url="https://example.com/story",
        published_at=datetime(2026, 12, 23, tzinfo=timezone.utc),
    )


def _load_in_tmp(tmp_path: Path, config_file: str, dir_name: str | None = None):
    source = ROOT / config_file
    data_dir = tmp_path / (dir_name or source.parent.name)
    data_dir.mkdir(parents=True, exist_ok=True)
    target = data_dir / "config.json"
    target.write_text(source.read_text(encoding="utf-8"), encoding="utf-8")
    storage = StorageManager(data_dir=str(data_dir))
    return storage, storage.load_config()


@pytest.mark.parametrize(
    "config_file,expected_label",
    [
        ("data/overseas/config.json", "[国外]"),
        ("data/domestic/config.json", "[国内]"),
        ("data/config.github.json", ""),
    ],
)
def test_theme_configs_load_and_validate(tmp_path, config_file, expected_label):
    storage, config = _load_in_tmp(tmp_path, config_file)
    assert config.display.label == expected_label
    assert (ROOT / config.processing.profiles_dir).is_dir()
    # Orchestrator initialization validates profile and digest references.
    HorizonOrchestrator(config, storage)


def test_domestic_config_has_domestic_channels_and_no_secrets(tmp_path):
    _, config = _load_in_tmp(tmp_path, "data/domestic/config.json")
    assert config.ai.enabled is False
    assert config.ai.provider is None
    assert config.ai.model == ""
    assert config.ai.api_key_env == ""
    assert config.ai.languages == ["zh"]
    assert config.sources.rss
    assert config.digest.category_groups
    for feed in config.sources.rss:
        assert feed.url.scheme == "https"
    raw = (ROOT / "data/domestic/config.json").read_text(encoding="utf-8")
    assert "sk-" not in raw
    assert "SUPABASE_SERVICE_KEY" not in raw


def test_apply_label():
    assert apply_label("Horizon Daily", "") == "Horizon Daily"
    assert apply_label("Horizon Daily", "  [国外]  ") == "[国外] Horizon Daily"


@pytest.mark.parametrize("label", ["", "[国外]", "[国内]"])
def test_summary_markdown_title(label):
    summarizer = DailySummarizer(label=label)
    expected = f"# {label} Horizon 每日速递 - 2026-12-23" if label else "# Horizon 每日速递 - 2026-12-23"
    assert asyncio.run(summarizer.generate_summary([], "2026-12-23", 0, language="zh")).startswith(expected)
    assert asyncio.run(summarizer.generate_summary([_item()], "2026-12-23", 1, language="zh")).startswith(expected)
    assert summarizer.generate_webhook_overview([_item()], "2026-12-23", 1, language="zh").startswith(expected)


def test_webhook_message_title_with_label(monkeypatch):
    url_env = "HORIZON_TEST_WEBHOOK_URL"
    monkeypatch.setenv(url_env, "https://example.com/hook")
    notifier = WebhookNotifier(
        WebhookConfig(enabled=True, url_env=url_env, delivery="summary"),
        label="[国外]",
    )
    messages = notifier.build_daily_summary_messages(
        summary="# [国外] Horizon Daily - 2026-12-23",
        important_items=[],
        all_items_count=0,
        date="2026-12-23",
        lang="en",
        summarizer=DailySummarizer(label="[国外]"),
    )
    assert messages[0]["message_title"] == "[国外] Horizon 2026-12-23 Daily"


def test_docs_post_filename_distinct_per_deployment(tmp_path):
    _, overseas = _load_in_tmp(tmp_path, "data/overseas/config.json", "overseas")
    _, domestic = _load_in_tmp(tmp_path, "data/domestic/config.json", "domestic")
    _, fallback = _load_in_tmp(tmp_path, "data/config.github.json", "data")

    overseas_name = HorizonOrchestrator(overseas, StorageManager(data_dir=str(tmp_path / "overseas")))._docs_post_filename("2026-12-23", "zh")
    domestic_name = HorizonOrchestrator(domestic, StorageManager(data_dir=str(tmp_path / "domestic")))._docs_post_filename("2026-12-23", "zh")
    fallback_name = HorizonOrchestrator(fallback, StorageManager(data_dir=str(tmp_path / "data")))._docs_post_filename("2026-12-23", "zh")

    assert overseas_name == "2026-12-23-overseas-summary-zh.md"
    assert domestic_name == "2026-12-23-domestic-summary-zh.md"
    assert fallback_name == "2026-12-23-summary-zh.md"


def test_supabase_store_requires_credentials(monkeypatch):
    monkeypatch.delenv("SUPABASE_URL", raising=False)
    monkeypatch.delenv("SUPABASE_SERVICE_KEY", raising=False)
    with pytest.raises(ValueError, match="SUPABASE_URL"):
        SupabaseStore()


def _mock_store(handler, deployment: str = "overseas") -> SupabaseStore:
    return SupabaseStore(
        url="https://example.supabase.co/",
        service_key="test-service-key",
        deployment=deployment,
        client=httpx.Client(transport=httpx.MockTransport(handler)),
    )


def test_supabase_store_get_seen_events():
    seen = [
        {"event_key": "rss:a:1", "title": "First", "last_seen_at": "2026-12-23T00:00:00+00:00"},
        {"event_key": "rss:a:2", "title": "Second", "last_seen_at": "2026-12-22T00:00:00+00:00"},
    ]
    requests = []

    def handler(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        assert request.url.path == "/rest/v1/events"
        assert request.headers["apikey"] == "test-service-key"
        assert request.headers["Authorization"] == "Bearer test-service-key"
        assert request.url.params["deployment"] == "eq.overseas"
        return httpx.Response(200, json=seen)

    store = _mock_store(handler)
    assert store.get_seen_events(deployment="overseas") == {row["event_key"]: row for row in seen}
    assert requests[0].url.params["order"] == "last_seen_at.desc"
    assert requests[0].url.params["limit"] == "1000"


def test_supabase_store_detect_changes():
    stored = {
        "event_key": "rss:a:1",
        "title": "Old title",
        "content_hash": "hash-1",
        "metadata": {"score": 7},
    }

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.params.get("event_key") == "eq.rss:a:1":
            return httpx.Response(200, json=[stored])
        return httpx.Response(200, json=[])

    store = _mock_store(handler)
    changes = store.detect_changes(
        "rss:a:1",
        {"title": "New title", "content_hash": "hash-1", "metadata": {"score": 7}},
    )
    assert changes == [
        {
            "event_key": "rss:a:1",
            "deployment": "overseas",
            "field": "title",
            "old_value": "Old title",
            "new_value": "New title",
        }
    ]

    new_changes = store.detect_changes("rss:a:2", {"title": "Brand new"})
    assert len(new_changes) == 1
    assert new_changes[0]["old_value"] == ""
    assert new_changes[0]["new_value"] == "Brand new"

    with pytest.raises(ValueError, match="unsupported event fields"):
        store.detect_changes("rss:a:1", {"unexpected": "x"})


def test_supabase_store_sync_event_upserts_and_logs_changes():
    calls = []

    def handler(request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content) if request.content else None
        calls.append((request.url.path, request.method, request.headers.get("Prefer"), body))
        if request.method == "GET":
            return httpx.Response(200, json=[])
        return httpx.Response(201, json=[{"status": "ok"}])

    store = _mock_store(handler)
    fields = {"title": "Story", "url": "https://example.com/story", "source_type": "rss"}
    row, changes = store.sync_event("rss:a:1", fields, source_name="rss/少数派")

    assert row["status"] == "ok"
    assert len(changes) == 3
    assert [path for path, _, _, _ in calls] == [
        "/rest/v1/events",
        "/rest/v1/events",
        "/rest/v1/event_sources",
        "/rest/v1/event_changes",
    ]
    assert calls[1][2] == "resolution=merge-duplicates,return=representation"
    assert calls[1][3][0]["event_key"] == "rss:a:1"
    assert calls[2][3][0]["source_name"] == "rss/少数派"
    assert calls[3][2] == "resolution=ignore-duplicates,return=representation"
    assert {change["field"] for change in calls[3][3]} == {"title", "url", "source_type"}


def test_supabase_store_fetch_run_and_delivery_upserts():
    calls = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append((request.url.path, request.headers.get("Prefer"), json.loads(request.content)))
        return httpx.Response(201, json=[{"ok": True}])

    store = _mock_store(handler)
    assert store.upsert_fetch_run("overseas:2026-12-23:24", status="success", items_fetched=3)["ok"]
    assert store.upsert_delivery("overseas:2026-12-23:gh-pages:zh", channel="gh-pages", date="2026-12-23", status="sent")["ok"]

    assert calls[0][0] == "/rest/v1/fetch_runs"
    assert calls[0][1] == "resolution=merge-duplicates,return=representation"
    assert calls[0][2][0]["run_key"] == "overseas:2026-12-23:24"
    assert calls[1][0] == "/rest/v1/deliveries"
    assert calls[1][2][0]["delivery_key"] == "overseas:2026-12-23:gh-pages:zh"
