"""Public, authorized event collectors (no login walls, no Cloudflare bypass)."""

from __future__ import annotations

import asyncio
from datetime import datetime, timezone
import os
import re
from typing import Any
from urllib.parse import urljoin

import httpx
from bs4 import BeautifulSoup

from ..dashboard.collect import ATOM_NS, PULLPUSH_SEARCH, REDDIT_UA, _status_from_response
from .base import BaseCollector, CollectorError, CollectorSkipped
from .model import Event, parse_dt, parse_prize, utc_now

CLIST_API = "https://clist.by/api/v4/contest/"
KAGGLE_API = "https://www.kaggle.com/api/v1/competitions/list"
HN_API = "https://hn.algolia.com/api/v1/search_by_date"
DEVPOST_LISTING = "https://devpost.com/hackathons"
SIGNAL_KEYWORDS = ("hackathon", "bounty", "competition", "prize", "challenge")

_MONTHS = {
    month: index
    for index, name in enumerate(
        ["January", "February", "March", "April", "May", "June", "July",
         "August", "September", "October", "November", "December"], 1
    )
    for month in (name, name[:3])
}
_DATE_RE = re.compile(
    r"\b(?P<month>" + "|".join(_MONTHS) + r")\.?\s+(?P<day>\d{1,2})(?:st|nd|rd|th)?"
    r"(?:,?\s+(?P<year>\d{4}))?",
    re.I,
)
_SIGNAL_RE = re.compile(r"\b(" + "|".join(SIGNAL_KEYWORDS) + r")s?\b", re.I)


def _keyword_hit(text: str, keywords: list[str] | tuple[str, ...]) -> str | None:
    lowered = text.casefold()
    for keyword in keywords:
        if keyword.casefold() in lowered:
            return keyword
    return None


def _parse_english_date(text: str, default_year: int | None = None) -> datetime | None:
    match = _DATE_RE.search(text or "")
    if not match:
        return None
    month = _MONTHS.get(match.group("month").capitalize()) or _MONTHS.get(match.group("month").title())
    if not month:
        return None
    year = int(match.group("year")) if match.group("year") else (default_year or utc_now().year)
    try:
        return datetime(year, month, int(match.group("day")), tzinfo=timezone.utc)
    except ValueError:
        return None


class ClistCollector(BaseCollector):
    """Aggregator: clist.by public contest API v4 (optional CLIST_API_KEY)."""

    name = "clist"
    tier = "aggregator"

    async def fetch(self, since: datetime) -> list[dict[str, Any]]:
        key = os.getenv(self.config.get("api_key_env", "CLIST_API_KEY"), "").strip()
        username = os.getenv(self.config.get("username_env", "CLIST_USERNAME"), "").strip()
        headers = {}
        if key:
            headers["Authorization"] = f"ApiKey {username}:{key}" if username else f"ApiKey {key}"
        else:
            self.log_once_anonymous()
        params: dict[str, Any] = {
            "format": "json",
            "limit": int(self.config.get("limit", 100)),
            "start__gte": since.isoformat().replace("+00:00", "Z"),
        }
        categories = [str(c).casefold() for c in (self.config.get("categories") or [])]
        response = await self._request(CLIST_API, params=params, headers=headers)
        payload = response.json()
        objects = payload.get("objects") if isinstance(payload, dict) else payload
        if not isinstance(objects, list):
            raise CollectorError("unexpected clist response shape")
        if categories:
            objects = [
                item for item in objects
                if isinstance(item, dict)
                and str(item.get("category") or "").casefold() in categories
            ]
        return [item for item in objects if isinstance(item, dict)]

    def log_once_anonymous(self) -> None:
        if not getattr(self, "_warned_anonymous", False):
            self._warned_anonymous = True
            from .base import logger
            logger.info(
                "[%s] no %s set; using clist anonymous rate limit (set CLIST_API_KEY for higher limits)",
                self.name, self.config.get("api_key_env", "CLIST_API_KEY"),
            )

    def normalize(self, raw: dict[str, Any]) -> Event | None:
        title = str(raw.get("title") or "").strip()
        href = str(raw.get("href") or "").strip()
        native_id = raw.get("id")
        if not title or not href or native_id is None:
            return None
        start = parse_dt(raw.get("start"))
        end = parse_dt(raw.get("end"))
        category = str(raw.get("category") or "contest").casefold()
        restrictions = raw.get("restrictions")
        return self.make_event(
            title=title,
            url=href,
            native_id=f"clist:{native_id}",
            platform=str(raw.get("resource") or "clist"),
            organizer=str(raw.get("host") or raw.get("resource") or "clist"),
            start_at=start,
            # clist has no explicit registration deadline; event start is used as a proxy for hackathons.
            deadline_at=start if category in {"hackathon", "event"} else None,
            result_at=end,
            eligibility=str(restrictions) if restrictions else None,
            prize=parse_prize(raw.get("prize")),
            tags=sorted({category, "clist"}),
            raw=raw,
        )


