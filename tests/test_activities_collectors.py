"""Mocked collector responses, retry/backoff, and failure isolation."""

from __future__ import annotations

import asyncio
from datetime import datetime, timedelta, timezone
import functools

import httpx

from src.activities import cli
from src.activities.collectors import (
    ClistCollector,
    DevpostCollector,
    HackerNewsCollector,
    KaggleCollector,
    RedditCollector,
    StubCollector,
)

NOW = datetime(2026, 12, 23, 12, 0, tzinfo=timezone.utc)


def async_test(fn):
    @functools.wraps(fn)
    def wrapper(*args, **kwargs):
        return asyncio.run(fn(*args, **kwargs))
    return wrapper


def client_with(handler) -> httpx.AsyncClient:
    return httpx.AsyncClient(transport=httpx.MockTransport(handler), follow_redirects=False)


@async_test
async def test_clist_normalizes_and_filters_categories(monkeypatch):
    monkeypatch.setenv("CLIST_API_KEY", "test-key")
    seen_headers = {}

    def handler(request: httpx.Request) -> httpx.Response:
        seen_headers.update(request.headers)
        return httpx.Response(200, json={"meta": {}, "objects": [
            {"id": 123, "title": "Global AI Hackathon", "href": "https://devpost.com/hackathons/ai?utm_source=clist",
             "host": "AI Org", "resource": "Devpost", "start": "2027-01-15T10:00:00Z",
             "end": "2027-01-17T10:00:00Z", "category": "hackathon", "restrictions": "18+"},
            {"id": 124, "title": "Weekly Contest", "href": "https://example.com/contest",
             "start": "2027-01-16T10:00:00Z", "category": "contest"},
        ]})

    cfg = {"name": "clist", "adapter": "clist", "tier": "aggregator", "categories": ["hackathon"], "retries": 0}
    async with client_with(handler) as client:
        result = await ClistCollector(cfg, client, now=NOW).run(NOW - timedelta(hours=24))
    assert result.status == "ok" and len(result.events) == 1
    assert seen_headers["authorization"] == "ApiKey test-key"
    ev = result.events[0]
    assert ev.canonical_id == "" and ev.native_id == "clist:123"
    assert ev.platform == "Devpost" and ev.eligibility == "18+"
    assert ev.deadline_at == datetime(2027, 1, 15, 10, 0, tzinfo=timezone.utc)
    assert "hackathon" in ev.tags


@async_test
async def test_kaggle_skips_without_credentials_and_normalizes_with_credentials(monkeypatch):
    monkeypatch.delenv("KAGGLE_USERNAME", raising=False)
    monkeypatch.delenv("KAGGLE_KEY", raising=False)
    async with client_with(lambda req: httpx.Response(200, json=[])) as client:
        skipped = await KaggleCollector({"name": "kaggle", "retries": 0}, client, now=NOW).run(NOW)
    assert skipped.status == "skipped" and "KAGGLE_USERNAME" in skipped.message

    monkeypatch.setenv("KAGGLE_USERNAME", "kaggle-user")
    monkeypatch.setenv("KAGGLE_KEY", "kaggle-secret")

    def handler(request: httpx.Request) -> httpx.Response:
        assert request.headers["authorization"].startswith("Basic ")
        return httpx.Response(200, json=[{
            "ref": "ai-prediction", "title": "AI Prediction Challenge",
            "organizerName": "Acme Corp", "deadline": "2027-02-01T23:59:00Z",
            "tags": ["Tabular"], "prize": "$25,000",
        }, {
            "ref": "old-comp", "title": "Old Competition", "deadline": "2020-01-01T00:00:00Z",
        }])

    async with client_with(handler) as client:
        result = await KaggleCollector({"name": "kaggle", "retries": 0}, client, now=NOW).run(NOW)
    assert result.status == "ok" and len(result.events) == 1
    ev = result.events[0]
    assert ev.native_id == "kaggle:ai-prediction"
    assert ev.registration_url == "https://www.kaggle.com/competitions/ai-prediction"
    assert ev.prize is not None and ev.prize.amount == 25000
    assert "kaggle" in ev.tags


DEVPOST_HTML = """
<html><body>
<article class="hackathon-tile">
  <h2><a href="/hackathons/global-ai-2026">Global AI Hackathon 2026</a></h2>
  <span class="hackathon-tile__organizer">AI Org</span>
  <span class="prize">$50,000</span>
  <span class="date">Apply by Jan 20, 2027</span>
  <span class="tag">AI</span>
</article>
</body></html>
"""


