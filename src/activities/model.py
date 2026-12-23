"""Unified event schema, URL normalization, and canonical deduplication.

Pure stdlib + pydantic; no AI calls and no secrets stored in event payloads.
"""

from __future__ import annotations

import asyncio
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
import hashlib
import json
import re
from typing import Any, Callable, Iterable, Literal
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

import httpx
from pydantic import BaseModel, Field

from ..url_security import UnsafeURLError, safe_request

SCHEMA_VERSION = 1
Status = Literal["upcoming", "open", "closing_soon", "ended", "cancelled"]
EventFormat = Literal["online", "in-person", "hybrid"]
TIER_RANK = {"official": 3, "aggregator": 2, "community": 1}

TRACKED_FIELDS: tuple[str, ...] = (
    "title",
    "organizer",
    "platform",
    "prize",
    "start_at",
    "deadline_at",
    "result_at",
    "timezone",
    "status",
    "format",
    "location",
    "eligibility",
    "registration_url",
    "tags",
)

TRACKING_PARAMS = frozenset(
    {
        "fbclid", "gclid", "dclid", "msclkid", "twclid", "yclid", "igshid",
        "mc_cid", "mc_eid", "ref", "ref_src", "ref_url", "source", "feature",
        "_ga", "_gl", "s", "si", "cmpid", "campaign", "scid", "s_kwcid",
    }
)
SHORT_LINK_HOSTS = frozenset(
    {"bit.ly", "t.co", "tinyurl.com", "lnkd.in", "hubs.ly", "ow.ly", "buff.ly", "rb.gy", "cutt.ly", "shorturl.at"}
)
_REDACT_KEYS = re.compile(
    r"(key|token|secret|password|passwd|authorization|cookie|session|signature|credential|auth)",
    re.I,
)
_PRIZE_RE = re.compile(
    r"(?P<symbol>US\$|USD\s*|RMB\s*|CNY\s*|HK\$|HKD\s*|SGD\s*|EUR\s*|GBP\s*|JP¥|JPY\s*|[$¥€£])\s*"
    r"(?P<amount>\d[\d,]*(?:\.\d+)?)\s*(?P<unit>[kKmM])?",
    re.I,
)
_CURRENCY_MAP = {
    "$": "USD", "US$": "USD", "USD": "USD", "RMB": "CNY", "CNY": "CNY", "¥": "CNY",
    "HK$": "HKD", "HKD": "HKD", "SGD": "SGD", "EUR": "EUR", "€": "EUR",
    "GBP": "GBP", "£": "GBP", "JP¥": "JPY", "JPY": "JPY",
}
_TRACK_RE = re.compile(
    r"\b(track|session|day|round|heat|division|part|episode|chapter|stage|workshop|"
    r"finals?|semi-?final|qualifier|bounty)\s*[#\-:]?\s*[\w.-]*",
    re.I,
)
_NUMERIC_SUFFIX_RE = re.compile(r"(?:^|\s)(?:#|v)?\d+(?:\s|$)", re.I)
_NOISE_PREFIX_RE = re.compile(r"^\s*(?:show|launch|ask)\s+hn\s*:\s*", re.I)
_NON_ALNUM_RE = re.compile(r"[^\w\u4e00-\u9fff]+", re.UNICODE)


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


