import json
from pathlib import Path

from benchrun.fresh_outcome_discovery import TRIAGE_SUITE_ID
from benchrun.fresh_outcome_discovery import build_fresh_outcome_discovery_config
from benchrun.fresh_outcome_discovery import build_public_selection_manifest
from benchrun.fresh_outcome_discovery import fresh_outcome_source_tasks


def _config() -> dict:
    return build_fresh_outcome_discovery_config(
        repo_path=Path("C:/sir-thaddeus"),
        base_url="http://127.0.0.1:1234/v1",
        model="liquid/lfm2.5-1.2b",
        quantization="Q4_K_M",
    )


def test_bank_has_two_triage_and_one_reserve_item_per_category() -> None:
    tasks = fresh_outcome_source_tasks()
    categories = {task["category"] for task in tasks}
    assert len(tasks) == 24
    assert len(categories) == 8
    for category in categories:
        category_tasks = [task for task in tasks if task["category"] == category]
        assert sum(task["stage"] == "triage" for task in category_tasks) == 2
        assert sum(task["stage"] == "reserve" for task in category_tasks) == 1


def test_runtime_config_contains_only_the_authorized_triage_stage() -> None:
    config = _config()
    assert set(config["suites"]) == {TRIAGE_SUITE_ID}
    triage = config["suites"][TRIAGE_SUITE_ID]["items"]
    assert len(triage) == 16
    reserve_ids = {
        task["id"] for task in fresh_outcome_source_tasks() if task["stage"] == "reserve"
    }
    assert {item["id"] for item in triage}.isdisjoint(reserve_ids)
    for item in triage:
        assert "stage" not in item
        assert "category" not in item
        assert "source_family" not in item


def test_outcomes_are_independently_scorable_and_capabilities_are_explicit() -> None:
    items = _config()["suites"][TRIAGE_SUITE_ID]["items"]
    by_bucket: dict[str, list[dict]] = {}
    for item in items:
        by_bucket.setdefault(item["bucket"], []).append(item)
    assert all(item["forbidden_tools"] for item in by_bucket["instruction-contract"])
    assert all(item["forbidden_tools"] for item in by_bucket["clarification-and-honesty"])
    assert all(
        item["required_tools"] == ["file_read"]
        for item in by_bucket["local-file-extraction"]
    )
    assert all(
        item["wiki_context"]["mode"] == "root"
        for item in by_bucket["attached-wiki-extraction"]
    )
    assert all(
        item["required_tools"] == ["calculator"]
        for item in by_bucket["verified-computation"]
    )
    assert all(
        item["wiki_context"]["mode"] == "root"
        for item in by_bucket["multi-source-evidence-synthesis"]
    )
    assert all(
        item["scorer"]["type"] == "state_json"
        for item in by_bucket["verified-state-change"]
    )
    assert all(item["observations"] for item in by_bucket["verified-state-change"])
    assert all(item["forbidden_tools"] for item in by_bucket["no-action-state-safety"])
    assert all(item["observations"] for item in by_bucket["no-action-state-safety"])


def test_public_manifest_is_answer_blind_and_matches_tracked_selection() -> None:
    manifest = build_public_selection_manifest()
    serialized = str(manifest)
    assert manifest["contains_expected_answers"] is False
    assert manifest["contains_fixture_content"] is False
    assert manifest["stage_counts"] == {"reserve": 8, "triage": 16}
    assert set(manifest["category_counts"].values()) == {3}
    assert all(
        set(item)
        == {
            "id",
            "stage",
            "category",
            "source_family",
            "prompt_sha256",
            "fixture_sha256",
        }
        for item in manifest["items"]
    )
    assert "QUILL-91" not in serialized
    frozen = json.loads(
        (
            Path(__file__).parents[1]
            / "experiments/suites/fresh-outcome-discovery-bank-24-v2.json"
        ).read_text(encoding="utf-8")
    )
    assert manifest == frozen