class KaggleCollector(BaseCollector):
    """Official: Kaggle REST API v1 with KAGGLE_USERNAME / KAGGLE_KEY basic auth."""

    name = "kaggle"
    tier = "official"

    async def fetch(self, since: datetime) -> list[dict[str, Any]]:
        username = os.getenv(self.config.get("username_env", "KAGGLE_USERNAME"), "").strip()
        key = os.getenv(self.config.get("key_env", "KAGGLE_KEY"), "").strip()
        if not username or not key:
            raise CollectorSkipped(
                "KAGGLE_USERNAME and KAGGLE_KEY are required; set both to enable Kaggle official API"
            )
        response = await self._request(
            KAGGLE_API,
            params={"page": 1, "pageSize": int(self.config.get("limit", 30))},
            auth=(username, key),
        )
        payload = response.json()
        items = payload.get("competitions") if isinstance(payload, dict) else payload
        if not isinstance(items, list):
            raise CollectorError("unexpected Kaggle response shape")
        return [item for item in items if isinstance(item, dict)]

    def normalize(self, raw: dict[str, Any]) -> Event | None:
        ref = str(raw.get("ref") or "").strip()
        title = str(raw.get("title") or "").strip()
        if not ref or not title:
            return None
        deadline = parse_dt(raw.get("deadline") or raw.get("deadlineDate"))
        if deadline is not None and deadline < self.now:
            return None  # skip finished competitions
        tags = [str(tag).casefold() for tag in (raw.get("tags") or []) if tag]
        if "kaggle" not in tags:
            tags.append("kaggle")
        return self.make_event(
            title=title,
            url=str(raw.get("url") or f"https://www.kaggle.com/competitions/{ref}"),
            native_id=f"kaggle:{ref}",
            platform="kaggle",
            organizer=str(raw.get("organizerName") or raw.get("organizationName") or raw.get("organizer") or "Kaggle"),
            start_at=parse_dt(raw.get("startDate") or raw.get("start")),
            deadline_at=deadline,
            prize=parse_prize(raw.get("prize") or raw.get("reward") or raw.get("prizeAmount")),
            eligibility=str(raw.get("restrictions") or "") or None,
            tags=sorted(set(tags)),
            raw=raw,
        )


