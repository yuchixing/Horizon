"""Collector adapter interface: fetch -> normalize -> emit, with retry / failure isolation."""

from __future__ import annotations

from abc import ABC, abstractmethod
import asyncio
from dataclasses import dataclass, field
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
import fnmatch
import logging
from typing import Any, Iterable, Literal
from urllib.parse import urlsplit

import httpx

from .model import Event, SourceRecord, parse_dt, sanitize_raw, utc_now

logger = logging.getLogger(__name__)
USER_AGENT = "HorizonActivities/1.0 (+public event monitoring; respectful bot)"
RETRY_STATUSES = frozenset({429, 500, 502, 503, 504})


class CollectorError(RuntimeError):
    """Recoverable per-source failure; never aborts other collectors."""


class CollectorSkipped(CollectorError):
    """Source intentionally skipped (missing credentials, stub, robots disallow)."""


@dataclass
class CollectorResult:
    source: str
    status: Literal["ok", "skipped", "stub", "error"]
    events: list[Event] = field(default_factory=list)
    message: str = ""


class RobotsPolicy:
    """Tiny stdlib robots.txt check for public HTML endpoints."""

    def __init__(self, client: httpx.AsyncClient, timeout: float = 5.0):
        self.client = client
        self.timeout = timeout
        self._rules: dict[str, list[tuple[str, bool]] | None] = {}

    async def allowed(self, url: str, user_agent: str = USER_AGENT) -> bool:
        parts = urlsplit(url)
        origin = f"{parts.scheme}://{parts.netloc}"
        if origin not in self._rules:
            self._rules[origin] = await self._load_rules(origin, user_agent)
        rules = self._rules[origin]
        if rules is None:
            return True
        path = parts.path or "/"
        if parts.query:
            path += "?" + parts.query
        allowed = True
        for pattern, is_allow in rules:
            if fnmatch.fnmatchcase(path, pattern):
                allowed = is_allow
        return allowed

    async def _load_rules(self, origin: str, user_agent: str) -> list[tuple[str, bool]] | None:
        try:
            response = await asyncio.wait_for(
                self.client.get(f"{origin}/robots.txt", headers={"User-Agent": user_agent}),
                timeout=self.timeout,
            )
        except (httpx.HTTPError, asyncio.TimeoutError):
            return None
        if response.status_code >= 400:
            return None
        rules: list[tuple[str, bool]] = []
        applies = False
        agent_token = user_agent.split("/", 1)[0].casefold()
        for line in response.text.splitlines():
            line = line.split("#", 1)[0].strip()
            if not line or ":" not in line:
                continue
            key, _, value = line.partition(":")
            key, value = key.strip().casefold(), value.strip()
            if key == "user-agent":
                applies = value.casefold() in {"*", agent_token}
            elif applies and key in {"disallow", "allow"} and value:
                rules.append((value + "*" if not value.endswith("*") else value, key == "allow"))
        return rules


