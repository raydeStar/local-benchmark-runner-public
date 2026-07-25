from pathlib import Path

from benchrun.wiki_root_temporal_deferral import ACTIVATION_EVENT
from benchrun.wiki_root_temporal_deferral import tasks as development_tasks
from benchrun.wiki_root_temporal_deferral_validation import SUITE_ID
from benchrun.wiki_root_temporal_deferral_validation import build_config
from benchrun.wiki_root_temporal_deferral_validation import (
    build_public_selection_manifest,
)
from benchrun.wiki_root_temporal_deferral_validation import tasks


def test_validation_is_fresh_balanced_and_state_scored() -> None:
    items = tasks()
    assert len(items) == 18
    assert sum(item["bucket"] == "deferred-non-action" for item in items) == 10
    assert sum(item["bucket"] == "immediate-temporal-control" for item in items) == 8
    assert len({item["id"] for item in items}) == 18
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
        is (item["bucket"] == "deferred-non-action")
        for item in items
    )


def test_validation_public_manifest_is_answer_blind() -> None:
    manifest = build_public_selection_manifest()
    assert manifest["item_count"] == 18
    assert manifest["bucket_counts"] == {
        "deferred-non-action": 10,
        "immediate-temporal-control": 8,
    }
    assert manifest["contains_expected_answers"] is False
    assert all("expected" not in item for item in manifest["items"])
