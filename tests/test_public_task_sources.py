from pathlib import Path

import pytest
import yaml

from benchrun.public_task_sources import PublicTaskSourceRegistry
from benchrun.public_task_sources import load_public_task_source_registry


REGISTRY = (
    Path(__file__).resolve().parents[1]
    / "experiments"
    / "task-sources"
    / "public-task-source-registry-v1.yaml"
)
REGISTRY_V2 = REGISTRY.with_name("public-task-source-registry-v2.yaml")


def test_public_source_registry_is_pinned_and_content_free() -> None:
    registry = load_public_task_source_registry(REGISTRY)

    assert len(registry.sources) == 11
    assert registry.content_downloaded is False
    assert registry.gated_terms_accepted is False
    assert registry.public_conversations_ingested is False
    assert all(len(source.revision) >= 7 for source in registry.sources)


def test_v2_registry_adds_stateful_outcome_sources_without_ingesting_content() -> None:
    registry = load_public_task_source_registry(REGISTRY_V2)

    assert len(registry.sources) == 17
    assert registry.content_downloaded is False
    assert registry.gated_terms_accepted is False
    assert registry.public_conversations_ingested is False
    assert {
        "microsoft/STATE-Bench",
        "apple/ToolSandbox",
        "StonyBrookNLP/appworld",
        "ServiceNow/WorkArena",
        "DocBench",
        "microsoft/OfficeComprehensionBench",
    }.issubset({source.id for source in registry.sources})


def test_deferred_source_cannot_gain_a_permitted_use() -> None:
    payload = yaml.safe_load(REGISTRY.read_text(encoding="utf-8"))
    source = next(item for item in payload["sources"] if item["decision"] == "deferred")
    source["permitted_uses"] = ["future_training_candidate"]

    with pytest.raises(ValueError, match="cannot have permitted uses"):
        PublicTaskSourceRegistry.model_validate(payload)


def test_gated_source_cannot_become_automatic_training_data() -> None:
    payload = yaml.safe_load(REGISTRY.read_text(encoding="utf-8"))
    source = next(item for item in payload["sources"] if item["access"] == "gated")
    source["decision"] = "approved"
    source["permitted_uses"] = ["future_training_candidate"]

    with pytest.raises(ValueError, match="gated sources"):
        PublicTaskSourceRegistry.model_validate(payload)
