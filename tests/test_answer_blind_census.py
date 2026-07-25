from __future__ import annotations

import json
from pathlib import Path

import pytest

from benchrun.answer_blind_census import build_answer_blind_census
from benchrun.answer_blind_census import render_answer_blind_census


def _write_run(
    root: Path,
    *,
    label: str,
    suite: str,
    product_sha: str,
    test_ids: tuple[str, ...],
    provider_hash: str = "provider-hash",
    product_dirty: bool = False,
) -> Path:
    run_dir = root / label
    run_dir.mkdir(parents=True)
    cases = []
    for index, test_id in enumerate(test_ids):
        cases.append(
            {
                "suite": suite,
                "test_id": test_id,
                "bucket": "documents" if index == 0 else "state",
                "passed": index == 0,
                "is_valid": index != 2,
                "parse_error": "SECRET PARSE" if index == 2 else None,
                "runtime_error": False,
                "prompt": f"SECRET PROMPT {index}",
                "expected_answer": f"SECRET EXPECTED {index}",
                "parsed_answer": f"SECRET PARSED {index}",
                "final_response": f"SECRET RESPONSE {index}",
                "problems": [f"SECRET PROBLEM {index}"],
                "failure_labels": [f"SECRET LABEL {index}"],
                "model_calls": index + 1,
                "retry_count": 0,
                "tokens_in": 10 + index,
                "tokens_out": 20 + index,
                "total_tokens": None if index == 2 else 30 + index * 2,
                "latency_ms": 100 + index * 100,
                "first_token_ms": 10 + index * 10,
                "peak_vram_mb": 3000 + index,
                "tool_calls": [
                    {
                        "tool_name": "file_read",
                        "arguments": {"path": "SECRET PATH"},
                        "result": "SECRET RESULT",
                        "error": None,
                        "success": index == 0,
                    }
                ],
            }
        )
    payload = {
        "label": label,
        "target": suite,
        "command": "SECRET COMMAND",
        "cases": cases,
        "metadata": {
            "suite_name": suite,
            "mode": "harness_full",
            "provider": {
                "provider_name": "lmstudio",
                "model_id": "compact-model",
                "quantization": "Q4_TEST",
                "base_url": "SECRET URL",
                "max_context_tokens": 8192,
            },
            "repositories": {
                "evaluator": {"path": "SECRET EVAL", "sha": "eval", "dirty": False},
                "product": {
                    "path": "SECRET PRODUCT",
                    "sha": product_sha,
                    "dirty": product_dirty,
                },
            },
            "integrity": {
                "config_sha256": f"config-{suite}",
                "provider_settings_sha256": provider_hash,
                "raw_system_prompt_sha256": "prompt-hash",
            },
            "selection": {"selection_fingerprint": f"selection-{suite}"},
        },
    }
    (run_dir / "run.json").write_text(json.dumps(payload), encoding="utf-8")
    return run_dir


def test_census_combines_compatible_disjoint_suites_and_allows_product_strata(
    tmp_path: Path,
) -> None:
    first = _write_run(
        tmp_path,
        label="first",
        suite="suite-a",
        product_sha="product-a",
        test_ids=("a-1", "a-2", "a-3"),
    )
    second = _write_run(
        tmp_path,
        label="second",
        suite="suite-b",
        product_sha="product-b",
        test_ids=("b-1", "b-2", "b-3"),
    )

    report = build_answer_blind_census([first, second], census_name="current-behavior-v1")

    assert report["run_count"] == 2
    assert report["product_sha_count"] == 2
    assert report["overall"]["item_count"] == 6
    assert report["overall"]["strict_correct"] == 2
    assert report["overall"]["valid"] == 4
    assert report["overall"]["total_tokens"] == 192
    assert report["buckets"]["state"]["strict_failures"] == 4
    assert report["cluster_signals"]["state"]["numeric_three_failure_cluster"] is True
    assert report["cluster_signals"]["state"]["all_valid_three_failure_cluster"] is False
    assert {stratum["suite"] for stratum in report["strata"]} == {"suite-a", "suite-b"}


def test_census_output_remains_answer_blind(tmp_path: Path) -> None:
    run = _write_run(
        tmp_path,
        label="first",
        suite="suite-a",
        product_sha="product-a",
        test_ids=("secret-a", "secret-b", "secret-c"),
    )

    report = build_answer_blind_census([run], census_name="safe-census")
    serialized = json.dumps(report)
    rendered = render_answer_blind_census(report)

    assert report["answer_blind"] is True
    assert report["content_fields_emitted"] is False
    for secret in (
        "secret-a",
        "secret-b",
        "secret-c",
        "SECRET PROMPT",
        "SECRET EXPECTED",
        "SECRET PARSED",
        "SECRET RESPONSE",
        "SECRET PROBLEM",
        "SECRET LABEL",
        "SECRET PATH",
        "SECRET RESULT",
        "SECRET COMMAND",
        "SECRET URL",
        "SECRET EVAL",
        "SECRET PRODUCT",
    ):
        assert secret not in serialized
        assert secret not in rendered


def test_census_rejects_overlap_provider_drift_dirty_runs_and_empty_input(
    tmp_path: Path,
) -> None:
    first = _write_run(
        tmp_path,
        label="first",
        suite="suite-a",
        product_sha="product-a",
        test_ids=("a-1",),
    )
    overlap = _write_run(
        tmp_path,
        label="overlap",
        suite="suite-a",
        product_sha="product-b",
        test_ids=("a-1",),
    )
    drift = _write_run(
        tmp_path,
        label="drift",
        suite="suite-b",
        product_sha="product-b",
        test_ids=("b-1",),
        provider_hash="changed-provider",
    )
    dirty = _write_run(
        tmp_path,
        label="dirty",
        suite="suite-c",
        product_sha="product-c",
        test_ids=("c-1",),
        product_dirty=True,
    )

    with pytest.raises(ValueError, match="overlap"):
        build_answer_blind_census([first, overlap], census_name="census")
    with pytest.raises(ValueError, match="identical model"):
        build_answer_blind_census([first, drift], census_name="census")
    with pytest.raises(ValueError, match="clean product"):
        build_answer_blind_census([dirty], census_name="census")
    with pytest.raises(ValueError, match="At least one"):
        build_answer_blind_census([], census_name="census")
    with pytest.raises(ValueError, match="must not be empty"):
        build_answer_blind_census([first], census_name="  ")
