import asyncio
from datetime import datetime, timezone

import httpx

from src.models import HackerNewsConfig
from src.scrapers.hackernews import HackerNewsScraper

SINCE = datetime(2026, 12, 1, tzinfo=timezone.utc)


def test_title_queries_keep_one_recent_story_and_skip_the_front_page():
    def handle(request):
        if "topstories.json" in request.url.path:
            raise AssertionError(request.url)
        if request.url.host == "hn.algolia.com":
            assert request.url.params["restrictSearchableAttributes"] == "title"
            hits = [{"objectID": "9"}, {"objectID": "8"}] if "SEO" in request.url.params["query"] else [{"objectID": "9"}]
            return httpx.Response(200, json={"hits": hits})
        if request.url.path.endswith("/9.json"):
            return httpx.Response(200, json={
                "id": 9,
                "title": "How AEO ranks in AI search",
                "type": "story",
                "score": 2,
                "time": int(datetime(2026, 12, 2, tzinfo=timezone.utc).timestamp()),
                "url": "https://example.com/aeo",
            })
        if request.url.path.endswith("/8.json"):
            return httpx.Response(200, json={
                "id": 8,
                "title": "Old SEO note",
                "type": "story",
                "score": 0,
                "time": int(datetime(2026, 11, 1, tzinfo=timezone.utc).timestamp()),
            })
        raise AssertionError(request.url)

    async def fetch():
        async with httpx.AsyncClient(transport=httpx.MockTransport(handle)) as client:
            scraper = HackerNewsScraper(
                HackerNewsConfig(min_score=1, queries=["SEO", "AEO"]),
                client,
            )
            return await scraper.fetch(SINCE)

    result = asyncio.run(fetch())
    assert result.failures == {}
    assert [item.id for item in result.items] == ["hackernews:story:9"]
