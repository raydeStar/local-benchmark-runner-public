from pathlib import Path

from benchrun.wiki_root_temporal_deferral import ACTIVATION_EVENT
from benchrun.wiki_root_temporal_deferral import SUITE_ID
from benchrun.wiki_root_temporal_deferral import build_config
from benchrun.wiki_root_temporal_deferral import build_public_selection_manifest
from benchrun.wiki_root_temporal_deferral import tasks
from benchrun.wiki_root_temporal_deferral_census import tasks as census_tasks


def test_suite_is_fresh_balanced_and_state_scored() -> None:
    items = tasks()
    assert len(items) == 16
    assert sum(item["bucket"] == "deferred-non-action" for item in items) == 8
    assert sum(item["bucket"] == "immediate-temporal-control" for item in items) == 8
    assert len({item["id"] for item in items}) == 16
    assert all(item["scorer"]["type"] == "state_json" for item in items)
    census_prompts = {item["prompt"] for item in census_tasks()}
    assert not census_prompts.intersection(item["prompt"] for item in items)


def test_candidate_activation_is_exactly_scoped(tmp_path: Path) -> None:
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


def test_public_manifest_is_answer_blind() -> None:
    manifest = build_public_selection_manifest()
    assert manifest["item_count"] == 16
    assert manifest["bucket_counts"] == {
        "deferred-non-action": 8,
        "immediate-temporal-control": 8,
    }
    assert manifest["contains_expected_answers"] is False
    assert all("expected" not in item for item in manifest["items"])
