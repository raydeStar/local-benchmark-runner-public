from __future__ import annotations

import json
from pathlib import Path

import pytest

from benchrun.answer_blind_attribution import build_answer_blind_attribution
from benchrun.answer_blind_attribution import render_answer_blind_attribution


MODES = ("raw", "same_prompt_direct", "harness_full")


def _write_run(
    root: Path,
    *,
    mode: str,
    repeat: int,
    outcomes: list[tuple[bool, bool, str | None]],
    model: str = "compact-model",
) -> Path:
    run_dir = root / f"{model}-r{repeat}-{mode}"
    run_dir.mkdir(parents=True)
    cases = []
    for index, (passed, valid, answer) in enumerate(outcomes):
        cases.append(
            {
                "suite": "private-suite",
                "test_id": f"secret-item-{index}",
                "bucket": "reasoning" if index < 2 else "contracts",
                "passed": passed,
                "is_valid": valid,
                "parsed_answer": answer,
                "prompt": f"SECRET PROMPT {index}",
                "expected_answer": f"SECRET EXPECTED {index}",
                "raw_model_output": f"SECRET OUTPUT {index}",
                "model_calls": 3 if mode == "harness_full" else 1,
                "retry_count": 1 if mode == "harness_full" else 0,
                "latency_ms": 100 + index,
                "total_tokens": 20 + index,
            }
        )
    payload = {
        "label": f"{model}-r{repeat}-{mode}",
        "target": "private-suite",
        "cases": cases,
        "metadata": {
            "suite_name": "private-suite",
            "mode": mode,
            "model": model,
            "provider": {"model_id": model, "quantization": "Q4_TEST"},
        },
    }
    (run_dir / "run.json").write_text(json.dumps(payload), encoding="utf-8")
    return run_dir


def _matrix(tmp_path: Path) -> list[Path]:
    paths = []
    outcomes = {
        "raw": [(True, True, "A"), (False, True, "B"), (False, True, "C")],
        "same_prompt_direct": [(True, True, "A"), (False, True, "B"), (True, True, "D")],
        "harness_full": [(False, True, "C"), (False, True, "B"), (True, True, "D")],
    }
    for repeat in (1, 2):
        for mode in MODES:
            paths.append(_write_run(tmp_path, mode=mode, repeat=repeat, outcomes=outcomes[mode]))
    return paths


def test_report_is_answer_blind_and_counts_reproducible_signals(tmp_path):
    report = build_answer_blind_attribution(_matrix(tmp_path))
    cohort = report["cohorts"][0]

    assert report["answer_blind"] is True
    assert cohort["correctness_patterns"] == {"000": 2, "110": 2, "011": 2}
    assert cohort["signals"]["orchestration_loss"] == {
        "observations": 2,
        "reproducible_items": 1,
    }
    assert cohort["signals"]["harness_loss_vs_same_prompt"] == {
        "observations": 2,
        "reproducible_items": 1,
    }
    assert cohort["signals"]["same_prompt_gain_not_retained"] == {
        "observations": 0,
        "reproducible_items": 0,
    }
    assert cohort["signals"]["shared_answer_failure"] == {
        "observations": 2,
        "reproducible_items": 1,
    }
    assert cohort["signals"]["same_prompt_gain_retained"] == {
        "observations": 2,
        "reproducible_items": 1,
    }
    assert cohort["buckets"]["reasoning"]["item_count"] == 2
    assert cohort["buckets"]["reasoning"]["signals"]["orchestration_loss"] == {
        "observations": 2,
        "reproducible_items": 1,
    }

    serialized = json.dumps(report)
    rendered = render_answer_blind_attribution(report)
    for secret in (
        "secret-item",
        "SECRET PROMPT",
        "SECRET EXPECTED",
        "SECRET OUTPUT",
        '"A"',
        '"B"',
        '"C"',
        '"D"',
    ):
        assert secret not in serialized
        assert secret not in rendered


def test_report_includes_repeat_stability_and_resource_counts(tmp_path):
    report = build_answer_blind_attribution(_matrix(tmp_path))
    harness = report["cohorts"][0]["modes"]["harness_full"]

    assert harness["strict_correct_by_repeat"] == {"1": 1, "2": 1}
    assert harness["model_calls"] == 18
    assert harness["multi_call_items"] == 6
    assert harness["retry_items"] == 6
    assert harness["response_shapes"] == {"unlabeled_or_ambiguous": 6}
    assert harness["invalid_response_shapes"] == {}
    assert harness["repeat_stability"] == {
        "correctness_stable_items": 3,
        "validity_stable_items": 3,
        "answer_stable_items": 3,
        "answer_unavailable_items": 0,
    }


def test_report_rejects_incomplete_control_matrix(tmp_path):
    paths = _matrix(tmp_path)

    with pytest.raises(ValueError, match="Missing modes"):
        build_answer_blind_attribution(paths[:-1])


def test_report_rejects_item_set_mismatch(tmp_path):
    paths = _matrix(tmp_path)
    payload_path = paths[-1] / "run.json"
    payload = json.loads(payload_path.read_text(encoding="utf-8"))
    payload["cases"].pop()
    payload_path.write_text(json.dumps(payload), encoding="utf-8")

    with pytest.raises(ValueError, match="Item set mismatch"):
        build_answer_blind_attribution(paths)


def test_cross_cohort_check_reports_overlap_without_item_ids(tmp_path):
    paths = _matrix(tmp_path)
    stronger = {
        "raw": [(True, True, "A"), (True, True, "A"), (True, True, "A")],
        "same_prompt_direct": [(True, True, "A"), (True, True, "A"), (True, True, "A")],
        "harness_full": [(True, True, "A"), (True, True, "A"), (True, True, "A")],
    }
    for repeat in (1, 2):
        for mode in MODES:
            paths.append(
                _write_run(
                    tmp_path,
                    mode=mode,
                    repeat=repeat,
                    outcomes=stronger[mode],
                    model="stronger-model",
                )
            )

    report = build_answer_blind_attribution(paths)
    check = report["cross_cohort_ceiling_checks"][0]
    compact = next(row for row in check["rows"] if row["model_id"] == "compact-model")

    assert check["reference_model_id"] == "stronger-model"
    assert compact["reproducible_shared_strict_failures"] == 1
    assert compact["strict_reference_reproducibly_correct"] == 1
    assert compact["reproducible_shared_answer_failures"] == 1
    assert compact["reference_reproducibly_correct"] == 1
    assert "secret-item" not in json.dumps(check)