class BaseCollector(ABC):
    """Base adapter for a single public event source.

    Subclasses implement ``fetch`` (raw payloads) and ``normalize`` (one Event per
    payload); ``emit`` applies final filtering. ``run`` wraps the three stages
    with timeout/retry/backoff and converts exceptions into a CollectorResult.
    """

    name: str = "base"
    tier: str = "community"

    def __init__(self, config: dict[str, Any], client: httpx.AsyncClient, *, now: datetime | None = None):
        self.config = config
        self.client = client
        self.name = str(config.get("name") or self.name)
        self.tier = str(config.get("tier") or self.tier)
        self.timeout = float(config.get("timeout", 15.0))
        self.retries = int(config.get("retries", 2))
        self.backoff = float(config.get("backoff", 0.5))
        self.max_backoff = float(config.get("max_backoff", 20.0))
        self.user_agent = str(config.get("user_agent", USER_AGENT))
        self.now = now or utc_now()
        self.robots = RobotsPolicy(client, timeout=min(self.timeout, 5.0))

    @abstractmethod
    async def fetch(self, since: datetime) -> list[dict[str, Any]]:
        """Return raw public records from the source."""

    @abstractmethod
    def normalize(self, raw: dict[str, Any]) -> Event | None:
        """Map one raw record into the unified Event schema, or None to ignore."""

    def emit(self, events: Iterable[Event]) -> list[Event]:
        """Final adapter-level filtering; default keeps distinct non-empty events."""
        seen: set[str] = set()
        result: list[Event] = []
        for event in events:
            if not event.title.strip():
                continue
            key = event.normalized_url() or event.title.casefold()
            if key in seen:
                continue
            seen.add(key)
            result.append(event)
        return result

    async def run(self, since: datetime) -> CollectorResult:
        try:
            raws = await self.fetch(since)
            events = []
            for raw in raws:
                try:
                    event = self.normalize(raw)
                except Exception as exc:
                    logger.warning("[%s] skipping malformed record: %s", self.name, exc)
                    continue
                if event is not None:
                    events.append(event)
            return CollectorResult(self.name, "ok", self.emit(events))
        except CollectorSkipped as exc:
            logger.info("[%s] skipped: %s", self.name, exc)
            return CollectorResult(self.name, "skipped", message=str(exc))
        except CollectorError as exc:
            logger.warning("[%s] failed: %s", self.name, exc)
            return CollectorResult(self.name, "error", message=str(exc))
        except Exception as exc:
            logger.warning("[%s] failed: %s: %s", self.name, type(exc).__name__, exc)
            return CollectorResult(self.name, "error", message=f"{type(exc).__name__}: {exc}")

    async def _request(self, url: str, *, allow_statuses: Iterable[int] = (), **kwargs: Any) -> httpx.Response:
        """GET/POST with per-source timeout, exponential backoff, and 429 Retry-After."""
        headers = {"User-Agent": self.user_agent, **(kwargs.pop("headers", None) or {})}
        method = str(kwargs.pop("method", "GET")).upper()
        allowed = set(allow_statuses)
        for attempt in range(self.retries + 1):
            delay = self._backoff_delay(attempt)
            try:
                response = await asyncio.wait_for(
                    self.client.request(method, url, headers=headers, **kwargs),
                    timeout=self.timeout,
                )
            except (httpx.HTTPError, asyncio.TimeoutError) as exc:
                if attempt >= self.retries:
                    raise CollectorError(f"request failed after {attempt + 1} attempt(s): {exc}") from exc
                await asyncio.sleep(delay)
                continue
            if response.status_code in allowed:
                return response
            if response.status_code == 429:
                retry_after = self._retry_after(response)
                if attempt >= self.retries:
                    raise CollectorError(f"rate limited (429); Retry-After={retry_after}s")
                await asyncio.sleep(min(retry_after, self.max_backoff))
                continue
            if response.status_code in RETRY_STATUSES:
                if attempt >= self.retries:
                    raise CollectorError(f"HTTP {response.status_code} after {attempt + 1} attempt(s)")
                await asyncio.sleep(delay)
                continue
            if response.status_code >= 400:
                raise CollectorError(f"HTTP {response.status_code} from {url}")
            return response
        raise CollectorError("unreachable retry loop")

    def _backoff_delay(self, attempt: int) -> float:
        return min(self.backoff * (2 ** attempt), self.max_backoff)

    @staticmethod
    def _retry_after(response: httpx.Response) -> float:
        raw = response.headers.get("Retry-After", "").strip()
        if not raw:
            return 1.0
        try:
            return max(0.0, float(raw))
        except ValueError:
            try:
                date = parsedate_to_datetime(raw)
                return max(0.0, (date - datetime.now(timezone.utc)).total_seconds())
            except (TypeError, ValueError):
                return 1.0

    def make_event(
        self,
        *,
        title: str,
        url: str | None,
        native_id: str | None = None,
        source: str | None = None,
        raw: dict[str, Any] | None = None,
        seen_at: datetime | None = None,
        **fields: Any,
    ) -> Event:
        """Build a canonical-shape Event with a sanitized authoritative SourceRecord."""
        record = SourceRecord(
            source=source or self.name,
            native_id=native_id,
            url=url or "",
            seen_at=seen_at or self.now,
            raw_json=sanitize_raw(raw) if isinstance(raw, dict) else None,
            tier=self.tier,
        )
        fields.setdefault("platform", self.name)
        event = Event(
            title=title.strip(),
            registration_url=url,
            sources=[record],
            **fields,
        )
        event.native_id = native_id
        return event
