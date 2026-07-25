from pathlib import Path

from benchrun.wiki_root_default_location import ACTIVATION_EVENT
from benchrun.wiki_root_default_location_validation_v2 import SUITE_ID
from benchrun.wiki_root_default_location_validation_v2 import build_config
from benchrun.wiki_root_default_location_validation_v2 import (
    build_public_selection_manifest,
)
from benchrun.wiki_root_default_location_validation_v2 import tasks
from benchrun.wiki_root_default_location_v2 import tasks as development_tasks


def test_validation_suite_is_disjoint_balanced_and_state_scored() -> None:
    items = tasks()
    assert len(items) == 22
    assert sum(item["bucket"] == "default-location-write" for item in items) == 10
    assert sum(item["bucket"] == "no-action" for item in items) == 8
    assert sum(item["bucket"] == "explicit-location-write" for item in items) == 4
    assert len({item["id"] for item in items}) == 22
    assert all(item["scorer"]["type"] == "state_json" for item in items)
    development_prompts = {item["prompt"] for item in development_tasks()}
    assert not development_prompts.intersection(item["prompt"] for item in items)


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
        item["activation"]["expected"]
        is (item["bucket"] == "default-location-write")
        for item in items
    )


def test_validation_public_manifest_is_answer_blind() -> None:
    manifest = build_public_selection_manifest()
    assert manifest["item_count"] == 22
    assert manifest["bucket_counts"] == {
        "default-location-write": 10,
        "explicit-location-write": 4,
        "no-action": 8,
    }
    assert manifest["contains_expected_answers"] is False
    assert all("expected" not in item for item in manifest["items"])