class DevpostCollector(BaseCollector):
    """Official first-party: Devpost public JSON listing, HTML fallback (conservative paging)."""

    name = "devpost"
    tier = "official"

    async def fetch(self, since: datetime) -> list[dict[str, Any]]:
        api_url = str(self.config.get("api_url", "https://devpost.com/api/hackathons"))
        html_url = str(self.config.get("url", DEVPOST_LISTING))
        respect = self.config.get("respect_robots", True)
        max_pages = min(max(1, int(self.config.get("max_pages", 2))), 5)
        items: list[dict[str, Any]] = []
        if respect and not await self.robots.allowed(api_url):
            raise CollectorSkipped(f"robots.txt disallows {api_url}")
        for page in range(1, max_pages + 1):
            params = {"page": page, "sort_by": "recently_added"}
            try:
                response = await self._request(api_url, params=params, headers={"Accept": "application/json"})
                payload = response.json()
                parsed = [self._normalize_json_record(item) for item in (payload.get("hackathons") or [])]
            except (CollectorError, ValueError, AttributeError) as exc:
                from .base import logger
                logger.info("[%s] public JSON unavailable (%s); trying HTML listing", self.name, exc)
                parsed = []
            if parsed:
                items.extend(parsed)
            else:
                break
            if page < max_pages:
                await asyncio.sleep(float(self.config.get("page_delay", 0.5)))
        if not items and self.config.get("html_fallback", True):
            if respect and not await self.robots.allowed(html_url):
                raise CollectorSkipped(f"robots.txt disallows {html_url}")
            response = await self._request(html_url, params={"page": 1, "sort_by": "recently_added"},
                                           headers={"Accept": "text/html"})
            items = self._parse_html(response.text, html_url)
        return items

    @staticmethod
    def _normalize_json_record(raw: dict[str, Any]) -> dict[str, Any]:
        title = str(raw.get("title") or "").strip()
        url = str(raw.get("url") or "").strip()
        if not title or not url:
            return {}
        themes = [str(t.get("name") or "").casefold() for t in (raw.get("themes") or []) if isinstance(t, dict)]
        prize = re.sub(r"<[^>]+>", "", str(raw.get("prize_amount") or "")).strip()
        if prize in {"$0", "0", "0.00", "$0.00"}:
            prize = ""
        dates = str(raw.get("submission_period_dates") or "")
        parts = [part.strip() for part in dates.split("-")]
        deadline = _parse_english_date(parts[-1]) if parts else None
        location = (raw.get("displayed_location") or {}).get("location") if isinstance(raw.get("displayed_location"), dict) else None
        icon = (raw.get("displayed_location") or {}).get("icon") if isinstance(raw.get("displayed_location"), dict) else None
        event_format = "online" if icon == "globe" or str(location).casefold() == "online" else None
        return {
            "title": title,
            "href": url,
            "slug": f"devpost-{raw['id']}" if raw.get("id") else None,
            "native_id": f"devpost:{raw['id']}" if raw.get("id") else None,
            "organizer": str(raw.get("organization_name") or "Devpost"),
            "prize": prize or None,
            "deadline_hint": deadline,
            "date_text": dates,
            "tags": sorted({t for t in themes if t} | {"hackathon", "devpost"}),
            "location": location,
            "format": event_format,
            "eligibility": "Invite only" if raw.get("invite_only") else None,
        }

    def _parse_html(self, html: str, base_url: str) -> list[dict[str, Any]]:
        soup = BeautifulSoup(html, "html.parser")
        tiles = soup.select("article.hackathon-tile, li.hackathon-tile, div.hackathon-tile")
        items: list[dict[str, Any]] = []
        for tile in tiles:
            link = tile.select_one('a[href*="/hackathons/"]') or tile.find("a", href=True)
            title_node = tile.select_one("h2, h3, h4, .hackathon-tile__title")
            title = (title_node.get_text(" ", strip=True) if title_node else (link.get_text(" ", strip=True) if link else ""))
            href = urljoin(base_url, link["href"]) if link and link.get("href") else ""
            if not title or not href:
                continue
            slug_match = re.search(r"/hackathons/([^/?#]+)", href)
            text = tile.get_text(" ", strip=True)
            deadline = _parse_english_date(text)
            organizer_node = tile.select_one(".hackathon-tile__organizer, .organizer")
            prize_node = tile.select_one(".prize, .hackathon-tile__prize")
            tags = [node.get_text(" ", strip=True).casefold() for node in tile.select(".tag, .hackathon-tile__tag")]
            items.append(
                {
                    "title": title,
                    "href": href,
                    "slug": slug_match.group(1) if slug_match else None,
                    "organizer": organizer_node.get_text(" ", strip=True) if organizer_node else "Devpost",
                    "prize": prize_node.get_text(" ", strip=True) if prize_node else None,
                    "deadline_hint": deadline,
                    "date_text": text,
                    "tags": tags,
                }
            )
        return items

    def normalize(self, raw: dict[str, Any]) -> Event | None:
        slug = raw.get("slug")
        native_id = raw.get("native_id") or (f"devpost:{slug}" if slug else None)
        deadline = raw.get("deadline_hint")
        if deadline is None and raw.get("date_text"):
            parts = [part.strip() for part in str(raw["date_text"]).split("-")]
            deadline = _parse_english_date(parts[-1] if parts else str(raw["date_text"]))
        tags = sorted({str(t).casefold() for t in (raw.get("tags") or []) if t} | {"hackathon", "devpost"})
        return self.make_event(
            title=str(raw["title"]),
            url=str(raw["href"]),
            native_id=native_id,
            platform="devpost",
            organizer=str(raw.get("organizer") or "Devpost"),
            deadline_at=deadline,
            prize=parse_prize(raw.get("prize")),
            tags=tags,
            format=raw.get("format"),
            location=raw.get("location"),
            eligibility=raw.get("eligibility"),
            raw={"title": raw["title"], "href": raw["href"], "native_id": native_id,
                 "organizer": raw.get("organizer"), "prize": raw.get("prize"),
                 "date_text": raw.get("date_text"), "location": raw.get("location")},
        )


