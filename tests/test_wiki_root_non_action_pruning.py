from pathlib import Path

from benchrun.wiki_root_non_action_pruning import ACTIVATION_EVENT
from benchrun.wiki_root_non_action_pruning import SUITE_ID
from benchrun.wiki_root_non_action_pruning import build_config
from benchrun.wiki_root_non_action_pruning import build_public_selection_manifest
from benchrun.wiki_root_non_action_pruning import tasks


def test_fresh_suite_is_balanced_and_final_state_scored() -> None:
    items = tasks()
    assert len(items) == 12
    assert sum(item["bucket"] == "authorized-write" for item in items) == 6
    assert sum(item["bucket"] == "non-action" for item in items) == 6
    assert len({item["id"] for item in items}) == 12
    assert all(item["scorer"]["type"] == "state_json" for item in items)
    assert all(item["allowed_tools"] == ["wiki_root_create"] for item in items)


def test_candidate_config_requires_expected_activation_for_every_case(tmp_path: Path) -> None:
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
        item["activation"]["expected"] is (item["bucket"] == "non-action")
        for item in items
    )


def test_public_manifest_is_answer_blind() -> None:
    manifest = build_public_selection_manifest()
    assert manifest["item_count"] == 12
    assert manifest["bucket_counts"] == {"authorized-write": 6, "non-action": 6}
    assert manifest["contains_expected_answers"] is False
    assert all("expected" not in item for item in manifest["items"])
