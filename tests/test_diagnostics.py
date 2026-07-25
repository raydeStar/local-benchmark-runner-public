from __future__ import annotations

import json

from benchrun.diagnostics import inspect_result_rows
from benchrun.diagnostics import render_inspection
from benchrun.diagnostics import render_validation_report
from benchrun.diagnostics import validate_result_rows


def _row(**updates):
    row = {
        "run_id": "run",
        "timestamp": "2026-01-01T00:00:00Z",
        "suite_id": "aime_style_math",
        "item_id": "item-1",
        "model_provider": "local",
        "model_id": "small-model",
        "mode": "raw",
        "prompt": "2+2?",
        "expected_answer": "4",
        "raw_model_output": "5",
        "parsed_answer": "5",
        "score": 0,
        "is_correct": False,
        "is_valid": True,
        "is_skipped": False,
        "skip_reason": None,
        "parse_error": None,
        "runtime_error": None,
        "latency_ms": 100,
        "input_tokens": 4,
        "output_tokens": 1,
        "total_tokens": 5,
        "estimated_cost": 0,
        "temperature": 0,
        "seed": None,
        "max_tokens": 32,
        "harness_trace": None,
        "harness_judge_passed": None,
        "harness_judge_status": None,
        "harness_judge_score": None,
        "scoring_disagreement": False,
        "retry_count": 0,
        "tool_calls": [],
        "scorer_version": "test-scorer",
        "data_kind": "proxy",
    }
    row.update(updates)
    return row


def test_validate_flags_errors_collapsed_to_zero():
    report = validate_result_rows(
        [
            _row(
                is_valid=False,
                parse_error="Expected valid JSON.",
                score=0,
            )
        ]
    )

    assert report["error_count"] >= 1
    rendered = render_validation_report(report)
    assert "Invalid/error row is represented as score 0.000" in rendered
    assert "Parse failure has a score" in rendered


def test_validate_flags_raw_harness_item_mismatch():
    report = validate_result_rows(
        [
            _row(item_id="raw-only", mode="raw"),
            _row(item_id="harness-only", mode="harness_full", score=1, is_correct=True, raw_model_output="4", parsed_answer="4"),
        ]
    )

    assert report["error_count"] == 1
    assert "Raw and harness item sets differ" in render_validation_report(report)


def test_inspect_filters_raw_zero_rows_and_renders_outputs():
    rows = [
        _row(item_id="raw-zero", mode="raw", score=0, raw_model_output="5"),
        _row(item_id="raw-one", mode="raw", score=1, is_correct=True, raw_model_output="4", parsed_answer="4"),
        _row(item_id="harness-zero", mode="harness_full", score=0, raw_model_output="5"),
    ]

    selected = inspect_result_rows(rows, where=["raw_score=0"])

    assert [row["item_id"] for row in selected] == ["raw-zero"]
    rendered = render_inspection(selected)
    assert "raw-zero" in rendered
    assert "Raw output:" in rendered
    assert "```text" in rendered


def test_inspect_filters_scoring_disagreement_rows():
    rows = [
        _row(item_id="ok", mode="harness_full", score=1, is_correct=True, raw_model_output="4", parsed_answer="4"),
        _row(
            item_id="judge-mismatch",
            mode="harness_full",
            score=0,
            harness_judge_passed=True,
            harness_judge_status="pass",
            harness_judge_score=0.96,
            scoring_disagreement=True,
        ),
    ]

    selected = inspect_result_rows(rows, where=["scoring_disagreement"])

    assert [row["item_id"] for row in selected] == ["judge-mismatch"]
    rendered = render_inspection(selected)
    assert "Sir judge: status=pass, passed=True, score=0.960" in rendered
    assert "Judge disagreement: True" in rendered


def test_validate_and_inspect_keep_skips_separate_from_errors():
    skipped = _row(
        item_id="missing-provider",
        score=None,
        is_correct=False,
        is_valid=False,
        is_skipped=True,
        skip_reason="Missing API key.",
        runtime_error=None,
    )

    report = validate_result_rows([skipped])
    assert report["error_count"] == 0
    assert any("skipped/missing row" in issue["message"] for issue in report["issues"])

    selected = inspect_result_rows([skipped], where=["skipped"])
    assert [row["item_id"] for row in selected] == ["missing-provider"]
    rendered = render_inspection(selected)
    assert "Skipped: True" in rendered
    assert "Skip reason: Missing API key." in rendered

    invalid_outputs = inspect_result_rows(
        [
            skipped,
            _row(
                item_id="bad-json",
                score=None,
                is_correct=False,
                is_valid=False,
                parse_error="Expected JSON.",
            ),
        ],
        where=["invalid_output"],
    )
    assert [row["item_id"] for row in invalid_outputs] == ["bad-json"]


def test_validate_rejects_skips_collapsed_into_runtime_errors():
    report = validate_result_rows(
        [
            _row(
                item_id="bad-skip",
                score=None,
                is_valid=False,
                is_skipped=True,
                skip_reason="Missing API key.",
                runtime_error="Missing API key.",
            )
        ]
    )

    assert report["error_count"] == 1
    assert "Skipped row is also marked as runtime error" in render_validation_report(report)


def test_loadable_rows_match_jsonl_shape(tmp_path):
    from benchrun.diagnostics import load_result_rows

    audit_dir = tmp_path / "audit"
    audit_dir.mkdir()
    (audit_dir / "results.jsonl").write_text(json.dumps(_row()) + "\n", encoding="utf-8")

    assert load_result_rows(audit_dir)[0]["suite_id"] == "aime_style_math"
