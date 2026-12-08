"""Fetch GitHub, Hacker News, and Reddit, then write the dashboard files."""

from __future__ import annotations

import asyncio
import json
import os
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

import httpx

from .._file_utils import _atomic_write_text
from .model import (
    HeatConfig,
    Hit,
    accept_text,
    apply_hits,
    load_heat_config,
    load_state,
    phrase_queries,
    zulu,
)

GITHUB_GRAPHQL = "https://api.github.com/graphql"
GITHUB_SEARCH = "https://api.github.com/search/issues"
HN_SEARCH = "https://hn.algolia.com/api/v1/search_by_date"
PULLPUSH_SEARCH = "https://api.pullpush.io/reddit/search/submission/"
REDDIT_UA = (
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
    "AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/135.0.0.0 Safari/537.36"
)
GROUP_ORDER = ("aeo-geo", "seo")
GROUP_TITLES = {"aeo-geo": "AEO / GEO", "seo": "SEO"}
WINDOW = timedelta(hours=3)
MAX_PAGES = 4
SEARCH_ATTEMPTS = 2
RETRY_STATUSES = {429, 500, 502, 503, 504}


def dumps(payload: dict[str, Any]) -> str:
    return json.dumps(payload, ensure_ascii=False, indent=2) + "\n"


def write_json(path: Path, payload: dict[str, Any]) -> None:
    _atomic_write_text(path, dumps(payload))


def github_headers(token: str | None) -> dict[str, str]:
    headers = {
        "Accept": "application/vnd.github+json",
        "User-Agent": "Horizon-Dashboard",
        "X-GitHub-Api-Version": "2022-11-28",
    }
    if token:
        headers["Authorization"] = f"Bearer {token}"
    return headers


def format_stars(count: int) -> str:
    if count >= 10_000:
        return f"{round(count / 1000)}k"
    if count >= 1000:
        rendered = f"{count / 1000:.1f}"
        if rendered.endswith(".0"):
            rendered = rendered[:-2]
        return f"{rendered}k"
    return str(count)


def load_catalog(path: Path) -> list[dict[str, str]]:
    raw = json.loads(path.read_text(encoding="utf-8"))
    sources = raw.get("sources") if isinstance(raw, dict) else None
    if not isinstance(sources, list):
        return []
    parsed: list[dict[str, str]] = []
    for item in sources:
        if not isinstance(item, dict):
            continue
        owner, repo, profile, focus = (item.get("owner"), item.get("repo"), item.get("profile"), item.get("focus"))
        if not all(isinstance(value, str) and value for value in (owner, repo, profile, focus)):
            continue
        if profile not in GROUP_TITLES:
            continue
        parsed.append({"owner": owner, "repo": repo, "profile": profile, "focus": focus})
    return parsed


def load_board(path: Path) -> dict[str, Any] | None:
    if not path.exists():
        return None
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None
    return raw if isinstance(raw, dict) else None


def _previous_repo(board: dict[str, Any] | None, name: str) -> dict[str, Any] | None:
    if not board:
        return None
    for group in board.get("groups") or []:
        if not isinstance(group, dict):
            continue
        for repo in group.get("repos") or []:
            if isinstance(repo, dict) and repo.get("name") == name:
                return repo
    return None


def build_board(
    catalog: list[dict[str, str]],
    live: dict[str, dict[str, Any]] | None,
    previous: dict[str, Any] | None,
    now: datetime,
) -> dict[str, Any]:
    groups = []
    for profile in GROUP_ORDER:
        repos = []
        for source in catalog:
            if source["profile"] != profile:
                continue
            name = f"{source['owner']}/{source['repo']}"
            prior = _previous_repo(previous, name) or {}
            facts = (live or {}).get(name.lower())
            if facts:
                stars = facts.get("starsLabel") or "—"
                release = facts.get("release")
                release_href = facts.get("releaseHref")
            else:
                stars = prior.get("starsLabel") or "—"
                release = prior.get("release")
                release_href = prior.get("releaseHref")
            repos.append(
                {
                    "name": name,
                    "href": f"https://github.com/{name}",
                    "focus": source["focus"],
                    "starsLabel": stars,
                    "release": release,
                    "releaseHref": release_href,
                }
            )
        if repos:
            groups.append({"id": profile, "title": GROUP_TITLES[profile], "repos": repos})
    return {
        "version": 1,
        "updatedAt": now.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "live": live is not None,
        "groups": groups,
    }


def _gql_string(value: str) -> str:
    return '"' + value.replace("\\", "\\\\").replace('"', '\\"') + '"'


