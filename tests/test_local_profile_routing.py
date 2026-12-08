"""Local smoke test: verify the GitHub Actions config routes items into
separate AEO / GEO and SEO digest sections without calling any AI provider.
"""

import asyncio
import json
from datetime import datetime, timezone
from pathlib import Path

from src.ai.summarizer import DailySummarizer
from src.models import (
    ClassificationResult,
    Config,
    ContentItem,
    ProcessingResult,
    SourceType,
)
from src.processing.profiles import ProfileRegistry

ROOT = Path(__file__).resolve().parents[1]
CONFIG_PATH = ROOT / "data" / "config.github.json"


def _route_set(route):
    if route is None:
        return set()
    if isinstance(route, str):
        return {route}
    return set(route)


def _load_config():
    raw = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
    config = Config.model_validate(raw)
    profiles = ProfileRegistry.load(
        ROOT / "profiles",
        config.processing.default_profile,
        base_dir=ROOT,
    )
    profiles.validate_source_references(raw["sources"])
    profiles.validate_digest_references(config.digest)
    return config, profiles


def _item(profile_id: str, item_id: str) -> ContentItem:
    return ContentItem(
        id=item_id,
        source_type=SourceType.RSS,
        title=f"{profile_id} item",
        url="https://example.com/item",
        published_at=datetime(2026, 12, 6, tzinfo=timezone.utc),
        processing=ProcessingResult(
            classification=ClassificationResult(
                profile=profile_id,
                method="source_override",
            )
        ),
    )


def test_github_catalog_matches_enabled_sources():
    config, _ = _load_config()
    catalog = json.loads((ROOT / "data" / "github-catalog.json").read_text(encoding="utf-8"))
    configured = {
        (source.owner, source.repo, source.profile)
        for source in config.sources.github
        if source.enabled
    }
    cataloged = {
        (source["owner"], source["repo"], source["profile"])
        for source in catalog["sources"]
    }
    assert configured == cataloged
    assert {source["profile"] for source in catalog["sources"]} <= {"aeo-geo", "seo"}


def test_all_enabled_sources_use_focused_profiles():
    config, _ = _load_config()
    focused = {"aeo-geo", "seo"}
    enabled_sources = [
        source
        for source in [*config.sources.github, *config.sources.rss]
        if source.enabled
    ]
    assert enabled_sources
    assert {source.profile for source in enabled_sources} == focused
    assert config.processing.default_profile == "aeo-geo"

    assert config.sources.hackernews.enabled
    assert _route_set(config.sources.hackernews.profile) <= focused
    assert config.sources.reddit.enabled
    assert all(
        _route_set(subreddit.profile) <= focused
        for subreddit in config.sources.reddit.subreddits
        if subreddit.enabled
    )
    assert not config.sources.telegram.enabled


def test_summary_has_separate_headings_without_ai():
    config, profiles = _load_config()
    summarizer = DailySummarizer(
        profile_names=profiles.names,
        profile_order=config.digest.profile_order,
    )
    markdown = asyncio.run(
        summarizer.generate_summary(
            [_item("seo", "rss:seo:1"), _item("aeo-geo", "rss:aeo:1")],
            date="2026-12-06",
            total_fetched=2,
            language="zh",
        )
    )

    assert "## AEO / GEO" in markdown
    assert "## SEO" in markdown
    assert "## 科技新闻" not in markdown
