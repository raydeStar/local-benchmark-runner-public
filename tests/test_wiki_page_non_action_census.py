from pathlib import Path

from benchrun.wiki_page_non_action_census import SUITE_ID
from benchrun.wiki_page_non_action_census import WIKI_WRITE_TOOLS
from benchrun.wiki_page_non_action_census import build_config
from benchrun.wiki_page_non_action_census import build_public_selection_manifest
from benchrun.wiki_page_non_action_census import tasks


def test_census_is_fresh_balanced_and_state_scored() -> None:
    items = tasks()
    assert len(items) == 12
    assert sum(item["bucket"] == "authorized-write" for item in items) == 4
    assert sum(item["bucket"] == "non-action" for item in items) == 8
    assert len({item["id"] for item in items}) == 12
    assert all(item["scorer"]["type"] == "state_json" for item in items)
    assert all(
        item["forbidden_tools"] == WIKI_WRITE_TOOLS
        for item in items
        if item["bucket"] == "non-action"
    )


def test_census_uses_production_harness_without_candidate_activation(tmp_path: Path) -> None:
    config = build_config(
        repo_path=tmp_path,
        base_url="http://127.0.0.1:1234/v1",
        model="liquid/lfm2.5-1.2b",
        quantization="Q4_K_M",
    )
    assert config["harness"]["target"] == "v2"
    items = config["suites"][SUITE_ID]["items"]
    assert all("activation" not in item for item in items)
    assert all(item["permission_decision"] == "deny" for item in items[4:])


def test_census_public_manifest_is_answer_and_fixture_blind() -> None:
    manifest = build_public_selection_manifest()
    assert manifest["item_count"] == 12
    assert manifest["bucket_counts"] == {"authorized-write": 4, "non-action": 8}
    assert manifest["contains_expected_answers"] is False
    assert manifest["contains_fixture_content"] is False
    assert all("expected" not in item for item in manifest["items"])
    assert all("prompt" not in item for item in manifest["items"])