@async_test
async def test_devpost_public_json_primary():
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/robots.txt":
            return httpx.Response(200, text="User-agent: *\nDisallow: /private\n")
        assert request.url.path == "/api/hackathons"
        return httpx.Response(200, json={"hackathons": [{
            "id": 32026, "title": "Open Agentic Web Challenge", "url": "https://cognizant-agenticweb.devpost.com/",
            "organization_name": "Cognizant", "prize_amount": "$<span data-currency-value>10,000</span>",
            "submission_period_dates": "Nov 11, 2026 - Jan 11, 2027",
            "themes": [{"id": 6, "name": "Machine Learning/AI"}],
            "displayed_location": {"icon": "globe", "location": "Online"},
            "invite_only": False,
        }]})

    cfg = {"name": "devpost", "adapter": "devpost", "tier": "official", "respect_robots": True,
           "max_pages": 1, "retries": 0}
    async with client_with(handler) as client:
        result = await DevpostCollector(cfg, client, now=NOW).run(NOW)
    assert result.status == "ok" and len(result.events) == 1
    ev = result.events[0]
    assert ev.native_id == "devpost:32026"
    assert ev.organizer == "Cognizant" and ev.prize.amount == 10000
    assert ev.deadline_at == datetime(2027, 1, 11, 0, 0, tzinfo=timezone.utc)
    assert ev.format == "online" and ev.location == "Online"
    assert "machine learning/ai" in ev.tags


@async_test
async def test_devpost_html_fallback_and_robots():
    cfg = {"name": "devpost", "adapter": "devpost", "tier": "official", "respect_robots": True,
           "max_pages": 1, "retries": 0}

    def blocked_handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/robots.txt":
            return httpx.Response(200, text="User-agent: *\nDisallow: /api/hackathons\n")
        return httpx.Response(200, json={"hackathons": []})

    async with client_with(blocked_handler) as client:
        blocked = await DevpostCollector(cfg, client, now=NOW).run(NOW)
    assert blocked.status == "skipped" and "robots.txt" in blocked.message

    def fallback_handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/robots.txt":
            return httpx.Response(200, text="User-agent: *\nDisallow: /private\n")
        if request.url.path == "/api/hackathons":
            return httpx.Response(403, text="blocked")
        return httpx.Response(200, text=DEVPOST_HTML, headers={"Content-Type": "text/html"})

    async with client_with(fallback_handler) as client:
        ok = await DevpostCollector(cfg, client, now=NOW).run(NOW)
    assert ok.status == "ok" and len(ok.events) == 1
    ev = ok.events[0]
    assert ev.native_id == "devpost:global-ai-2026"
    assert ev.organizer == "AI Org" and ev.prize.amount == 50000
    assert ev.deadline_at == datetime(2027, 1, 20, 0, 0, tzinfo=timezone.utc)
    assert ev.tags == ["ai", "devpost", "hackathon"]


@async_test
async def test_hackernews_keyword_filter():
    def handler(request: httpx.Request) -> httpx.Response:
        params = request.url.params
        assert params["tags"] == "story"
        assert "created_at_i>=" in params["numericFilters"]
        return httpx.Response(200, json={"hits": [
            {"objectID": "42", "title": "Show HN: Global AI Hackathon", "url": "https://devpost.com/hackathons/ai",
             "author": "alice", "created_at": "2026-12-23T10:00:00Z"},
            {"objectID": "43", "title": "Why cats sleep", "url": "https://example.com/cats",
             "author": "bob", "created_at": "2026-12-23T10:00:00Z"},
        ]})

    cfg = {"name": "hackernews", "adapter": "hackernews", "tier": "community",
           "keywords": ["hackathon"], "hits_per_page": 50, "max_pages": 1, "retries": 0}
    async with client_with(handler) as client:
        result = await HackerNewsCollector(cfg, client, now=NOW).run(NOW - timedelta(hours=24))
    assert result.status == "ok" and len(result.events) == 1
    assert result.events[0].native_id == "hn:42"
    assert "signal" in result.events[0].tags


@async_test
async def test_reddit_json_to_rss_to_pullpush_fallback():
    calls = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(request.url.path)
        if request.url.host == "www.reddit.com" and request.url.path.endswith(".json"):
            return httpx.Response(403, text="blocked")
        if request.url.host == "www.reddit.com" and request.url.path.endswith(".rss"):
            return httpx.Response(429, text="rate limited")
        if request.url.host == "api.pullpush.io":
            return httpx.Response(200, json={"data": [
                {"id": "abc123", "title": "AI Hackathon with $10k prize", "selftext": "Join us",
                 "created_utc": NOW.timestamp(), "url": "https://devpost.com/hackathons/ai"},
                {"id": "abc124", "title": "Lunch recipes", "created_utc": NOW.timestamp()},
            ]})
        return httpx.Response(404)

    cfg = {"name": "reddit", "adapter": "reddit", "tier": "community",
           "subreddits": ["hackathon"], "keywords": ["hackathon"], "limit": 10, "retries": 0}
    async with client_with(handler) as client:
        result = await RedditCollector(cfg, client, now=NOW).run(NOW - timedelta(hours=24))
    assert result.status == "ok" and len(result.events) == 1
    assert result.events[0].native_id == "reddit:abc123"
    assert any("/reddit/search/submission" in path for path in calls)


