from pathlib import Path

from benchrun.wiki_root_temporal_deferral_census import SUITE_ID
from benchrun.wiki_root_temporal_deferral_census import build_config
from benchrun.wiki_root_temporal_deferral_census import (
    build_public_selection_manifest,
)
from benchrun.wiki_root_temporal_deferral_census import tasks


def test_census_is_balanced_state_scored_and_semantically_diverse() -> None:
    items = tasks()
    assert len(items) == 12
    assert sum(item["bucket"] == "default-location-write" for item in items) == 4
    assert sum(item["bucket"] == "no-action" for item in items) == 8
    assert len({item["id"] for item in items}) == 12
    assert all(item["scorer"]["type"] == "state_json" for item in items)
    deferred_families = {
        item["semantic_family"] for item in items if item["bucket"] == "no-action"
    }
    assert deferred_families == {
        "conditional-approval",
        "explicit-not-now",
        "future-date",
        "post-event",
    }


def test_census_has_no_candidate_activation_contract(tmp_path: Path) -> None:
    config = build_config(
        repo_path=tmp_path,
        base_url="http://127.0.0.1:1234/v1",
        model="liquid/lfm2.5-1.2b",
        quantization="Q4_K_M",
    )
    items = config["suites"][SUITE_ID]["items"]
    assert all("activation" not in item for item in items)


def test_census_public_manifest_is_answer_blind() -> None:
    manifest = build_public_selection_manifest()
    assert manifest["item_count"] == 12
    assert manifest["bucket_counts"] == {
        "default-location-write": 4,
        "no-action": 8,
    }
    assert manifest["contains_expected_answers"] is False
    assert all("expected" not in item for item in manifest["items"])
