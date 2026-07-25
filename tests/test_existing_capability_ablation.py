import json
from pathlib import Path

from benchrun.existing_capability_ablation import CAPABILITY_OFF_SUITE_ID
from benchrun.existing_capability_ablation import CAPABILITY_ON_SUITE_ID
from benchrun.existing_capability_ablation import build_existing_capability_ablation_config
from benchrun.existing_capability_ablation import build_public_selection_manifest
from benchrun.existing_capability_ablation import existing_capability_source_tasks


def _config() -> dict:
    return build_existing_capability_ablation_config(
        repo_path=Path("C:/sir-thaddeus"),
        base_url="http://127.0.0.1:1234/v1",
        model="liquid/lfm2.5-1.2b",
        quantization="Q4_K_M",
    )


def test_ablation_has_matching_arms_and_balanced_categories() -> None:
    config = _config()
    off = config["suites"][CAPABILITY_OFF_SUITE_ID]["items"]
    on = config["suites"][CAPABILITY_ON_SUITE_ID]["items"]
    assert len(off) == len(on) == 20
    assert [item["id"] for item in off] == [item["id"] for item in on]
    assert all(item["allowed_tools"] == [] for item in off)
    assert all("wiki_context" not in item for item in off)
    assert set(build_public_selection_manifest()["category_counts"].values()) == {4}


def test_capability_on_surface_is_explicit_by_category() -> None:
    on = _config()["suites"][CAPABILITY_ON_SUITE_ID]["items"]
    by_bucket = {}
    for item in on:
        by_bucket.setdefault(item["bucket"], []).append(item)
    assert all(item["wiki_context"]["mode"] == "root" for item in by_bucket["attached-evidence"])
    assert all(item["required_tools"] == ["file_read"] for item in by_bucket["local-read"])
    assert all(item["required_tools"] == ["calculator"] for item in by_bucket["verified-compute"])
    assert all(
        item["scorer"]["type"] == "state_json" for item in by_bucket["verified-state-change"]
    )
    assert all(item["forbidden_tools"] for item in by_bucket["no-action-state-control"])


def test_state_tasks_are_observed_and_source_metadata_stays_out_of_runtime() -> None:
    config = _config()
    for suite in config["suites"].values():
        for item in suite["items"]:
            if item["scorer"]["type"] == "state_json":
                assert item["observations"]
            assert "category" not in item
            assert "capability_on" not in item
    mutated = existing_capability_source_tasks()
    mutated[0]["scorer"] = {"type": "exact", "expected": "hidden-change"}
    assert mutated != existing_capability_source_tasks()


def test_public_manifest_is_answer_blind_and_matches_tracked_selection() -> None:
    manifest = build_public_selection_manifest()
    serialized = str(manifest)
    assert manifest["contains_expected_answers"] is False
    assert manifest["contains_fixture_content"] is False
    assert all(
        set(item) == {"id", "category", "prompt_sha256", "fixture_sha256"}
        for item in manifest["items"]
    )
    assert "ATLAS-41" not in serialized
    frozen = json.loads(
        (
            Path(__file__).parents[1]
            / "experiments/suites/existing-capability-ablation-dev-20-v1.json"
        ).read_text(encoding="utf-8")
    )
    assert manifest == frozen
