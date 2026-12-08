from datetime import datetime, timezone

from src.dashboard.model import (
    HeatConfig,
    Hit,
    Term,
    accept_text,
    apply_hits,
    empty_state,
    phrase_queries,
)
from src.dashboard.collect import build_board, format_stars


def config() -> HeatConfig:
    return HeatConfig(
        timezone="Asia/Shanghai",
        reddit=("SEO",),
        lexicon=("search engine optimization",),
        denylist=("geojson", "openlayers"),
        terms=(
            Term("seo", "SEO", ("SEO", "search engine optimization"), True),
            Term("geo", "GEO", ("generative engine optimization", "generative engine"), True),
            Term("sitemap", "Sitemap", ("sitemap",), False),
        ),
    )


def test_phrase_queries_stop_at_five_ors():
    phrases = [f"phrase {index}" for index in range(7)]
    queries = phrase_queries(phrases)
    assert len(queries) == 2
    assert queries[0].count(" OR ") == 5
    assert queries[1].count(" OR ") == 0


def test_accept_text_keeps_self_scoped_and_drops_denylist_and_unscope():
    terms = config()
    seo, geo, sitemap = terms.terms
    assert accept_text("SEO change", "", "example/repo", seo, terms)
    assert not accept_text("generative engine for geojson maps", "", "openlayers/openlayers", geo, terms)
    assert not accept_text("sitemap of a city", "", "maps/maps", sitemap, terms)
    assert accept_text("sitemap for search engine optimization", "", "yoast/wordpress-seo", sitemap, terms)


def test_failed_source_keeps_existing_bins_and_duplicates_do_not_increment():
    terms = config()
    state = empty_state(terms)
    now = datetime(2026, 12, 8, 4, 5, tzinfo=timezone.utc)  # 12:05 Shanghai
    hit = Hit("github", "seo", "github:issue:1:seo", datetime(2026, 12, 8, 3, 30, tzinfo=timezone.utc))
    apply_hits(state, terms, [hit, hit], now=now, source_status={"github": "ok", "hackernews": "ok", "reddit": "ok"})
    assert state["days"][0]["terms"]["seo"]["github"][11] == 1

    apply_hits(
        state,
        terms,
        [hit],
        now=now,
        source_status={"github": "blocked", "hackernews": "error", "reddit": "ok"},
    )
    assert state["days"][0]["terms"]["seo"]["github"][11] == 1
    assert state["sources"]["github"] == "blocked"


def test_snapshot_nulls_future_hours_and_withholds_heat_without_baseline():
    terms = config()
    state = empty_state(terms)
    now = datetime(2026, 12, 8, 4, 5, tzinfo=timezone.utc)
    hit = Hit("hackernews", "seo", "hn:story:9:seo", datetime(2026, 12, 8, 2, 10, tzinfo=timezone.utc))
    apply_hits(state, terms, [hit], now=now, source_status={"github": "ok", "hackernews": "ok", "reddit": "ok"})
    keyword = state["keywords"][0]
    assert keyword["id"] == "seo"
    assert keyword["hours"][10] == 1
    assert keyword["hours"][12] == 0
    assert keyword["hours"][13] is None
    assert keyword["count"] == 0
    assert keyword["prevCount"] == 1
    assert keyword["heat"] is None
    assert state["selectedId"] == "seo"


def test_heat_uses_three_prior_same_hours():
    terms = config()
    state = empty_state(terms)
    now = datetime(2026, 12, 8, 4, 5, tzinfo=timezone.utc)
    hits = [
        Hit("reddit", "seo", "reddit:a:seo", datetime(2026, 12, 5, 3, 0, tzinfo=timezone.utc)),
        Hit("reddit", "seo", "reddit:b:seo", datetime(2026, 12, 6, 3, 0, tzinfo=timezone.utc)),
        Hit("reddit", "seo", "reddit:c:seo", datetime(2026, 12, 7, 3, 0, tzinfo=timezone.utc)),
        Hit("reddit", "seo", "reddit:d:seo", datetime(2026, 12, 8, 3, 0, tzinfo=timezone.utc)),
        Hit("reddit", "seo", "reddit:e:seo", datetime(2026, 12, 8, 3, 10, tzinfo=timezone.utc)),
    ]
    apply_hits(state, terms, hits, now=now, source_status={"github": "ok", "hackernews": "ok", "reddit": "ok"})
    keyword = next(item for item in state["keywords"] if item["id"] == "seo")
    assert keyword["count"] == 2
    assert keyword["baselineSamples"] == 3
    assert keyword["heat"] == 2.0


def test_board_keeps_previous_release_when_live_misses_a_repo():
    catalog = [
        {"owner": "Yoast", "repo": "wordpress-seo", "profile": "seo", "focus": "Yoast SEO for WordPress"},
        {"owner": "elmohq", "repo": "elmo", "profile": "aeo-geo", "focus": "AEO/GEO product releases"},
    ]
    previous = {
        "groups": [
            {
                "id": "seo",
                "title": "SEO",
                "repos": [
                    {
                        "name": "Yoast/wordpress-seo",
                        "starsLabel": "1k",
                        "release": "v1",
                        "releaseHref": "https://github.com/Yoast/wordpress-seo/releases/tag/v1",
                    }
                ],
            }
        ]
    }
    live = {
        "elmohq/elmo": {"starsLabel": "40", "release": "v0.2.0", "releaseHref": "https://github.com/elmohq/elmo/releases/tag/v0.2.0"}
    }
    board = build_board(catalog, live, previous, datetime(2026, 12, 8, tzinfo=timezone.utc))
    seo = next(group for group in board["groups"] if group["id"] == "seo")
    assert seo["repos"][0]["starsLabel"] == "1k"
    assert seo["repos"][0]["release"] == "v1"
    assert board["live"] is True


def test_format_stars():
    assert format_stars(900) == "900"
    assert format_stars(1500) == "1.5k"
    assert format_stars(12000) == "12k"