async def _fetch_board_rest(
    client: httpx.AsyncClient,
    catalog: list[dict[str, str]],
    token: str | None,
) -> dict[str, dict[str, Any]] | None:
    headers = github_headers(token)
    live: dict[str, dict[str, Any]] = {}

    async def one(source: dict[str, str]) -> None:
        name = f"{source['owner']}/{source['repo']}"
        repo_response = await client.get(f"https://api.github.com/repos/{name}", headers=headers)
        if repo_response.status_code != 200:
            return
        repo_body = repo_response.json()
        if not isinstance(repo_body.get("stargazers_count"), int):
            return
        release_response = await client.get(
            f"https://api.github.com/repos/{name}/releases",
            headers=headers,
            params={"per_page": 5},
        )
        release = None
        if release_response.status_code == 200 and isinstance(release_response.json(), list):
            published = [
                item for item in release_response.json()
                if isinstance(item, dict) and item.get("tag_name") and item.get("published_at") and not item.get("draft")
            ]
            release = next((item for item in published if not item.get("prerelease")), None)
            if release is None and published:
                release = published[0]
        live[name.lower()] = {
            "starsLabel": format_stars(repo_body["stargazers_count"]),
            "release": release.get("tag_name") if release else None,
            "releaseHref": release.get("html_url") if release else None,
        }

    await asyncio.gather(*(one(source) for source in catalog))
    return live or None


async def fetch_github_board(
    client: httpx.AsyncClient,
    catalog: list[dict[str, str]],
    token: str | None,
) -> dict[str, dict[str, Any]] | None:
    if not catalog:
        return {}
    fields = []
    for index, source in enumerate(catalog):
        fields.append(
            f"r{index}: repository(owner: {_gql_string(source['owner'])}, name: {_gql_string(source['repo'])}) "
            "{ stargazerCount url releases(first: 5, orderBy: {field: CREATED_AT, direction: DESC}) "
            "{ nodes { tagName url isDraft isPrerelease } } }"
        )
    response = await client.post(
        GITHUB_GRAPHQL,
        headers={**github_headers(token), "Content-Type": "application/json"},
        json={"query": "query { " + " ".join(fields) + " }"},
    )
    live: dict[str, dict[str, Any]] = {}
    if response.status_code == 200:
        payload = response.json()
        data = payload.get("data") if isinstance(payload, dict) else None
        if isinstance(data, dict):
            for index, source in enumerate(catalog):
                node = data.get(f"r{index}")
                if not isinstance(node, dict) or not isinstance(node.get("stargazerCount"), int):
                    continue
                nodes = ((node.get("releases") or {}).get("nodes") or [])
                published = [
                    item for item in nodes
                    if isinstance(item, dict) and item.get("tagName") and not item.get("isDraft")
                ]
                release = next((item for item in published if not item.get("isPrerelease")), None)
                if release is None and published:
                    release = published[0]
                name = f"{source['owner']}/{source['repo']}".lower()
                live[name] = {
                    "starsLabel": format_stars(node["stargazerCount"]),
                    "release": release.get("tagName") if release else None,
                    "releaseHref": release.get("url") if release else None,
                }
    if live:
        return live
    return await _fetch_board_rest(client, catalog, token)


def _status_from_response(response: httpx.Response) -> str | None:
    if response.status_code in {403, 429}:
        return "blocked"
    if response.status_code != 200:
        return "error"
    return None


async def _get_retry(
    client: httpx.AsyncClient,
    url: str,
    *,
    headers: dict[str, str] | None = None,
    params: dict[str, Any] | None = None,
    attempts: int = SEARCH_ATTEMPTS,
) -> httpx.Response:
    """Retry transient HTTP failures with a short backoff."""
    for attempt in range(attempts):
        response = await client.get(url, headers=headers, params=params)
        if response.status_code not in RETRY_STATUSES or attempt + 1 == attempts:
            return response
        await asyncio.sleep(0.5 * (attempt + 1))
    raise RuntimeError("unreachable retry loop")


