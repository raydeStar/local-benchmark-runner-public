from __future__ import annotations

from benchrun.adapters.direct_lmstudio import _score_task
from benchrun.config import DirectEvalTaskConfig
from benchrun.failure_labels import classify_failure_labels
from benchrun.models import CaseResult


def test_direct_task_scoring_uses_exact_contains_and_length():
    task = DirectEvalTaskConfig(
        id="json",
        prompt="prompt",
        equals='{"answer":42}',
        contains=["answer", "42"],
        max_chars=20,
    )

    score, problems = _score_task(task, '{"answer":42}')

    assert score == 1
    assert problems == []


def test_direct_task_scoring_reports_problems():
    task = DirectEvalTaskConfig(id="short", prompt="prompt", equals="yes", max_chars=3)

    score, problems = _score_task(task, "nope")

    assert score == 0
    assert len(problems) == 2


def test_direct_task_scoring_supports_common_eval_checks():
    task = DirectEvalTaskConfig(
        id="common",
        prompt="prompt",
        json_equals={"answer": 42, "status": "ok"},
        regex=[r'"answer"\s*:\s*42'],
        excludes=["explanation"],
        case_sensitive=False,
        max_chars=40,
    )

    score, problems = _score_task(task, '{"status":"ok","answer":42}')

    assert score == 1
    assert problems == []


def test_direct_task_scoring_reports_regex_json_and_excludes():
    task = DirectEvalTaskConfig(
        id="common_fail",
        prompt="prompt",
        json_equals={"answer": 42},
        regex=[r"\b42\b"],
        excludes=["because"],
        case_sensitive=False,
    )

    score, problems = _score_task(task, '{"answer":41} because')

    assert score == 0
    assert "Missing regex match '\\\\b42\\\\b'." in problems
    assert "Contains forbidden text 'because'." in problems
    assert "Expected valid JSON: Extra data." in problems


def test_failure_label_classifier_buckets_common_failures():
    case = CaseResult(
        suite="direct",
        test_id="arithmetic",
        passed=False,
        overall_score=0,
        problems=["Expected exactly '391'."],
    )

    labels = classify_failure_labels(case)

    assert "arithmetic error" in labels
    assert "format miss" in labels
