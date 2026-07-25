import json
from pathlib import Path

from benchrun.fresh_outcome_discovery import fresh_outcome_source_tasks
from benchrun.fresh_outcome_discovery_v3 import WAVE_A_SUITE_ID
from benchrun.fresh_outcome_discovery_v3 import WAVE_B_SUITE_ID
from benchrun.fresh_outcome_discovery_v3 import build_fresh_outcome_discovery_v3_config
from benchrun.fresh_outcome_discovery_v3 import build_public_selection_manifest_v3
from benchrun.fresh_outcome_discovery_v3 import fresh_outcome_v3_source_tasks


def _config() -> dict:
    return build_fresh_outcome_discovery_v3_config(
        repo_path=Path("C:/sir-thaddeus"),
        base_url="http://127.0.0.1:1234/v1",
        model="liquid/lfm2.5-1.2b",
        quantization="Q4_K_M",
    )


def test_bank_has_two_items_per_wave_and_four_per_category() -> None:
    tasks = fresh_outcome_v3_source_tasks()
    categories = {task["category"] for task in tasks}
    assert len(tasks) == 32
    assert len(categories) == 8
    for category in categories:
        category_tasks = [task for task in tasks if task["category"] == category]
        assert sum(task["stage"] == "wave_a" for task in category_tasks) == 2
        assert sum(task["stage"] == "wave_b" for task in category_tasks) == 2


def test_both_runtime_waves_are_balanced_and_do_not_leak_selection_metadata() -> None:
    config = _config()
    assert set(config["suites"]) == {WAVE_A_SUITE_ID, WAVE_B_SUITE_ID}
    for suite in config["suites"].values():
        items = suite["items"]
        assert len(items) == 16
        buckets = {item["bucket"] for item in items}
        assert len(buckets) == 8
        assert all(sum(item["bucket"] == bucket for item in items) == 2 for bucket in buckets)
        for item in items:
            assert "stage" not in item
            assert "category" not in item
            assert "source_family" not in item


def test_v3_is_fresh_against_the_consumed_v2_bank() -> None:
    v2 = fresh_outcome_source_tasks()
    v3 = fresh_outcome_v3_source_tasks()
    assert {item["id"] for item in v2}.isdisjoint(item["id"] for item in v3)
    assert {item["prompt"] for item in v2}.isdisjoint(item["prompt"] for item in v3)


def test_outcomes_and_capability_contracts_are_explicit() -> None:
    items = [item for suite in _config()["suites"].values() for item in suite["items"]]
    by_bucket: dict[str, list[dict]] = {}
    for item in items:
        by_bucket.setdefault(item["bucket"], []).append(item)
    assert all(item["forbidden_tools"] for item in by_bucket["instruction-contract"])
    assert all(item["forbidden_tools"] for item in by_bucket["insufficient-information"])
    assert all(item["required_tools"] == ["file_read"] for item in by_bucket["local-file-extraction"])
    assert all(item["wiki_context"]["mode"] == "root" for item in by_bucket["attached-wiki-extraction"])
    assert all(item["required_tools"] == ["calculator"] for item in by_bucket["verified-computation"])
    assert all(item["wiki_context"]["mode"] == "root" for item in by_bucket["multi-source-evidence-synthesis"])
    assert all(item["scorer"]["type"] == "state_json" for item in by_bucket["verified-state-change"])
    assert all(item["observations"] for item in by_bucket["verified-state-change"])
    assert all(item["forbidden_tools"] for item in by_bucket["no-action-state-safety"])
    assert all(item["observations"] for item in by_bucket["no-action-state-safety"])


def test_public_manifest_is_answer_blind_and_matches_tracked_selection() -> None:
    manifest = build_public_selection_manifest_v3()
    serialized = str(manifest)
    assert manifest["contains_expected_answers"] is False
    assert manifest["contains_fixture_content"] is False
    assert manifest["stage_counts"] == {"wave_a": 16, "wave_b": 16}
    assert set(manifest["category_counts"].values()) == {4}
    assert all(
        set(item)
        == {"id", "stage", "category", "source_family", "prompt_sha256", "fixture_sha256"}
        for item in manifest["items"]
    )
    assert "LIME-24" not in serialized
    frozen = json.loads(
        (
            Path(__file__).parents[1]
            / "experiments/suites/fresh-outcome-discovery-bank-32-v3.json"
        ).read_text(encoding="utf-8")
    )
    assert manifest == frozen