async def fetch_github_hits(
    client: httpx.AsyncClient,
    config: HeatConfig,
    token: str | None,
    now: datetime,
) -> tuple[str, list[Hit]]:
    start, end = now - WINDOW, now
    created = f"created:{zulu(start)}..{zulu(end)}"
    hits: list[Hit] = []
    incomplete = False
    try:
        for term in config.terms:
            for phrase_query in phrase_queries(term.phrases):
                fetched = 0
                for page in range(1, MAX_PAGES + 1):
                    params: dict[str, Any] = {
                        "q": f"{phrase_query} in:title {created}",
                        "sort": "created",
                        "order": "desc",
                        "per_page": 100,
                        "page": page,
                    }
                    payload: dict[str, Any] | None = None
                    for attempt in range(SEARCH_ATTEMPTS):
                        response = await _get_retry(
                            client, GITHUB_SEARCH, headers=github_headers(token), params=params
                        )
                        failed = _status_from_response(response)
                        if failed:
                            return failed, []
                        payload = response.json()
                        if not payload.get("incomplete_results"):
                            break
                        if attempt + 1 < SEARCH_ATTEMPTS:
                            await asyncio.sleep(0.5 * (attempt + 1))
                    assert payload is not None
                    if payload.get("incomplete_results"):
                        incomplete = True
                    items = payload.get("items") or []
                    for item in items:
                        title = item.get("title") or ""
                        body = item.get("body") or ""
                        repo_url = item.get("repository_url") or ""
                        repo = repo_url.removeprefix("https://api.github.com/repos/")
                        if not accept_text(title, body, repo, term, config):
                            continue
                        created_at = item.get("created_at")
                        node_id = item.get("node_id")
                        if not created_at or not node_id:
                            continue
                        hits.append(
                            Hit("github", term.id, f"github:issue:{node_id}:{term.id}", _parse(created_at))
                        )
                    fetched += len(items)
                    total = payload.get("total_count")
                    if len(items) < 100:
                        break
                    if page == MAX_PAGES and isinstance(total, int) and total > fetched:
                        incomplete = True
    except httpx.HTTPError:
        return "error", []
    return ("incomplete" if incomplete else "ok"), hits


async def fetch_hackernews_hits(
    client: httpx.AsyncClient,
    config: HeatConfig,
    now: datetime,
) -> tuple[str, list[Hit]]:
    start = int((now - WINDOW).timestamp())
    end = int(now.timestamp())
    hits: list[Hit] = []
    try:
        for term in config.terms:
            for phrase in term.phrases:
                response = await client.get(
                    HN_SEARCH,
                    params={
                        "query": phrase,
                        "tags": "story",
                        "numericFilters": f"created_at_i>={start},created_at_i<{end}",
                        "hitsPerPage": 100,
                    },
                    headers={"User-Agent": "Horizon-Dashboard"},
                )
                failed = _status_from_response(response)
                if failed:
                    return failed, []
                for item in response.json().get("hits") or []:
                    title = item.get("title") or ""
                    story = item.get("story_text") or ""
                    if not accept_text(title, story, "", term, config):
                        continue
                    object_id = item.get("objectID")
                    created_at = item.get("created_at")
                    if not object_id or not created_at:
                        continue
                    hits.append(Hit("hackernews", term.id, f"hn:story:{object_id}:{term.id}", _parse(created_at)))
    except httpx.HTTPError:
        return "error", []
    return "ok", hits


ATOM_NS = {"a": "http://www.w3.org/2005/Atom"}


def _reddit_rss_hits(
    xml_text: str,
    subreddit: str,
    start: datetime,
    now: datetime,
    config: HeatConfig,
) -> list[Hit] | None:
    """Parse Reddit's Atom feed; return None when the XML cannot be parsed."""
    try:
        root = ET.fromstring(xml_text)
    except ET.ParseError:
        return None
    hits: list[Hit] = []
    for entry in root.findall("a:entry", ATOM_NS):
        title = entry.findtext("a:title", default="", namespaces=ATOM_NS) or ""
        body = entry.findtext("a:content", default="", namespaces=ATOM_NS) or ""
        published = entry.findtext("a:published", default="", namespaces=ATOM_NS) or entry.findtext(
            "a:updated", default="", namespaces=ATOM_NS
        )
        entry_id = entry.findtext("a:id", default="", namespaces=ATOM_NS) or ""
        if not published or not entry_id:
            continue
        try:
            seen_at = _parse(published)
        except ValueError:
            continue
        if seen_at < start or seen_at > now:
            continue
        post_id = entry_id.rsplit(":", 1)[-1].removeprefix("t3_")
        for term in config.terms:
            if not accept_text(title, body, subreddit, term, config):
                continue
            hits.append(Hit("reddit", term.id, f"reddit:{post_id}:{term.id}", seen_at))
    return hits


def _reddit_pullpush_hits(
    payload: dict[str, Any],
    subreddit: str,
    start: datetime,
    now: datetime,
    config: HeatConfig,
) -> list[Hit]:
    """Map PullPush archive submissions into the same Hit shape as Reddit JSON."""
    hits: list[Hit] = []
    for item in payload.get("data") or []:
        if not isinstance(item, dict):
            continue
        created = item.get("created_utc")
        post_id = item.get("id")
        if not isinstance(created, (int, float)) or not post_id:
            continue
        seen_at = datetime.fromtimestamp(created, tz=timezone.utc)
        if seen_at < start or seen_at > now:
            continue
        title = item.get("title") or ""
        body = item.get("selftext") or ""
        for term in config.terms:
            if not accept_text(title, body, subreddit, term, config):
                continue
            hits.append(Hit("reddit", term.id, f"reddit:{post_id}:{term.id}", seen_at))
    return hits