def iso_utc(value: datetime | None) -> str | None:
    if value is None:
        return None
    return value.astimezone(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


def parse_dt(value: Any) -> datetime | None:
    """Parse ISO-8601 strings (including Z) or epoch seconds into UTC datetimes."""
    if value is None or value == "":
        return None
    if isinstance(value, datetime):
        return value if value.tzinfo else value.replace(tzinfo=timezone.utc)
    if isinstance(value, (int, float)):
        try:
            return datetime.fromtimestamp(float(value), tz=timezone.utc)
        except (OverflowError, OSError, ValueError):
            return None
    if not isinstance(value, str):
        return None
    text = value.strip()
    if not text:
        return None
    if re.fullmatch(r"\d{9,13}", text):
        numeric = float(text) / (1000.0 if len(text) > 10 else 1.0)
        return parse_dt(numeric)
    try:
        parsed = datetime.fromisoformat(text.replace("Z", "+00:00"))
    except ValueError:
        return None
    return parsed if parsed.tzinfo else parsed.replace(tzinfo=timezone.utc)


def sanitize_raw(value: Any) -> Any:
    """Remove credential-like keys from raw payloads before persisting them."""
    if isinstance(value, dict):
        return {
            str(k): sanitize_raw(v)
            for k, v in value.items()
            if not _REDACT_KEYS.search(str(k))
        }
    if isinstance(value, list):
        return [sanitize_raw(item) for item in value]
    if isinstance(value, str) and len(value) > 4000:
        return value[:4000]
    return value


def normalize_url(raw: str | None, *, expand: Callable[[str], str] | None = None) -> str | None:
    """Lowercase host, strip default port/fragment/trailing slash/tracking params, sort query."""
    if not raw or not isinstance(raw, str):
        return None
    url = raw.strip()
    if not url:
        return None
    if expand is not None:
        try:
            url = expand(url) or url
        except (ValueError, UnsafeURLError, OSError):
            pass
    try:
        parts = urlsplit(url)
    except ValueError:
        return None
    if parts.scheme.lower() not in {"http", "https"} or not parts.hostname:
        return None
    scheme = parts.scheme.lower()
    host = parts.hostname.rstrip(".").lower()
    port = parts.port
    default_port = 443 if scheme == "https" else 80
    netloc = host if port in (None, default_port) else f"{host}:{port}"
    if parts.username or parts.password:
        netloc = host  # never retain embedded credentials
    path = parts.path.rstrip("/")
    query = [
        (k, v)
        for k, v in parse_qsl(parts.query, keep_blank_values=True)
        if k.lower() not in TRACKING_PARAMS and not k.lower().startswith("utm_")
    ]
    query.sort()
    return urlunsplit((scheme, netloc, path, urlencode(query, doseq=True), ""))


def is_short_url(url: str | None) -> bool:
    if not url:
        return False
    try:
        host = (urlsplit(url).hostname or "").lower()
    except ValueError:
        return False
    return host in SHORT_LINK_HOSTS


async def expand_short_url(
    client: Any,
    url: str,
    cache_get: Callable[[str], str | None] | None = None,
    cache_set: Callable[[str, str], None] | None = None,
    timeout: float = 5.0,
) -> str:
    """Expand known short-link hosts via HEAD (fallback streaming GET), with cache."""
    if not is_short_url(url):
        return url
    cached = cache_get(url) if cache_get else None
    if cached:
        return cached
    expanded = url
    for method in ("HEAD", "GET"):
        try:
            response = await asyncio.wait_for(
                safe_request(client, method, url, timeout=timeout, follow_redirects=False),
                timeout=timeout + 1,
            )
            if response.status_code in {301, 302, 303, 307, 308}:
                location = response.headers.get("location")
                if location:
                    from urllib.parse import urljoin
                    expanded = urljoin(url, location)
                    break
            if method == "HEAD":
                continue
        except (UnsafeURLError, httpx.HTTPError, asyncio.TimeoutError, OSError):
            return url
    if cache_set and expanded != url:
        cache_set(url, expanded)
    return expanded


def parse_prize(raw: Any) -> Prize | None:
    if raw is None:
        return None
    if isinstance(raw, dict):
        amount = raw.get("amount")
        currency = raw.get("currency")
        label = raw.get("raw") or raw.get("label")
        if amount is not None or label:
            return Prize(
                amount=float(amount) if amount not in (None, "") else None,
                currency=str(currency).upper() if currency else None,
                raw=str(label) if label else None,
            )
        return None
    label = str(raw).strip()
    if not label:
        return None
    match = _PRIZE_RE.search(label)
    if not match:
        return Prize(raw=label)
    symbol = match.group("symbol").strip()
    currency = _CURRENCY_MAP.get(symbol.upper().rstrip(" ")) or _CURRENCY_MAP.get(symbol)
    amount = float(match.group("amount").replace(",", ""))
    unit = match.group("unit")
    if unit:
        amount *= 1000 if unit.lower() == "k" else 1_000_000
    return Prize(amount=amount, currency=currency, raw=label)


class Prize(BaseModel):
    amount: float | None = None
    currency: str | None = None
    raw: str | None = None


class SourceRecord(BaseModel):
    source: str
    native_id: str | None = None
    url: str
    seen_at: datetime = Field(default_factory=utc_now)
    raw_json: dict[str, Any] | None = None
    tier: str = "community"


class Event(BaseModel):
    canonical_id: str = ""
    title: str
    organizer: str | None = None
    platform: str
    prize: Prize | None = None
    start_at: datetime | None = None
    deadline_at: datetime | None = None
    result_at: datetime | None = None
    timezone: str | None = None
    status: Status = "upcoming"
    format: EventFormat | None = None
    location: str | None = None
    eligibility: str | None = None
    registration_url: str | None = None
    sources: list[SourceRecord] = Field(default_factory=list)
    tags: list[str] = Field(default_factory=list)
    schema_version: int = SCHEMA_VERSION
    content_hash: str = ""
    first_seen_at: datetime | None = None
    last_seen_at: datetime | None = None
    updated_at: datetime | None = None
    # Runtime-only identity hints (not persisted as columns).
    native_id: str | None = None
    name: str = ""

    def normalized_url(self) -> str | None:
        if self.registration_url:
            key = normalize_url(self.registration_url)
            if key:
                return key
        for source in self.sources:
            key = normalize_url(source.url)
            if key:
                return key
        return None

    def identity_keys(self) -> set[str]:
        keys: set[str] = set()
        if self.canonical_id:
            keys.add(self.canonical_id)
        if self.native_id:
            keys.add(self.native_id)
        url_key = self.normalized_url()
        if url_key:
            keys.add(f"url:{url_key}")
        return keys


@dataclass(frozen=True)
class FieldChange:
    canonical_id: str
    field: str
    old_value: str
    new_value: str
    detected_at: str


def field_value(event: Event, field: str) -> str:
    value = getattr(event, field, None)
    if value is None:
        return ""
    if isinstance(value, datetime):
        return iso_utc(value) or ""
    if isinstance(value, (list, dict, Prize)):
        return json.dumps(value.model_dump(mode="json") if isinstance(value, BaseModel) else value,
                          sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    return str(value)


def diff_events(old: Event, new: Event, detected_at: str) -> list[FieldChange]:
    changes = []
    for field in TRACKED_FIELDS:
        before, after = field_value(old, field), field_value(new, field)
        if before != after:
            changes.append(FieldChange(new.canonical_id, field, before, after, detected_at))
    return changes


def content_hash(event: Event) -> str:
    payload = {field: field_value(event, field) for field in TRACKED_FIELDS}
    payload["canonical_id"] = event.canonical_id
    serialized = json.dumps(payload, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha256(serialized.encode("utf-8")).hexdigest()[:16]


def derive_status(event: Event, now: datetime, closing_soon_hours: float = 72.0) -> Status:
    """Derive a deterministic status from deadline/start/result times."""
    if event.status == "cancelled":
        return "cancelled"
    deadline = event.deadline_at
    result = event.result_at
    start = event.start_at
    if deadline is not None and deadline <= now:
        return "ended"
    if result is not None and result <= now:
        return "ended"
    if deadline is not None and deadline <= now + timedelta(hours=closing_soon_hours):
        return "closing_soon"
    if deadline is not None and deadline > now:
        return "open"
    if start is not None and start <= now:
        return "open"  # currently running
    if event.status == "ended":
        return "ended"
    return "upcoming"


def normalized_title(title: str) -> str:
    text = _NOISE_PREFIX_RE.sub("", title or "")
    text = _NON_ALNUM_RE.sub(" ", text.casefold()).strip()
    return " ".join(text.split())


def _tokens(text: str) -> set[str]:
    cleaned = normalized_title(text)
    words = {token for token in cleaned.split() if len(token) >= 3}
    cjk = "".join(re.findall(r"[\u4e00-\u9fff]+", cleaned))
    bigrams = {cjk[i:i + 2] for i in range(len(cjk) - 1)}
    return words | bigrams


def token_jaccard(a: str, b: str) -> float:
    ta, tb = _tokens(a), _tokens(b)
    if not ta or not tb:
        return 0.0
    return len(ta & tb) / len(ta | tb)


def _track_signature(title: str) -> frozenset[str]:
    """Extract track/session qualifiers to avoid merging distinct sessions."""
    markers = {match.group(0).casefold().strip() for match in _TRACK_RE.finditer(title or "")}
    for match in _NUMERIC_SUFFIX_RE.finditer(title or ""):
        token = match.group(0).strip()
        if re.fullmatch(r"(?:#|v)?(?:19|20)\d{2}", token):
            continue  # years are part of the event name, not a track/session
        markers.add(token.casefold())
    return frozenset(markers)


def _start_day(event: Event) -> str | None:
    dt = event.start_at or event.deadline_at
    return dt.astimezone(timezone.utc).date().isoformat() if dt else None


def same_event_fuzzy(a: Event, b: Event) -> bool:
    """Conservative fuzzy match: normalized title + organizer + start date."""
    title_a, title_b = normalized_title(a.title), normalized_title(b.title)
    if not title_a or not title_b:
        return False
    # Distinct native IDs on the same platform explicitly identify distinct items.
    if (
        a.native_id and b.native_id
        and a.native_id != b.native_id
        and a.platform == b.platform
    ):
        return False
    sig_a, sig_b = _track_signature(a.title), _track_signature(b.title)
    if sig_a != sig_b:
        return False
    day_a, day_b = _start_day(a), _start_day(b)
    if day_a and day_b and day_a != day_b:
        return False
    tiers = [s.tier for s in a.sources] + [s.tier for s in b.sources]
    # Community posts often credit the poster rather than the event organizer.
    if a.organizer and b.organizer and not any(tier == "community" for tier in tiers):
        org_sim = max(
            _similarity(normalized_title(a.organizer), normalized_title(b.organizer)),
            token_jaccard(a.organizer, b.organizer),
        )
        if org_sim < 0.6:
            return False
    ratio = _similarity(title_a, title_b)
    jaccard = token_jaccard(a.title, b.title)
    same_url = a.normalized_url() is not None and a.normalized_url() == b.normalized_url()
    if same_url:
        return ratio >= 0.8 or jaccard >= 0.6
    # Different URLs require a tighter title match.
    threshold = 0.94 if (a.registration_url and b.registration_url) else 0.88
    return ratio >= threshold or jaccard >= 0.85


def _similarity(a: str, b: str) -> float:
    from difflib import SequenceMatcher
    return SequenceMatcher(None, a, b).ratio()


def merge_events(events: Iterable[Event], now: datetime | None = None, closing_soon_hours: float = 72.0) -> Event:
    """Merge multiple observations of the same canonical event by source tier."""
    ordered = sorted(
        events,
        key=lambda e: (-TIER_RANK.get(e.sources[0].tier if e.sources else "community", 1),
                       e.last_seen_at or datetime.min.replace(tzinfo=timezone.utc),
                       e.title),
    )
    primary = ordered[0]
    merged = primary.model_copy(deep=True)
    merged.sources = []
    merged.tags = []
    merged.native_id = None
    seen_sources: set[tuple[str, str]] = set()
    seen_tags: set[str] = set()
    native_ids: list[str] = []
    for event in ordered:
        if event.native_id and event.native_id not in native_ids:
            native_ids.append(event.native_id)
        for source in event.sources:
            key = (source.source, normalize_url(source.url) or source.url)
            if key not in seen_sources:
                seen_sources.add(key)
                merged.sources.append(source.model_copy(deep=True))
        for tag in event.tags:
            if tag and tag not in seen_tags:
                seen_tags.add(tag)
                merged.tags.append(tag)
        for field in ("title", "organizer", "prize", "timezone", "format", "location", "eligibility", "registration_url"):
            if getattr(merged, field, None) in (None, "", []) and getattr(event, field, None) not in (None, "", []):
                setattr(merged, field, getattr(event, field))
        for field in ("start_at", "deadline_at", "result_at"):
            if getattr(merged, field) is None and getattr(event, field) is not None:
                setattr(merged, field, getattr(event, field))
        if event.status == "cancelled":
            merged.status = "cancelled"
    merged.sources.sort(key=lambda s: (-TIER_RANK.get(s.tier, 1), s.source, s.url))
    merged.tags = sorted(seen_tags)
    preferred = next((nid for nid in native_ids if ":" in nid), None)
    merged.native_id = preferred or (native_ids[0] if native_ids else None)
    if not merged.canonical_id:
        merged.canonical_id = merged.native_id or url_identity(merged.normalized_url())
    merged.status = derive_status(merged, now or utc_now(), closing_soon_hours)
    merged.content_hash = content_hash(merged)
    return merged


def url_identity(normalized_url: str | None) -> str:
    if not normalized_url:
        return "unknown:none"
    digest = hashlib.sha256(normalized_url.encode("utf-8")).hexdigest()[:16]
    return f"url:{digest}"


def canonical_event_id(event: Event, alias_map: dict[str, str] | None = None) -> str:
    """Prefer native ID (devpost:12345), then alias table, then normalized URL hash."""
    keys = event.identity_keys()
    aliases = alias_map or {}
    for key in sorted(keys, key=lambda k: (0 if ":" in k and not k.startswith("url:") else 1, k)):
        if key in aliases:
            return aliases[key]
    preferred = next((k for k in sorted(keys) if ":" in k and not k.startswith("url:")), None)
    if preferred:
        return preferred
    return url_identity(event.normalized_url())


class Canonicalizer:
    """Cluster raw events into canonical events using URL, native ID, aliases, fuzzy fallback."""

    def __init__(self, alias_map: dict[str, str] | None = None, closing_soon_hours: float = 72.0):
        self.alias_map = dict(alias_map or {})
        self.closing_soon_hours = closing_soon_hours

    def canonicalize(self, events: Iterable[Event], now: datetime | None = None) -> list[Event]:
        moment = now or utc_now()
        clusters: list[list[Event]] = []
        for event in sorted(events, key=lambda e: (e.title, e.platform, e.canonical_id)):
            target = None
            keys = event.identity_keys()
            for cluster in clusters:
                if keys & set().union(*(member.identity_keys() for member in cluster)):
                    target = cluster
                    break
                if any(same_event_fuzzy(event, member) for member in cluster):
                    target = cluster
                    break
            if target is None:
                clusters.append([event])
            else:
                target.append(event)
        result = [merge_events(cluster, moment, self.closing_soon_hours) for cluster in clusters]
        for event in result:
            event.canonical_id = canonical_event_id(event, self.alias_map)
            event.content_hash = content_hash(event)
        result.sort(key=lambda e: (e.canonical_id, e.title))
        return result


def reminder_tier(event: Event, now: datetime, tiers: Iterable[int] = (72, 24)) -> int | None:
    """Return the most urgent T-Nh reminder window the event currently sits in."""
    if event.deadline_at is None or event.status in {"cancelled", "ended"}:
        return None
    remaining_hours = (event.deadline_at - now).total_seconds() / 3600
    if remaining_hours < 0:
        return None
    for tier in sorted(tiers):
        if remaining_hours <= tier:
            return tier
    return None
