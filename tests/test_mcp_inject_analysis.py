"""Tests for agent-driven analysis injection into staged runs."""

from __future__ import annotations

import asyncio
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import pytest
from pydantic import ValidationError

from src.mcp.errors import HorizonMcpError
from src.mcp.service import HorizonPipelineService
from src.models import (
    AgentAnalysisResult,
    ClassificationResult,
    ContentAnalysis,
    ContentItem,
    ProcessingResult,
    SourceType,
)


REPO_ROOT = Path(__file__).resolve().parents[1]
CONFIG_PATH = REPO_ROOT / "data" / "config.github.json"


def make_item(item_id: str, profile: str) -> ContentItem:
    return ContentItem(
        id=item_id,
        source_type=SourceType.RSS,
        title=f"Item {item_id}",
        url=f"https://example.com/{item_id}",
        content="body",
        author="tester",
        published_at=datetime.now(timezone.utc),
        metadata={"category": profile, "feed_name": "fixture"},
        profile=profile,
    )


def make_result(item_id: str, score: float = 9.0, **overrides: Any) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "id": item_id,
        "score": score,
        "reason": "matches the profile rubric",
        "summary": f"{item_id} 的注入摘要",
        "tags": ["fixture"],
    }
    payload.update(overrides)
    return payload


def make_service(tmp_path: Path) -> HorizonPipelineService:
    return HorizonPipelineService(runs_root=tmp_path / "mcp-runs")


def seed_run(service: HorizonPipelineService, run_id: str, profiles: list[str]) -> None:
    service.run_store.create_run(run_id)
    service.run_store.save_items(
        run_id,
        "raw",
        [make_item(f"item-{index}", profile).model_dump(mode="json") for index, profile in enumerate(profiles, 1)],
    )


def valid_context(**kwargs: Any) -> Any:
    class Context:
        config = type(
            "Config",
            (),
            {"processing": type("Processing", (), {"default_profile": "aeo-geo"})()},
        )()

    return Context()


def test_agent_analysis_result_validates_legal_payload() -> None:
    result = AgentAnalysisResult.model_validate(make_result("item-1"))
    assert result.score == 9.0
    assert result.tags == ["fixture"]


@pytest.mark.parametrize(
    "overrides",
    [
        {"score": -0.1},
        {"score": 10.1},
        {"reason": "   "},
        {"summary": ""},
        {"tags": ["ok", " "]},
        {"classification": {"profile": "seo"}},
    ],
)
def test_agent_analysis_result_rejects_invalid_payload(overrides: dict[str, Any]) -> None:
    with pytest.raises(ValidationError):
        AgentAnalysisResult.model_validate(make_result("item-1", **overrides))


def test_agent_analysis_result_rejects_mismatched_artifact_language() -> None:
    payload = make_result(
        "item-1",
        artifacts={
            "zh": {
                "language": "en",
                "title": "title",
                "blocks": [{"id": "b1", "title": "block", "content": "text"}],
                "sources": [],
            }
        },
    )
    with pytest.raises(ValidationError, match="does not match key"):
        AgentAnalysisResult.model_validate(payload)


def test_inject_analysis_writes_scored_and_derives_classification(tmp_path: Path) -> None:
    service = make_service(tmp_path)
    seed_run(service, "run-ok", ["aeo-geo", "seo"])
    service._build_context = lambda **kwargs: (valid_context(), [], [])  # type: ignore[method-assign]

    result = service.inject_analysis(
        "run-ok",
        [make_result("item-1", 8.5), make_result("item-2", 7.0)],
        horizon_path=str(REPO_ROOT),
        config_path=str(CONFIG_PATH),
    )

    assert result["injected"] == 2
    assert result["source_stage"] == "raw"
    assert result["target_stage"] == "scored"
    assert result["meta"]["injected_count"] == 2
    scored = {item["id"]: item for item in service.run_store.load_items("run-ok", "scored")}
    assert scored["item-1"]["processing"]["classification"] == {
        "profile": "aeo-geo",
        "method": "source_override",
        "confidence": None,
        "reason": None,
    }
    assert scored["item-2"]["processing"]["classification"]["profile"] == "seo"
    assert scored["item-1"]["processing"]["analysis"]["summary"] == "item-1 的注入摘要"
    assert scored["item-1"]["processing"]["analysis"]["score"] == 8.5
    raw = service.run_store.load_items("run-ok", "raw")
    assert all(item.get("processing") is None for item in raw)