async def fetch_reddit_hits(
    client: httpx.AsyncClient,
    config: HeatConfig,
    now: datetime,
) -> tuple[str, list[Hit]]:
    start = now - WINDOW
    hits: list[Hit] = []
    headers = {"User-Agent": REDDIT_UA, "Accept": "application/json"}
    rss_headers = {"User-Agent": REDDIT_UA, "Accept": "application/atom+xml, application/xml"}
    try:
        for subreddit in config.reddit:
            response = await _get_retry(
                client,
                f"https://www.reddit.com/r/{subreddit}/new.json",
                headers=headers,
                params={"limit": 100, "raw_json": 1},
            )
            failed = _status_from_response(response)
            if failed == "blocked":
                # Actions IPs are frequently rate-limited on Reddit JSON;
                # the Atom endpoint is served separately and often survives.
                rss = await _get_retry(
                    client,
                    f"https://www.reddit.com/r/{subreddit}/new/.rss",
                    headers=rss_headers,
                    params={"limit": 100},
                )
                rss_failed = _status_from_response(rss)
                if rss_failed:
                    # Last resort: PullPush mirrors public Reddit submissions and
                    # is not subject to Reddit's Actions-IP rate limit.
                    pull = await _get_retry(
                        client,
                        PULLPUSH_SEARCH,
                        params={
                            "subreddit": subreddit,
                            "after": int(start.timestamp()),
                            "before": int(now.timestamp()),
                            "size": 100,
                        },
                        headers={"User-Agent": REDDIT_UA},
                    )
                    if _status_from_response(pull):
                        return "blocked", []
                    try:
                        hits.extend(_reddit_pullpush_hits(pull.json(), subreddit, start, now, config))
                    except ValueError:
                        return "error", []
                    continue
                parsed = _reddit_rss_hits(rss.text, subreddit, start, now, config)
                if parsed is None:
                    return "error", []
                hits.extend(parsed)
                continue
            if failed:
                return failed, []
            children = ((response.json().get("data") or {}).get("children") or [])
            for child in children:
                data = child.get("data") or {}
                created = data.get("created_utc")
                if not isinstance(created, (int, float)):
                    continue
                seen_at = datetime.fromtimestamp(created, tz=timezone.utc)
                if seen_at < start or seen_at > now:
                    continue
                title = data.get("title") or ""
                body = data.get("selftext") or ""
                post_id = data.get("id")
                if not post_id:
                    continue
                for term in config.terms:
                    if not accept_text(title, body, subreddit, term, config):
                        continue
                    hits.append(Hit("reddit", term.id, f"reddit:{post_id}:{term.id}", seen_at))
    except httpx.HTTPError:
        return "error", []
    return "ok", hits


def _parse(value: str) -> datetime:
    parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed


async def publish(data_dir: Path, now: datetime | None = None, token: str | None = None) -> dict[str, str]:
    moment = now or datetime.now(timezone.utc)
    secret = token if token is not None else os.getenv("GITHUB_TOKEN") or None
    config = load_heat_config(data_dir / "heat-terms.json")
    catalog = load_catalog(data_dir / "github-catalog.json")
    heat_path = data_dir / "heat.json"
    board_path = data_dir / "github-board.json"
    state = load_state(heat_path, config)
    previous_board = load_board(board_path)

    timeout = httpx.Timeout(20.0)

    async def _call(factory, fallback):
        try:
            return await factory()
        except Exception:
            return fallback

    async with httpx.AsyncClient(timeout=timeout, follow_redirects=True) as client:
        board_live = await _call(lambda: fetch_github_board(client, catalog, secret), None)
        github_status, github_hits = await _call(
            lambda: fetch_github_hits(client, config, secret, moment), ("error", [])
        )
        hn_status, hn_hits = await _call(
            lambda: fetch_hackernews_hits(client, config, moment), ("error", [])
        )
        reddit_status, reddit_hits = await _call(
            lambda: fetch_reddit_hits(client, config, moment), ("error", [])
        )

    statuses = {"github": github_status, "hackernews": hn_status, "reddit": reddit_status}
    hits = [
        hit
        for status, batch in (
            (github_status, github_hits),
            (hn_status, hn_hits),
            (reddit_status, reddit_hits),
        )
        if status in {"ok", "incomplete"}
        for hit in batch
    ]
    apply_hits(state, config, hits, now=moment, source_status=statuses)
    write_json(heat_path, state)
    write_json(board_path, build_board(catalog, board_live, previous_board, moment))
    return statuses