class HackerNewsCollector(BaseCollector):
    """Community early signal: Algolia HN search_by_date with keyword filter."""

    name = "hackernews"
    tier = "community"

    async def fetch(self, since: datetime) -> list[dict[str, Any]]:
        keywords = [str(k) for k in (self.config.get("keywords") or SIGNAL_KEYWORDS)]
        pages = min(max(1, int(self.config.get("max_pages", 1))), 3)
        hits_per_page = min(max(1, int(self.config.get("hits_per_page", 50))), 100)
        results: list[dict[str, Any]] = []
        since_i = int(since.timestamp())
        for keyword in keywords:
            for page in range(pages):
                params = {
                    "query": keyword,
                    "tags": "story",
                    "numericFilters": f"created_at_i>={since_i}",
                    "hitsPerPage": hits_per_page,
                    "page": page,
                }
                response = await self._request(HN_API, params=params)
                payload = response.json()
                hits = payload.get("hits") or []
                for hit in hits:
                    if isinstance(hit, dict):
                        results.append({**hit, "_keyword": keyword})
                if len(hits) < hits_per_page:
                    break
        return results

    def normalize(self, raw: dict[str, Any]) -> Event | None:
        title = str(raw.get("title") or "").strip()
        object_id = raw.get("objectID")
        if not title or not object_id:
            return None
        keyword = str(raw.get("_keyword") or "")
        keywords = [keyword] if keyword else list(SIGNAL_KEYWORDS)
        if not _keyword_hit(title, keywords):
            return None
        story_url = str(raw.get("url") or "").strip()
        url = story_url or f"https://news.ycombinator.com/item?id={object_id}"
        return self.make_event(
            title=title,
            url=url,
            native_id=f"hn:{object_id}",
            platform="hackernews",
            organizer=str(raw.get("author") or "Hacker News"),
            tags=sorted({"hackernews", "signal", keyword.casefold()}),
            raw=raw,
        )


