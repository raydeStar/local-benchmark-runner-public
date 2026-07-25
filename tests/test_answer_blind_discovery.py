from __future__ import annotations

import json
from pathlib import Path

import pytest

from benchrun.answer_blind_discovery import build_answer_blind_discovery
from benchrun.answer_blind_discovery import render_answer_blind_discovery


def _write_run(
    root: Path,
    *,
    label: str,
    test_ids: tuple[str, ...],
    mode: str = "harness_full",
) -> Path:
    run_dir = root / label
    run_dir.mkdir(parents=True)
    cases = []
    for index, test_id in enumerate(test_ids):
        cases.append(
            {
                "suite": "secret-suite",
                "test_id": test_id,
                "bucket": "documents" if index == 0 else "state",
                "passed": index == 0,
                "is_valid": index == 0,
                "parse_error": "SECRET PARSE ERROR" if index else None,
                "runtime_error": False,
                "prompt": f"SECRET PROMPT {index}",
                "expected_answer": f"SECRET EXPECTED {index}",
                "parsed_answer": f"SECRET PARSED {index}",
                "raw_model_output": f"SECRET OUTPUT {index}",
                "final_response": f"SECRET RESPONSE {index}",
                "problems": [f"SECRET PROBLEM {index}"] if index else [],
                "failure_labels": [f"SECRET LABEL {index}"] if index else [],
                "model_calls": index + 1,
                "retry_count": index,
                "tokens_in": 10 + index,
                "tokens_out": 20 + index,
                "total_tokens": 30 + index * 2,
                "latency_ms": 100 + index * 100,
                "first_token_ms": 10 + index * 10,
                "prompt_build_ms": 2 + index,
                "peak_vram_mb": 3000 + index,
                "tool_calls": [
                    {
                        "call_id": "SECRET CALL ID",
                        "tool_name": "file_read",
                        "arguments": {"path": "SECRET PATH"},
                        "result": "SECRET TOOL RESULT",
                        "error": "SECRET TOOL ERROR" if index else None,
                        "success": index == 0,
                    }
                ],
            }
        )
    payload = {
        "label": label,
        "target": "secret-suite",
        "git_sha": "evaluator-sha",
        "git_dirty": False,
        "command": "SECRET COMMAND",
        "cases": cases,
        "metadata": {
            "suite_name": "secret-suite",
            "mode": mode,
            "model": "compact-model",
            "provider": {
                "provider_name": "lmstudio",
                "model_id": "compact-model",
                "quantization": "Q4_TEST",
                "base_url": "SECRET URL",
                "max_context_tokens": 8192,
            },
            "repositories": {
                "evaluator": {"path": "SECRET EVAL PATH", "sha": "eval", "dirty": False},
                "product": {"path": "SECRET PRODUCT PATH", "sha": "product", "dirty": False},
            },
            "integrity": {
                "config_sha256": "config-hash",
                "public_slice_sha256": "slice-hash",
                "tool_manifest_sha256": "tool-hash",
                "provider_settings_sha256": "provider-hash",
                "raw_system_prompt_sha256": "prompt-hash",
                "secret_field": "SECRET INTEGRITY",
            },
            "selection": {
                "selection_fingerprint": "selection-hash",
                "secret_field": "SECRET SELECTION",
            },
        },
    }
    (run_dir / "run.json").write_text(json.dumps(payload), encoding="utf-8")
    return run_dir


