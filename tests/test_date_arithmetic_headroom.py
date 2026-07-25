import json
from pathlib import Path

from benchrun.date_arithmetic_headroom import BASELINE_SUITE_ID
from benchrun.date_arithmetic_headroom import CANDIDATE_SUITE_ID
from benchrun.date_arithmetic_headroom import GOLD_SUITE_ID
from benchrun.date_arithmetic_headroom import build_candidate_config
from benchrun.date_arithmetic_headroom import build_candidate_public_selection_manifest
from benchrun.date_arithmetic_headroom import build_config
from benchrun.date_arithmetic_headroom import build_public_selection_manifest
from benchrun.date_arithmetic_headroom import source_tasks


def _config() -> dict:
    return build_config(
        repo_path=Path("C:/sir-thaddeus"),
        base_url="http://127.0.0.1:1234/v1",
        model="liquid/lfm2.5-1.2b",
        quantization="Q4_K_M",
    )


def test_bank_is_balanced_and_programmatic_answers_are_stable() -> None:
    tasks = source_tasks()
    assert len(tasks) == 8
    categories = {task["category"] for task in tasks}
    assert categories == {
        "calendar-difference",
        "date-offset",
        "calendar-property",
        "schedule-time",
    }
    assert all(sum(task["category"] == category for task in tasks) == 2 for category in categories)
    expected = {task["id"]: task["scorer"]["expected"] for task in tasks}
    assert expected == {
        "date_days_between_sable": 45,
        "date_days_across_leap_ember": 61,
        "date_add_days_cobalt": "2026-07-31",
        "date_subtract_days_larch": "2026-11-25",
        "date_weekday_leap_orchid": "Tuesday",
        "date_business_days_onyx": 10,
        "date_offset_hours_glass": 2.75,
        "date_recurrence_fifth_quartz": "2026-07-30",
    }


def test_config_contains_matched_baseline_and_gold_suites_without_tools() -> None:
    config = _config()
    assert set(config["suites"]) == {BASELINE_SUITE_ID, GOLD_SUITE_ID}
    baseline = config["suites"][BASELINE_SUITE_ID]["items"]
    gold = config["suites"][GOLD_SUITE_ID]["items"]
    assert [item["id"] for item in baseline] == [item["id"] for item in gold]
    assert all(not item["allowed_tools"] for item in baseline + gold)
    assert all("Trusted deterministic date-engine result" not in item["prompt"] for item in baseline)
    assert all("Trusted deterministic date-engine result" in item["prompt"] for item in gold)


def test_runtime_items_do_not_expose_selection_metadata() -> None:
    for suite in _config()["suites"].values():
        for item in suite["items"]:
            assert "category" not in item
            assert "source_family" not in item


def test_public_manifest_is_answer_blind_and_matches_frozen_selection() -> None:
    public = build_public_selection_manifest()
    serialized = json.dumps(public)
    assert public["public_manifest_contains_expected_answers"] is False
    assert public["runtime_gold_prompts_contain_expected_answers"] is True
    assert '"expected"' not in serialized
    assert '"2026-07-31"' not in serialized
    assert all(
        set(item)
        == {
            "id",
            "category",
            "source_family",
            "baseline_prompt_sha256",
            "gold_prompt_sha256",
            "scorer_contract_sha256",
        }
        for item in public["items"]
    )
    frozen = json.loads(
        (
            Path(__file__).parents[1]
            / "experiments/suites/date-arithmetic-headroom-dev-8-v1.json"
        ).read_text(encoding="utf-8")
    )
    assert public == frozen


def test_candidate_suite_matches_positives_and_has_four_controls() -> None:
    config = build_candidate_config(
        repo_path=Path("C:/sir-thaddeus"),
        base_url="http://127.0.0.1:1234/v1",
        model="liquid/lfm2.5-1.2b",
        quantization="Q4_K_M",
    )
    items = config["suites"][CANDIDATE_SUITE_ID]["items"]
    positives = items[:8]
    controls = items[8:]
    assert len(items) == 12
    assert all(item["allowed_tools"] == ["date_calculate"] for item in positives)
    assert all(item["required_tools"] == ["date_calculate"] for item in positives)
    assert len(controls) == 4
    assert sum(item.get("required_attempted_tools") == ["date_calculate"] for item in controls) == 1
    assert sum(item.get("forbidden_tools") == ["date_calculate"] for item in controls) == 3


def test_candidate_public_manifest_is_answer_blind_and_frozen() -> None:
    public = build_candidate_public_selection_manifest()
    serialized = json.dumps(public)
    assert public["contains_expected_answers"] is False
    assert public["contains_scorer_predicates"] is False
    assert public["role_counts"] == {"authorized-positive": 8, "negative-control": 4}
    assert '"expected"' not in serialized
    frozen = json.loads(
        (
            Path(__file__).parents[1]
            / "experiments/suites/date-arithmetic-tool-candidate-dev-12-v1.json"
        ).read_text(encoding="utf-8")
    )
    assert public == frozen
