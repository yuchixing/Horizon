"""URL normalization, canonical dedup, and unified schema tests."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

from src.activities.model import (
    Canonicalizer,
    Event,
    SourceRecord,
    content_hash,
    derive_status,
    normalize_url,
    parse_dt,
    parse_prize,
    reminder_tier,
    same_event_fuzzy,
    sanitize_raw,
    token_jaccard,
)

NOW = datetime(2026, 12, 23, 12, 0, tzinfo=timezone.utc)


def make_event(
    title: str,
    url: str,
    *,
    native_id: str | None = None,
    platform: str = "devpost",
    organizer: str | None = "Devpost",
    tier: str = "official",
    deadline_at: datetime | None = None,
    start_at: datetime | None = None,
    source: str | None = None,
    tags: list[str] | None = None,
    prize: str | None = None,
) -> Event:
    ev = Event(
        title=title,
        organizer=organizer,
        platform=platform,
        registration_url=url,
        deadline_at=deadline_at,
        start_at=start_at,
        prize=parse_prize(prize) if prize else None,
        tags=tags or ["hackathon"],
        sources=[
            SourceRecord(
                source=source or platform,
                native_id=native_id,
                url=url,
                seen_at=NOW,
                tier=tier,
            )
        ],
    )
    ev.native_id = native_id
    return ev


def test_normalize_url_strips_noise_and_sorts_query():
    raw = "HTTPS://DevPost.COM:443/hackathons/ai-2026/?utm_source=mail&b=2&fbclid=xyz&a=1#top"
    assert normalize_url(raw) == "https://devpost.com/hackathons/ai-2026?a=1&b=2"


def test_normalize_url_strips_default_http_port_and_tracking_params():
    assert normalize_url("http://Example.com:80/event/?ref=hn&mc_cid=abc&x=1") == "http://example.com/event?x=1"
    assert normalize_url("not a url") is None
    assert normalize_url(None) is None


def test_normalize_url_with_expand_callback():
    assert normalize_url("https://bit.ly/abc", expand=lambda u: "https://devpost.com/hackathons/ai?utm_source=x") == (
        "https://devpost.com/hackathons/ai"
    )


def test_parse_prize_and_dt():
    prize = parse_prize("US$12,500")
    assert prize is not None and prize.amount == 12500.0 and prize.currency == "USD"
    assert parse_prize("no cash prize").raw == "no cash prize"
    assert parse_dt("2026-12-30T10:00:00Z") == datetime(2026, 12, 30, 10, 0, tzinfo=timezone.utc)
    assert parse_dt(1798000000) is not None


def test_sanitize_raw_redacts_credentials():
    sanitized = sanitize_raw({"title": "AI Jam", "api_key": "secret", "nested": {"Authorization": "Bearer x"}})
    assert sanitized == {"title": "AI Jam", "nested": {}}


def test_multi_source_merge_prefers_official_and_unions_sources():
    deadline = NOW + timedelta(days=20)
    official = make_event(
        "Global AI Hackathon 2026", "https://devpost.com/hackathons/global-ai",
        native_id="devpost:12345", platform="devpost", organizer="Devpost / AI Org",
        tier="official", deadline_at=deadline, prize="$10,000", tags=["ai", "hackathon"],
    )
    aggregator = make_event(
        "Global AI Hackathon 2026", "https://clist.by/contest/9981",
        native_id="clist:9981", platform="clist", organizer="AI Org",
        tier="aggregator", deadline_at=deadline, source="clist",
    )
    community = make_event(
        "Show HN: Global AI Hackathon 2026", "https://news.ycombinator.com/item?id=42",
        native_id="hn:42", platform="hackernews", organizer="someone",
        tier="community", deadline_at=deadline, source="hackernews",
    )
    merged = Canonicalizer().canonicalize([community, aggregator, official], now=NOW)
    assert len(merged) == 1
    event = merged[0]
    assert event.canonical_id == "devpost:12345"
    assert len(event.sources) == 3
    assert event.prize is not None and event.prize.amount == 10000
    assert event.tags == ["ai", "hackathon"]
    assert event.status == "open"
    assert event.content_hash == content_hash(event)


def test_fuzzy_match_merges_slightly_different_titles_same_organizer_and_date():
    start = NOW + timedelta(days=10)
    a = make_event(
        "Winter Hackathon 2026", "https://devpost.com/hackathons/winter-2026",
        native_id="devpost:1", organizer="Major League Hacking", start_at=start,
    )
    b = make_event(
        "Winter Hackathon 2026!", "https://clist.by/c/55",
        native_id="clist:55", platform="clist", organizer="Major League Hacking",
        tier="aggregator", start_at=start, source="clist",
    )
    assert same_event_fuzzy(a, b)
    assert len(Canonicalizer().canonicalize([a, b], now=NOW)) == 1


def test_no_false_merge_of_different_tracks_or_sessions():
    start = NOW + timedelta(days=10)
    track_a = make_event(
        "AI Hackathon 2026 - Track A", "https://devpost.com/hackathons/ai-2026-track-a",
        native_id="devpost:101", start_at=start,
    )
    track_b = make_event(
        "AI Hackathon 2026 - Track B", "https://devpost.com/hackathons/ai-2026-track-b",
        native_id="devpost:102", start_at=start,
    )
    day_one = make_event(
        "AI Hackathon 2026 Day 1", "https://devpost.com/hackathons/ai-2026-day-1",
        native_id="devpost:103", start_at=start,
    )
    day_two = make_event(
        "AI Hackathon 2026 Day 2", "https://devpost.com/hackathons/ai-2026-day-2",
        native_id="devpost:104", start_at=start + timedelta(days=1),
    )
    assert not same_event_fuzzy(track_a, track_b)
    assert not same_event_fuzzy(day_one, day_two)
    result = Canonicalizer().canonicalize([track_a, track_b, day_one, day_two], now=NOW)
    assert len(result) == 4


def test_alias_table_forces_canonical_id():
    event = make_event("Some Alias", "https://clist.by/c/1", native_id="clist:1", platform="clist")
    canonical = Canonicalizer({"clist:1": "devpost:777"}).canonicalize([event], now=NOW)
    assert canonical[0].canonical_id == "devpost:777"


def test_derive_status_and_reminder_tiers():
    soon = make_event("T-24h Jam", "https://devpost.com/hackathons/t24", deadline_at=NOW + timedelta(hours=20))
    assert derive_status(soon, NOW) == "closing_soon"
    assert reminder_tier(soon, NOW) == 24
    ended = make_event("Old Jam", "https://devpost.com/hackathons/old", deadline_at=NOW - timedelta(hours=1))
    assert derive_status(ended, NOW) == "ended"
    assert reminder_tier(ended, NOW) is None
    cancelled = make_event("Cancelled Jam", "https://devpost.com/hackathons/cancel")
    cancelled.status = "cancelled"
    assert derive_status(cancelled, NOW) == "cancelled"
    assert token_jaccard("AI Hackathon 2026", "AI Hackathon 2026!") > 0.8
