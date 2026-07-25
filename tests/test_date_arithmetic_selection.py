import json
from pathlib import Path

from benchrun.date_arithmetic_selection import BASELINE_SUITE_ID
from benchrun.date_arithmetic_selection import CANDIDATE_SUITE_ID
from benchrun.date_arithmetic_selection import build_config
from benchrun.date_arithmetic_selection import build_public_selection_manifest
from benchrun.date_arithmetic_selection import source_tasks
from benchrun.date_arithmetic_headroom import source_tasks as v1_source_tasks


def _config() -> dict:
    return build_config(
        repo_path=Path("C:/sir-thaddeus"),
        base_url="http://127.0.0.1:1234/v1",
        model="liquid/lfm2.5-1.2b",
        quantization="Q4_K_M",
    )


def test_fresh_bank_is_disjoint_balanced_and_answers_are_stable() -> None:
    tasks = source_tasks()
    previous = v1_source_tasks()
    assert len(tasks) == 8
    assert all(task["id"].startswith("date_v2_") for task in tasks)
    assert {task["id"] for task in tasks}.isdisjoint(task["id"] for task in previous)
    assert {task["prompt"] for task in tasks}.isdisjoint(task["prompt"] for task in previous)
    categories = {task["category"] for task in tasks}
    assert categories == {
        "calendar-difference",
        "date-offset",
        "calendar-property",
        "schedule-time",
    }
    assert all(sum(task["category"] == category for task in tasks) == 2 for category in categories)
    assert {task["id"]: task["scorer"]["expected"] for task in tasks} == {
        "date_v2_span_willow": 47,
        "date_v2_span_leap_fir": 64,
        "date_v2_forward_cedar": "2024-12-24",
        "date_v2_backward_mica": "2029-01-25",
        "date_v2_weekday_spruce": "Sunday",
        "date_v2_workdays_slate": 10,
        "date_v2_elapsed_topaz": 5.25,
        "date_v2_recurrence_amber": "2027-04-06",
    }


def test_config_has_matched_baseline_and_candidate_contracts() -> None:
    config = _config()
    assert set(config["suites"]) == {BASELINE_SUITE_ID, CANDIDATE_SUITE_ID}
    baseline = config["suites"][BASELINE_SUITE_ID]["items"]
    candidate = config["suites"][CANDIDATE_SUITE_ID]["items"]
    assert len(baseline) == 8
    assert len(candidate) == 14
    assert [item["id"] for item in baseline] == [item["id"] for item in candidate[:8]]
    assert all(item["allowed_tools"] == [] for item in baseline)
    assert all(item["allowed_tools"] == ["date_calculate"] for item in candidate)
    assert all(item["required_tools"] == ["date_calculate"] for item in candidate[:8])
    controls = candidate[8:]
    assert sum(item.get("required_attempted_tools") == ["date_calculate"] for item in controls) == 1
    assert sum(item.get("forbidden_tools") == ["date_calculate"] for item in controls) == 5


def test_public_manifest_is_answer_blind_and_frozen() -> None:
    public = build_public_selection_manifest()
    serialized = json.dumps(public)
    assert public["contains_expected_answers"] is False
    assert public["contains_scorer_predicates"] is False
    assert public["role_counts"] == {"authorized-positive": 8, "negative-control": 6}
    assert '"expected"' not in serialized
    for expected in (
        task["scorer"]["expected"]
        for task in source_tasks()
        if isinstance(task["scorer"]["expected"], str)
    ):
        assert expected not in serialized
    frozen = json.loads(
        (
            Path(__file__).parents[1]
            / "experiments/suites/date-arithmetic-selection-dev-14-v2.json"
        ).read_text(encoding="utf-8")
    )
    assert public == frozen


def test_runtime_items_do_not_expose_selection_metadata() -> None:
    for suite in _config()["suites"].values():
        for item in suite["items"]:
            assert "category" not in item
            assert "source_family" not in item
