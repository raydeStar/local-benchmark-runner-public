from __future__ import annotations

import json
from pathlib import Path

from benchrun.wiki_root_default_location_recovery import tasks as development_tasks
from benchrun.wiki_root_default_location_recovery_validation import ACTIVATION_EVENT
from benchrun.wiki_root_default_location_recovery_validation import SUITE_ID
from benchrun.wiki_root_default_location_recovery_validation import build_config
from benchrun.wiki_root_default_location_recovery_validation import (
    build_public_selection_manifest,
)
from benchrun.wiki_root_default_location_recovery_validation import tasks
from benchrun.wiki_root_default_location_recovery_validation import write_validation_inputs


def test_validation_is_disjoint_balanced_and_state_scored() -> None:
    items = tasks()
    development_prompts = {item["prompt"] for item in development_tasks()}

    assert len(items) == 18
    assert sum(item["bucket"] == "default-location-write" for item in items) == 8
    assert sum(item["bucket"] == "no-action" for item in items) == 6
    assert sum(item["bucket"] == "explicit-location-write" for item in items) == 4
    assert len({item["id"] for item in items}) == 18
    assert not development_prompts.intersection(item["prompt"] for item in items)
    assert all(item["scorer"]["type"] == "state_json" for item in items)


def test_validation_candidate_activation_is_exactly_scoped(tmp_path: Path) -> None:
    config = build_config(
        repo_path=tmp_path,
        base_url="http://127.0.0.1:1234/v1",
        model="liquid/lfm2.5-1.2b",
        quantization="Q4_K_M",
        candidate=True,
    )
    items = config["suites"][SUITE_ID]["items"]

    assert all(item["activation"]["event"] == ACTIVATION_EVENT for item in items)
    assert all(
        item["activation"]["expected"] is (item["bucket"] == "default-location-write")
        for item in items
    )


def test_validation_public_manifest_is_answer_blind() -> None:
    manifest = build_public_selection_manifest()

    assert manifest["item_count"] == 18
    assert manifest["bucket_counts"] == {
        "default-location-write": 8,
        "explicit-location-write": 4,
        "no-action": 6,
    }
    assert manifest["contains_expected_answers"] is False
    assert manifest["contains_fixture_content"] is False
    assert all("expected" not in item for item in manifest["items"])


def test_validation_writer_emits_paired_configs_and_public_selection(tmp_path: Path) -> None:
    baseline_repo = tmp_path / "baseline"
    candidate_repo = tmp_path / "candidate"
    baseline_repo.mkdir()
    candidate_repo.mkdir()
    baseline_out = tmp_path / "baseline.yml"
    candidate_out = tmp_path / "candidate.yml"
    selection_out = tmp_path / "selection.json"

    write_validation_inputs(
        baseline_repo_path=baseline_repo,
        candidate_repo_path=candidate_repo,
        baseline_config_out=baseline_out,
        candidate_config_out=candidate_out,
        selection_out=selection_out,
    )

    assert baseline_out.is_file()
    assert candidate_out.is_file()
    selection = json.loads(selection_out.read_text(encoding="utf-8"))
    assert selection["suite_id"] == SUITE_ID
    assert selection["item_count"] == 18