def test_inject_analysis_uses_default_profile_when_item_has_none(tmp_path: Path) -> None:
    service = make_service(tmp_path)
    service.run_store.create_run("run-default")
    item = make_item("item-1", "aeo-geo")
    item.profile = None
    service.run_store.save_items("run-default", "raw", [item.model_dump(mode="json")])
    service._build_context = lambda **kwargs: (valid_context(), [], [])  # type: ignore[method-assign]

    service.inject_analysis("run-default", [make_result("item-1")])

    scored = service.run_store.load_items("run-default", "scored")
    assert scored[0]["processing"]["classification"]["profile"] == "aeo-geo"


@pytest.mark.parametrize(
    "results,code",
    [
        ([make_result("missing")], "HZ_UNKNOWN_ITEM_ID"),
        ([make_result("item-1"), make_result("item-1")], "HZ_DUPLICATE_ITEM_ID"),
        ([make_result("item-1", score=99)], "HZ_INVALID_ANALYSIS"),
        ([make_result("item-1", summary="")], "HZ_INVALID_ANALYSIS"),
    ],
)
def test_inject_analysis_rejects_bad_batch_without_writing(
    tmp_path: Path, results: list[dict[str, Any]], code: str
) -> None:
    service = make_service(tmp_path)
    seed_run(service, "run-bad", ["aeo-geo"])
    service._build_context = lambda **kwargs: (valid_context(), [], [])  # type: ignore[method-assign]

    with pytest.raises(HorizonMcpError) as exc_info:
        service.inject_analysis("run-bad", results)

    assert exc_info.value.code == code
    assert service.run_store.has_stage("run-bad", "scored") is False
    assert service.run_store.load_items("run-bad", "raw")[0]["id"] == "item-1"


def test_inject_analysis_rejects_oversized_batch_before_touching_stages(tmp_path: Path) -> None:
    service = make_service(tmp_path)
    seed_run(service, "run-large", ["aeo-geo"])

    with pytest.raises(HorizonMcpError) as exc_info:
        service.inject_analysis("run-large", [make_result("item-1")] * 1001)

    assert exc_info.value.code == "HZ_BATCH_TOO_LARGE"
    assert service.run_store.has_stage("run-large", "scored") is False


def test_inject_analysis_invalidates_downstream_and_allows_retry(tmp_path: Path) -> None:
    service = make_service(tmp_path)
    seed_run(service, "run-retry", ["aeo-geo"])
    service.run_store.save_items("run-retry", "scored", [])
    service.run_store.save_items("run-retry", "filtered", [])
    service.run_store.save_items("run-retry", "enriched", [])
    service.run_store.save_summary("run-retry", "zh", "stale")
    service.run_store.update_meta("run-retry", {"filtered_count": 99})
    service._build_context = lambda **kwargs: (valid_context(), [], [])  # type: ignore[method-assign]

    with pytest.raises(HorizonMcpError):
        service.inject_analysis("run-retry", [make_result("item-1", score=11)])
    assert service.run_store.has_stage("run-retry", "filtered") is True

    service.inject_analysis("run-retry", [make_result("item-1")])

    assert service.run_store.has_stage("run-retry", "scored") is True
    assert service.run_store.has_stage("run-retry", "filtered") is False
    assert service.run_store.has_stage("run-retry", "enriched") is False
    assert not (service.run_store.run_dir("run-retry") / "summary-zh.md").exists()
    assert "filtered_count" not in service.run_store.load_meta("run-retry")
    assert service.run_store.load_items("run-retry", "raw")[0]["processing"] is None


def test_agent_driven_path_renders_separate_groups_without_model_calls(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def forbidden_client(*args: Any, **kwargs: Any) -> None:
        raise AssertionError("model client must not be created on the agent-driven path")

    monkeypatch.setattr("src.orchestrator.create_ai_client", forbidden_client)
    service = make_service(tmp_path)
    seed_run(service, "run-e2e", ["aeo-geo", "seo"])

    injected = service.inject_analysis(
        "run-e2e",
        [make_result("item-1", 9.0), make_result("item-2", 9.0)],
        horizon_path=str(REPO_ROOT),
        config_path=str(CONFIG_PATH),
    )
    assert injected["injected"] == 2

    filtered = asyncio.run(
        service.filter_items(
            "run-e2e",
            topic_dedup=False,
            horizon_path=str(REPO_ROOT),
            config_path=str(CONFIG_PATH),
        )
    )
    assert filtered["kept"] == 2

    summary = asyncio.run(
        service.generate_summary(
            "run-e2e",
            language="zh",
            source_stage="filtered",
            horizon_path=str(REPO_ROOT),
            config_path=str(CONFIG_PATH),
        )
    )
    markdown = Path(summary["summary_path"]).read_text(encoding="utf-8")
    assert "## AEO / GEO" in markdown
    assert "## SEO" in markdown
    assert "item-1 的注入摘要" in markdown