class RedditCollector(BaseCollector):
    """Community early signal: JSON -> Atom RSS -> PullPush fallback chain."""

    name = "reddit"
    tier = "community"

    async def fetch(self, since: datetime) -> list[dict[str, Any]]:
        subreddits = [str(s) for s in (self.config.get("subreddits") or [])]
        limit = min(max(1, int(self.config.get("limit", 25))), 100)
        headers = {"User-Agent": REDDIT_UA, "Accept": "application/json"}
        rss_headers = {"User-Agent": REDDIT_UA, "Accept": "application/atom+xml, application/xml"}
        results: list[dict[str, Any]] = []
        for subreddit in subreddits:
            items: list[dict[str, Any]] | None = None
            try:
                resp = await self._request(
                    f"https://www.reddit.com/r/{subreddit}/new.json",
                    params={"limit": limit, "raw_json": 1}, headers=headers,
                    allow_statuses=(403, 429),
                )
                if _status_from_response(resp) is None:
                    children = ((resp.json().get("data") or {}).get("children") or [])
                    items = [child["data"] for child in children if isinstance(child, dict) and isinstance(child.get("data"), dict)]
                else:
                    rss = await self._request(
                        f"https://www.reddit.com/r/{subreddit}/new/.rss",
                        params={"limit": limit}, headers=rss_headers,
                        allow_statuses=(403, 429),
                    )
                    if _status_from_response(rss) is None:
                        items = self._parse_rss(rss.text)
                    else:
                        pull = await self._request(
                            PULLPUSH_SEARCH,
                            params={
                                "subreddit": subreddit, "after": int(since.timestamp()),
                                "before": int(self.now.timestamp()), "size": limit,
                            },
                            headers={"User-Agent": REDDIT_UA},
                            allow_statuses=(403, 429),
                        )
                        if _status_from_response(pull) is None:
                            items = list(pull.json().get("data") or [])
            except (CollectorError, ValueError, httpx.HTTPError) as exc:
                from .base import logger
                logger.warning("[%s] subreddit %s unavailable: %s", self.name, subreddit, exc)
                continue
            for item in items or []:
                if not isinstance(item, dict):
                    continue
                created = item.get("created_utc") or item.get("created")
                seen = parse_dt(created)
                if seen is not None and seen < since:
                    continue
                results.append({**item, "_subreddit": subreddit})
        return results

    @staticmethod
    def _parse_rss(xml_text: str) -> list[dict[str, Any]]:
        import xml.etree.ElementTree as ET
        try:
            root = ET.fromstring(xml_text)
        except ET.ParseError:
            return []
        items = []
        for entry in root.findall("a:entry", ATOM_NS):
            entry_id = entry.findtext("a:id", default="", namespaces=ATOM_NS)
            title = entry.findtext("a:title", default="", namespaces=ATOM_NS)
            published = entry.findtext("a:published", default="", namespaces=ATOM_NS)
            link = entry.find("a:link", ATOM_NS)
            items.append(
                {
                    "id": entry_id.rsplit(":", 1)[-1].removeprefix("t3_"),
                    "title": title,
                    "selftext": entry.findtext("a:content", default="", namespaces=ATOM_NS),
                    "created_utc": parse_dt(published).timestamp() if parse_dt(published) else None,
                    "permalink": f"/r/{entry.findtext('a:author', default='', namespaces=ATOM_NS)}/comments/",
                    "url": link.attrib.get("href") if link is not None else None,
                }
            )
        return items

    def normalize(self, raw: dict[str, Any]) -> Event | None:
        title = str(raw.get("title") or "").strip()
        post_id = raw.get("id")
        if not title or not post_id:
            return None
        keywords = [str(k) for k in (self.config.get("keywords") or SIGNAL_KEYWORDS)]
        keyword = _keyword_hit(f"{title} {raw.get('selftext') or ''}", keywords)
        if not keyword:
            return None
        subreddit = str(raw.get("_subreddit") or raw.get("subreddit") or "reddit")
        permalink = str(raw.get("permalink") or "")
        url = str(raw.get("url") or "").strip()
        if permalink and not url.startswith("https://www.reddit.com"):
            url = urljoin("https://www.reddit.com", permalink)
        if not url:
            url = f"https://www.reddit.com/r/{subreddit}/comments/{post_id}/"
        return self.make_event(
            title=title,
            url=url,
            native_id=f"reddit:{post_id}",
            platform="reddit",
            organizer=f"r/{subreddit}",
            tags=sorted({"reddit", "signal", keyword.casefold()}),
            raw={"id": post_id, "title": title, "subreddit": subreddit, "permalink": permalink},
        )


class StubCollector(BaseCollector):
    """Explicit, non-fabricating placeholder for domestic / not-yet-enabled sources."""

    name = "stub"
    tier = "official"

    async def fetch(self, since: datetime) -> list[dict[str, Any]]:
        note = self.config.get("note") or "not implemented; configure an authorized public endpoint before enabling"
        raise CollectorSkipped(f"adapter '{self.config.get('adapter', self.name)}' stub: {note}")

    def normalize(self, raw: dict[str, Any]) -> Event | None:
        return None


COLLECTOR_REGISTRY: dict[str, type[BaseCollector]] = {
    "clist": ClistCollector,
    "kaggle": KaggleCollector,
    "devpost": DevpostCollector,
    "hackernews": HackerNewsCollector,
    "reddit": RedditCollector,
    "dorahacks_cn": StubCollector,
    "domestic_community": StubCollector,
    "stub": StubCollector,
}


def build_collector(spec: dict[str, Any], client: httpx.AsyncClient, *, now: datetime | None = None) -> BaseCollector:
    adapter = str(spec.get("adapter") or spec.get("name") or "stub").casefold()
    cls = COLLECTOR_REGISTRY.get(adapter, StubCollector)
    return cls(spec, client, now=now)
