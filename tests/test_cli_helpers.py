from __future__ import annotations

import pytest
import typer

from benchrun.cli import (
    _next_swebench_slice,
    _requires_long_run_confirmation,
    _swebench_chunk_config,
    _validate_swebench_slice,
    _with_swebench_slice,
)
from benchrun.config import ReferenceBenchmarkConfig


def test_with_swebench_slice_inserts_before_workers_and_replaces_existing_slice():
    command = [
        "mini-extra",
        "swebench",
        "--subset",
        "verified",
        "--slice",
        "0:1",
        "--workers",
        "1",
        "--output",
        "reports/swebench/full",
    ]

    updated = _with_swebench_slice(command, "10:20")

    assert updated == [
        "mini-extra",
        "swebench",
        "--subset",
        "verified",
        "--slice",
        "10:20",
        "--workers",
        "1",
        "--output",
        "reports/swebench/full",
    ]


def test_validate_swebench_slice_rejects_invalid_ranges():
    with pytest.raises(typer.BadParameter):
        _validate_swebench_slice("10")
    with pytest.raises(typer.BadParameter):
        _validate_swebench_slice("20:10")


def test_swebench_chunk_config_preserves_output_and_disables_cleaning():
    config = ReferenceBenchmarkConfig(
        command=["mini-extra", "swebench", "--workers", "1", "--output", "reports/swebench/full"],
        output_path="reports/swebench/full",
        clean_output_path=True,
        methodology="full generation",
        notes="baseline notes",
    )

    chunk = _swebench_chunk_config(config, "3:5")

    assert chunk.clean_output_path is False
    assert "--slice" in chunk.command
    assert "3:5" in chunk.command
    assert chunk.output_path == config.output_path
    assert "preserves existing full-run predictions" in (chunk.notes or "")


def test_next_swebench_slice_counts_existing_predictions(tmp_path):
    output_dir = tmp_path / "swebench"
    output_dir.mkdir()
    (output_dir / "preds.json").write_text(
        '{"one": {"model_patch": ""}, "two": {"model_patch": ""}, "three": {"model_patch": ""}}',
        encoding="utf-8",
    )
    config = ReferenceBenchmarkConfig(
        command=["mini-extra", "swebench"],
        output_path=output_dir,
        expected_samples=12,
    )

    assert _next_swebench_slice(config, 5) == "3:8"


def test_next_swebench_slice_stops_when_expected_count_exists(tmp_path):
    output_dir = tmp_path / "swebench"
    output_dir.mkdir()
    (output_dir / "preds.json").write_text(
        '{"one": {"model_patch": ""}, "two": {"model_patch": ""}}',
        encoding="utf-8",
    )
    config = ReferenceBenchmarkConfig(
        command=["mini-extra", "swebench"],
        output_path=output_dir,
        expected_samples=2,
    )

    assert _next_swebench_slice(config, 5) is None


def test_long_run_confirmation_flags_full_mmlu_but_not_sample():
    full = ReferenceBenchmarkConfig(
        command=["run"],
        benchmark_family="MMLU-Pro",
        expected_samples=12032,
        leaderboard_comparable=True,
    )
    sample = ReferenceBenchmarkConfig(
        command=["run", "--limit", "10"],
        benchmark_family="MMLU-Pro",
        expected_samples=12032,
        leaderboard_comparable=False,
    )

    assert _requires_long_run_confirmation("mmlu-pro-lfm-hf-full", full) is True
    assert _requires_long_run_confirmation("mmlu-pro-lfm-hf-sample-140", sample) is False


def test_long_run_confirmation_flags_full_swebench():
    config = ReferenceBenchmarkConfig(
        command=["mini-extra", "swebench"],
        benchmark_family="SWE-bench Verified",
        expected_samples=500,
    )

    assert _requires_long_run_confirmation("swebench-verified-lfm-full", config) is True
    assert _requires_long_run_confirmation("swebench-verified-lfm-pilot", config) is False