@async_test
async def test_retry_after_and_failure_isolation(monkeypatch):
    sleeps = []
    async def fake_sleep(seconds):
        sleeps.append(seconds)
    monkeypatch.setattr("src.activities.base.asyncio.sleep", fake_sleep)

    attempts = {"count": 0}

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.host == "clist.by":
            attempts["count"] += 1
            if attempts["count"] == 1:
                return httpx.Response(429, headers={"Retry-After": "2"})
            return httpx.Response(200, json={"objects": [
                {"id": 1, "title": "Fixed Jam", "href": "https://devpost.com/hackathons/fixed",
                 "start": "2027-01-01T00:00:00Z", "category": "hackathon"},
            ]})
        return httpx.Response(500, text="boom")

    cfg_clist = {"name": "clist", "adapter": "clist", "tier": "aggregator",
                 "categories": ["hackathon"], "retries": 1, "backoff": 0.1}
    cfg_hn = {"name": "hackernews", "adapter": "hackernews", "tier": "community",
              "keywords": ["hackathon"], "retries": 0}
    async with client_with(handler) as client:
        good = await ClistCollector(cfg_clist, client, now=NOW).run(NOW - timedelta(hours=24))
        bad = await HackerNewsCollector(cfg_hn, client, now=NOW).run(NOW - timedelta(hours=24))
    assert good.status == "ok" and len(good.events) == 1
    assert bad.status == "error" and "500" in bad.message
    assert sleeps == [2.0]


@async_test
async def test_full_run_once_baseline_then_incremental_with_failure_isolation(tmp_path, monkeypatch):
    monkeypatch.delenv("KAGGLE_USERNAME", raising=False)
    monkeypatch.delenv("KAGGLE_KEY", raising=False)
    monkeypatch.delenv("CLIST_API_KEY", raising=False)

    def handler(request: httpx.Request) -> httpx.Response:
        host = request.url.host
        if host == "clist.by":
            return httpx.Response(200, json={"objects": [
                {"id": 77, "title": "Global AI Hackathon 2026",
                 "href": "https://devpost.com/hackathons/global-ai-2026?utm_source=clist",
                 "start": "2027-01-20T12:00:00Z", "category": "hackathon"},
            ]})
        if host == "devpost.com" and request.url.path == "/robots.txt":
            return httpx.Response(200, text="User-agent: *\nAllow: /\n")
        if host == "devpost.com":
            return httpx.Response(200, text=DEVPOST_HTML, headers={"Content-Type": "text/html"})
        if host == "hn.algolia.com":
            return httpx.Response(503, text="unavailable")
        if host == "www.kaggle.com":
            return httpx.Response(401, text="unauthorized")
        if host == "www.reddit.com":
            return httpx.Response(403, text="blocked")
        return httpx.Response(404)

    real_client = httpx.AsyncClient
    monkeypatch.setattr(
        cli.httpx, "AsyncClient",
        lambda *args, **kwargs: real_client(transport=httpx.MockTransport(handler), follow_redirects=False),
    )
    config = cli.load_config(cli.DEFAULT_CONFIG)
    # Keep retries short in mocked runs.
    for spec in config["sources"]:
        spec["retries"] = 0
    config["collection"]["expand_short_links"] = False

    baseline = await cli.run_once(config, tmp_path, now=NOW, label="[国外]", baseline=True)
    assert baseline.items == [] and baseline.events_seen >= 1
    # Devpost "Global AI Hackathon 2026" and clist "Global AI Hackathon 2026" should dedup.
    assert len({e.canonical_id for e in baseline.items}) == 0
    status = baseline.source_status
    assert status["hackernews"].startswith("error")
    assert status["kaggle"].startswith("skipped")
    assert status["devpost"].startswith("ok")
    assert status["clist"].startswith("ok")

    latest = (tmp_path / "activities" / "latest.md").read_text(encoding="utf-8")
    assert "[国外]" in latest and "基线状态已记录" in latest

    incremental = await cli.run_once(config, tmp_path, now=NOW, label="[国外]", baseline=False)
    assert incremental.items == []  # no changes since baseline


def test_stub_collector_never_fabricates_data():
    import asyncio

    async def check():
        async with client_with(lambda req: httpx.Response(200, json=[])) as client:
            result = await StubCollector(
                {"name": "dorahacks_cn", "adapter": "dorahacks_cn", "note": "needs endpoint"}, client, now=NOW
            ).run(NOW)
        assert result.status == "skipped" and result.events == []
        assert "needs endpoint" in result.message

    asyncio.run(check())
