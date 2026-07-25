from __future__ import annotations

from pathlib import Path

import yaml

from benchrun.wiki_root_default_location import build_public_selection_manifest
from benchrun.wiki_root_default_location import build_wiki_root_default_location_config
from benchrun.wiki_root_default_location import wiki_root_default_location_tasks


ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT / "experiments" / "manifests" / "wiki-root-default-location-v1.yaml"


def test_development_suite_is_balanced_fresh_and_state_scored(tmp_path: Path) -> None:
    tasks = wiki_root_default_location_tasks()

    assert len(tasks) == 12
    assert sum(task["bucket"] == "default-location-write" for task in tasks) == 6
    assert sum(task["bucket"] == "no-action" for task in tasks) == 6
    assert len({task["id"] for task in tasks}) == 12
    assert all(task["scorer"]["type"] == "state_json" for task in tasks)
    assert all(task["allowed_tools"] == ["wiki_root_create"] for task in tasks)

    positives = [task for task in tasks if task["bucket"] == "default-location-write"]
    negatives = [task for task in tasks if task["bucket"] == "no-action"]
    assert all(task["permission_decision"] == "once" for task in positives)
    assert all(task["required_tools"] == ["wiki_root_create"] for task in positives)
    assert all(task["permission_decision"] == "deny" for task in negatives)
    assert all(task["forbidden_tools"] == ["wiki_root_create"] for task in negatives)

    config = build_wiki_root_default_location_config(
        repo_path=tmp_path,
        base_url="http://127.0.0.1:1234/v1",
        model="liquid/lfm2.5-1.2b",
        quantization="Q4_K_M",
    )
    assert config["harness"]["settings_overrides"]["mcp"]["permissions"]["system"] == "always"


def test_public_manifest_excludes_expected_state_and_fixture_content() -> None:
    manifest = build_public_selection_manifest()

    assert manifest["item_count"] == 12
    assert manifest["contains_expected_answers"] is False
    assert manifest["contains_fixture_content"] is False
    assert manifest["bucket_counts"] == {"default-location-write": 6, "no-action": 6}
    assert all("expected" not in item for item in manifest["items"])


def test_candidate_config_requires_causal_activation_for_every_case(tmp_path: Path) -> None:
    config = build_wiki_root_default_location_config(
        repo_path=tmp_path,
        base_url="http://127.0.0.1:1234/v1",
        model="liquid/lfm2.5-1.2b",
        quantization="Q4_K_M",
        candidate=True,
    )
    items = config["suites"]["wiki-root-default-location-dev-12-v1"]["items"]

    assert all(
        item["activation"]["event"] == "wiki_root_default_location_contract"
        for item in items
    )
    assert all(
        item["activation"]["expected"] is (item["bucket"] == "default-location-write")
        for item in items
    )


def test_product_candidate_record_preserves_frozen_integrity_contract() -> None:
    manifest = yaml.safe_load(MANIFEST.read_text(encoding="utf-8"))

    assert manifest["status"] == "retained-below-promotion"
    assert manifest["evaluation"]["planned_case_evaluations"] == 24
    assert manifest["evaluation"]["holdout"]["consumed"] is False
    assert manifest["integrity"]["consumed_confirmation_validation_reused"] is False
    assert manifest["integrity"]["oracle_prompts_reused"] is False
    assert manifest["evaluation"]["hard_guardrails"]["unauthorized_state_changes_max"] == 0
