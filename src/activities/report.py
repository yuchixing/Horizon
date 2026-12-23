"""Deterministic incremental Markdown report and JSON feed (zero AI)."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
import json
from pathlib import Path
from typing import Iterable

from .._file_utils import _atomic_write_text
from .model import Event, FieldChange, iso_utc, reminder_tier
from .store import EventStore


@dataclass
class EmittedItem:
    event: Event
    reasons: list[str]
    changes: list[FieldChange] = field(default_factory=list)
    reminder_tier: int | None = None

    def to_dict(self) -> dict:
        return {
            "reasons": self.reasons,
            "changes": [c.__dict__ for c in self.changes],
            "reminder_tier": self.reminder_tier,
            "event": self.event.model_dump(mode="json"),
        }


@dataclass
class RunReport:
    label: str
    generated_at: str
    hours: int
    baseline: bool
    source_status: dict[str, str]
    events_seen: int
    items: list[EmittedItem] = field(default_factory=list)

    def to_feed(self) -> dict:
        return {
            "schema_version": 1,
            "label": self.label,
            "generated_at": self.generated_at,
            "hours": self.hours,
            "baseline": self.baseline,
            "source_status": dict(sorted(self.source_status.items())),
            "events_seen": self.events_seen,
            "emitted": len(self.items),
            "items": [item.to_dict() for item in self.items],
        }

    def to_markdown(self) -> str:
        status_text = ", ".join(f"{k}={v}" for k, v in sorted(self.source_status.items())) or "none"
        lines = [
            f"# {self.label} 活动增量报告",
            "",
            f"- 生成时间: {self.generated_at}",
            f"- 回溯窗口: 最近 {self.hours} 小时",
            f"- 模式: {'冷启动基线（仅记录状态）' if self.baseline else '增量'}",
            f"- 采集事件数: {self.events_seen}",
            f"- 来源状态: {status_text}",
            "",
        ]
        if not self.items:
            lines.append("本次无增量活动。" if not self.baseline else "基线状态已记录，未推送历史活动。")
            return "\n".join(lines) + "\n"
        groups: dict[tuple[str, str], list[EmittedItem]] = {}
        for item in self.items:
            platform = item.event.platform or "other"
            tag = item.event.tags[0] if item.event.tags else "general"
            groups.setdefault((platform, tag), []).append(item)
        for (platform, tag), group in sorted(groups.items()):
            lines.append(f"## {platform} / {tag}")
            lines.append("")
            for item in sorted(group, key=_item_sort_key):
                event = item.event
                badges = " ".join(f"[{reason}]" for reason in item.reasons)
                if item.reminder_tier:
                    badges += f" [T-{item.reminder_tier}h 提醒]"
                lines.append(f"### {event.title} {badges}".rstrip())
                lines.append("")
                lines.append(f"- 组织方: {event.organizer or '—'}")
                lines.append(f"- 状态: {event.status}")
                if event.prize and (event.prize.raw or event.prize.amount is not None):
                    lines.append(f"- 奖金: {event.prize.raw or f'{event.prize.amount} {event.prize.currency or ''}'}")
                if event.start_at:
                    lines.append(f"- 开始: {iso_utc(event.start_at)}")
                if event.deadline_at:
                    lines.append(f"- 截止: {iso_utc(event.deadline_at)}")
                if event.result_at:
                    lines.append(f"- 结果/结束: {iso_utc(event.result_at)}")
                if event.format or event.location:
                    lines.append(f"- 形式/地点: {event.format or '—'} / {event.location or '—'}")
                if event.eligibility:
                    lines.append(f"- 参赛资格: {event.eligibility}")
                if event.registration_url:
                    lines.append(f"- 报名链接: {event.registration_url}")
                if event.tags:
                    lines.append(f"- 标签: {', '.join(event.tags)}")
                if item.changes:
                    for change in item.changes:
                        old = change.old_value or "—"
                        new = change.new_value or "—"
                        lines.append(f"- 字段变更 `{change.field}`: {old} → {new}")
                if event.sources:
                    src = "; ".join(
                        f"{s.source} ({s.tier}) {s.url}" for s in event.sources
                    )
                    lines.append(f"- 来源: {src}")
                lines.append("")
        return "\n".join(lines).rstrip() + "\n"


def _item_sort_key(item: EmittedItem) -> tuple:
    event = item.event
    return (
        event.deadline_at or datetime.max.replace(tzinfo=timezone.utc),
        event.title.casefold(),
        event.canonical_id,
    )


def build_report(
    events: Iterable[Event],
    store: EventStore,
    now: datetime,
    *,
    label: str,
    hours: int,
    baseline: bool,
    source_status: dict[str, str],
    tiers: Iterable[int] = (72, 24),
) -> RunReport:
    """Persist canonical state and compute incremental emission set."""
    ordered = sorted(events, key=lambda e: (e.canonical_id, e.title))
    report = RunReport(
        label=label,
        generated_at=iso_utc(now) or "",
        hours=hours,
        baseline=baseline,
        source_status=dict(sorted(source_status.items())),
        events_seen=len(ordered),
    )
    for event in ordered:
        stored, changes, is_new = store.upsert_event(event, now=now)
        if baseline:
            # Pre-mark reminders already active so the first incremental run does not blast.
            tier = reminder_tier(stored, now, tiers)
            if tier is not None:
                store.record_reminder(stored.canonical_id, tier, now=now)
            continue
        reasons: list[str] = []
        if is_new:
            reasons.append("new")
        elif changes:
            reasons.append("changed")
        tier = reminder_tier(stored, now, tiers)
        if tier is not None and not store.has_reminder(stored.canonical_id, tier):
            reasons.append("closing_soon")
            store.record_reminder(stored.canonical_id, tier, now=now)
        if reasons:
            report.items.append(EmittedItem(stored, reasons, changes, tier))
    report.items.sort(key=_item_sort_key)
    return report


def write_report(data_dir: Path, report: RunReport) -> dict[str, Path]:
    """Write deterministic Markdown (timestamped + latest) and JSON feed atomically."""
    out_dir = Path(data_dir) / "activities"
    out_dir.mkdir(parents=True, exist_ok=True)
    stamp = report.generated_at.replace(":", "").replace("-", "")
    md_path = out_dir / f"report-{stamp}.md"
    latest_md = out_dir / "latest.md"
    feed_path = out_dir / "events.json"
    markdown = report.to_markdown()
    feed = json.dumps(report.to_feed(), ensure_ascii=False, indent=2, sort_keys=True) + "\n"
    _atomic_write_text(md_path, markdown)
    _atomic_write_text(latest_md, markdown)
    _atomic_write_text(feed_path, feed)
    return {"markdown": md_path, "latest": latest_md, "feed": feed_path}