def test_report_allowlists_harness_only_telemetry(tmp_path: Path) -> None:
    run = _write_run(tmp_path, label="wave-a", test_ids=("secret-a", "secret-b"))

    report = build_answer_blind_discovery([run])
    cohort = report["cohorts"][0]
    rendered = render_answer_blind_discovery(report)
    serialized = json.dumps(report)

    assert report["answer_blind"] is True
    assert report["report_kind"] == "harness_only_discovery"
    assert cohort["overall"]["strict_correct"] == 1
    assert cohort["overall"]["valid"] == 1
    assert cohort["overall"]["model_calls"] == 3
    assert cohort["overall"]["total_tokens"] == 62
    assert cohort["overall"]["latency_p50_ms"] == 150
    assert cohort["overall"]["latency_p95_ms"] == 200
    assert cohort["tools"]["file_read"] == {
        "calls": 2,
        "errored": 1,
        "successful": 1,
    }
    assert len(cohort["cases"][0]["case_ref"]) == 64
    assert cohort["runs"][0]["metadata"]["repositories"]["product"] == {
        "sha": "product",
        "dirty": False,
    }

    for secret in (
        "secret-a",
        "secret-b",
        "SECRET PROMPT",
        "SECRET EXPECTED",
        "SECRET PARSED",
        "SECRET OUTPUT",
        "SECRET RESPONSE",
        "SECRET PROBLEM",
        "SECRET LABEL",
        "SECRET PATH",
        "SECRET TOOL RESULT",
        "SECRET TOOL ERROR",
        "SECRET COMMAND",
        "SECRET URL",
        "SECRET EVAL PATH",
        "SECRET PRODUCT PATH",
        "SECRET INTEGRITY",
        "SECRET SELECTION",
    ):
        assert secret not in serialized
        assert secret not in rendered


def test_report_combines_disjoint_waves_and_rejects_overlap(tmp_path: Path) -> None:
    wave_a = _write_run(tmp_path, label="wave-a", test_ids=("a-1", "a-2"))
    wave_b = _write_run(tmp_path, label="wave-b", test_ids=("b-1", "b-2"))

    report = build_answer_blind_discovery([wave_a, wave_b])
    assert report["cohorts"][0]["run_count"] == 2
    assert report["cohorts"][0]["overall"]["item_count"] == 4

    overlapping = _write_run(tmp_path, label="wave-c", test_ids=("a-1", "c-2"))
    with pytest.raises(ValueError, match="overlap"):
        build_answer_blind_discovery([wave_a, overlapping])


def test_explicit_cohort_combines_disjoint_suite_names(tmp_path: Path) -> None:
    wave_a = _write_run(tmp_path, label="wave-a", test_ids=("a-1", "a-2"))
    wave_b = _write_run(tmp_path, label="wave-b", test_ids=("b-1", "b-2"))
    payload_path = wave_b / "run.json"
    payload = json.loads(payload_path.read_text(encoding="utf-8"))
    payload["target"] = "secret-suite-wave-b"
    payload["metadata"]["suite_name"] = "secret-suite-wave-b"
    payload_path.write_text(json.dumps(payload), encoding="utf-8")

    separate = build_answer_blind_discovery([wave_a, wave_b])
    combined = build_answer_blind_discovery(
        [wave_a, wave_b], cohort_name="public-discovery-v1"
    )

    assert len(separate["cohorts"]) == 2
    assert len(combined["cohorts"]) == 1
    assert combined["cohorts"][0]["suite"] == "public-discovery-v1"
    assert combined["cohorts"][0]["overall"]["item_count"] == 4


def test_explicit_cohort_rejects_incompatible_runs(tmp_path: Path) -> None:
    wave_a = _write_run(tmp_path, label="wave-a", test_ids=("a-1", "a-2"))
    wave_b = _write_run(tmp_path, label="wave-b", test_ids=("b-1", "b-2"))
    payload_path = wave_b / "run.json"
    payload = json.loads(payload_path.read_text(encoding="utf-8"))
    payload["metadata"]["integrity"]["provider_settings_sha256"] = "drifted-provider"
    payload_path.write_text(json.dumps(payload), encoding="utf-8")

    with pytest.raises(ValueError, match="Incompatible provider"):
        build_answer_blind_discovery(
            [wave_a, wave_b], cohort_name="public-discovery-v1"
        )


def test_report_rejects_non_harness_mode_and_empty_input(tmp_path: Path) -> None:
    direct = _write_run(
        tmp_path,
        label="direct",
        test_ids=("a-1",),
        mode="same_prompt_direct",
    )

    with pytest.raises(ValueError, match="harness_full"):
        build_answer_blind_discovery([direct])
    with pytest.raises(ValueError, match="At least one"):
        build_answer_blind_discovery([])
    with pytest.raises(ValueError, match="must not be empty"):
        build_answer_blind_discovery([direct], cohort_name="  ")
