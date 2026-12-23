"""Tests for optional AI switch (pure-collection mode)."""

from __future__ import annotations

import asyncio
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import AsyncMock, PropertyMock, patch

import pytest
from pydantic import ValidationError

from src.models import Config, ContentItem, SourceType
from src.orchestrator import HorizonOrchestrator
from src.storage.manager import StorageManager


ROOT = Path(__file__).resolve().parents[1]


def _make_item(
    title: str,
    category: str,
    profile: str,
    hours_ago: int,
    *,
    feed_name: str = "测试源",
) -> ContentItem:
    return ContentItem(
        id=f"rss:{category}:{title}",
        source_type=SourceType.RSS,
        title=title,
        url=f"https://example.com/{abs(hash(title))}",
        content=f"Full text of {title}",
        published_at=datetime.now(timezone.utc) - timedelta(hours=hours_ago),
        profile=profile,
        metadata={"category": category, "feed_name": feed_name},
    )


def _domestic_orchestrator(tmp_path: Path) -> tuple[StorageManager, Config, HorizonOrchestrator]:
    source = ROOT / "data/domestic/config.json"
    data_dir = tmp_path / "domestic"
    data_dir.mkdir(parents=True, exist_ok=True)
    (data_dir / "config.json").write_text(source.read_text(encoding="utf-8"), encoding="utf-8")
    storage = StorageManager(data_dir=str(data_dir))
    config = storage.load_config()
    config.processing.profiles_dir = str(ROOT / "profiles")
    config.digest.category_groups["domestic-ai"].limit = 2
    config.digest.category_groups["domestic-tech"].limit = 1
    config.digest.default_group_limit = 1
    return storage, config, HorizonOrchestrator(config, storage)


def test_ai_config_disabled_without_provider_model_or_key():
    config = Config.model_validate({"ai": {"enabled": False, "languages": ["zh"]}, "sources": {}})
    assert config.ai.enabled is False
    assert config.ai.provider is None
    assert config.ai.model == ""
    assert config.ai.api_key_env == ""
    assert config.ai.languages == ["zh"]

    # Default remains enabled with the same required fields as before.
    default_ai = Config.model_validate(
        {"ai": {"provider": "openai", "model": "gpt-4", "api_key_env": "OPENAI_API_KEY"}, "sources": {}}
    ).ai
    assert default_ai.enabled is True
    with pytest.raises(ValidationError, match="ai.provider is required"):
        Config.model_validate({"ai": {}, "sources": {}})
    with pytest.raises(ValidationError, match="ai.provider is required"):
        Config.model_validate({"ai": {"enabled": True}, "sources": {}})
    with pytest.raises(ValidationError, match="ai.model is required"):
        Config.model_validate({"ai": {"enabled": True, "provider": "openai"}, "sources": {}})
    with pytest.raises(ValidationError, match="ai.api_key_env is required"):
        Config.model_validate(
            {"ai": {"enabled": True, "provider": "openai", "model": "gpt-4"}, "sources": {}}
        )


def test_pure_collection_run_generates_digest_without_ai(tmp_path, monkeypatch):
    storage, config, orchestrator = _domestic_orchestrator(tmp_path)
    monkeypatch.chdir(tmp_path)

    items = [
        _make_item("AI 新闻一", "domestic-ai", "tech-news", 1),
        _make_item("AI 新闻二", "domestic-ai", "tech-news", 2),
        _make_item("AI 新闻三", "domestic-ai", "tech-news", 3),
        _make_item("科技新闻一", "domestic-tech", "tech-blog", 4),
        _make_item("科技新闻二", "domestic-tech", "tech-blog", 5),
        _make_item("其他新闻", "unlisted", "tech-blog", 6),
    ]
    orchestrator.fetch_all_sources = AsyncMock(return_value=items)

    with patch(
        "src.orchestrator.create_ai_client",
        side_effect=AssertionError("AI client must not be constructed"),
    ) as mock_create, patch.object(
        HorizonOrchestrator,
        "ai_client",
        new_callable=PropertyMock,
        side_effect=AssertionError("ai_client must not be accessed"),
    ) as mock_client:
        asyncio.run(orchestrator.run(force_hours=24))

    mock_create.assert_not_called()
    mock_client.assert_not_called()

    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    summary_path = storage.summaries_dir / f"horizon-{today}-zh.md"
    assert summary_path.exists()
    summary = summary_path.read_text(encoding="utf-8")
    assert summary.startswith(f"# [国内] Horizon 每日速递 - {today}")
    assert "AI 新闻一" in summary
    assert "AI 新闻二" in summary
    assert "AI 新闻三" not in summary  # quota 2, newest first
    assert "科技新闻一" in summary
    assert "科技新闻二" not in summary  # quota 1
    assert "其他新闻" in summary  # default_group_limit 1
    assert "⭐️ ?/10" not in summary  # no AI scoring
    assert "科技新闻" in summary and "科技博客" in summary  # grouped by profile

    post_path = tmp_path / "docs/_posts" / f"{today}-domestic-summary-zh.md"
    assert post_path.exists()
    post = post_path.read_text(encoding="utf-8")
    assert post.startswith("---\n")
    assert '"[国内] Horizon Summary:' in post
    assert "lang: zh" in post


def test_ai_stage_methods_noop_when_disabled(tmp_path):
    _, _, orchestrator = _domestic_orchestrator(tmp_path)
    items = [_make_item("AI 新闻一", "domestic-ai", "tech-news", 1)]

    with patch.object(
        HorizonOrchestrator,
        "ai_client",
        new_callable=PropertyMock,
        side_effect=AssertionError("ai_client must not be accessed"),
    ):
        assert asyncio.run(orchestrator.analyze_items(items)) == items
        assert asyncio.run(orchestrator.merge_topic_duplicates(items)) == items
        enrichment = asyncio.run(orchestrator.enrich_items(items))
        assert enrichment.succeeded_count == 0
        assert enrichment.failures == {}
        assert asyncio.run(orchestrator.select_digest_items(items)).items == items

    with pytest.raises(RuntimeError, match="AI is disabled"):
        _ = orchestrator.ai_client
