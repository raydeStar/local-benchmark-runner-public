from __future__ import annotations

import sys

import pytest

from benchrun.adapters.reference import run_reference_benchmark
from benchrun.config import ReferenceBenchmarkConfig
from benchrun.models import read_run_record


def test_reference_benchmark_captures_external_command(tmp_path):
    output = tmp_path / "mmlu.json"
    script = (
        "from pathlib import Path; "
        f"Path(r'{output}').write_text('{{\"results\": {{\"mmlu\": {{\"acc,none\": 0.42, \"acc_stderr,none\": 0.01}}}}}}', encoding='utf-8'); "
        "print('reference ok')"
    )
    config = ReferenceBenchmarkConfig(
        command=[sys.executable, "-c", script],
        cwd=tmp_path,
        output_path=output,
        model_endpoint="http://localhost:1234/v1",
        model_name="local",
    )

    run_dir = run_reference_benchmark(
        name="mmlu",
        config=config,
        label="model-baseline",
        runs_dir=tmp_path / "runs",
    )

    record = read_run_record(run_dir)
    assert record.exit_code == 0
    assert record.metadata["reference_name"] == "mmlu"
    assert "reference-output" in record.metadata["output_path"]
    assert record.cases[0].test_id == "mmlu"
    assert record.cases[0].overall_score == 0.42
    assert record.cases[0].metric_scores == {"acc,none": 0.42}
    assert "reference ok" in (run_dir / "raw" / "stdout.txt").read_text(encoding="utf-8")


def test_reference_benchmark_parses_output_directory(tmp_path):
    output_dir = tmp_path / "lm-eval-results"
    result_file = output_dir / "results.json"
    script = (
        "from pathlib import Path; "
        f"Path(r'{output_dir}').mkdir(); "
        f"Path(r'{result_file}').write_text('{{\"results\": {{\"gsm8k\": {{\"exact_match,strict-match\": 0.7}}}}}}', encoding='utf-8')"
    )
    config = ReferenceBenchmarkConfig(
        command=[sys.executable, "-c", script],
        cwd=tmp_path,
        output_path=output_dir,
    )

    run_dir = run_reference_benchmark(
        name="gsm8k",
        config=config,
        label="model-baseline",
        runs_dir=tmp_path / "runs",
    )

    record = read_run_record(run_dir)
    assert record.cases[0].test_id == "gsm8k"
    assert record.cases[0].overall_score == 0.7


def test_reference_benchmark_averages_ifeval_strict_and_loose_scores(tmp_path):
    output = tmp_path / "ifeval.json"
    script = (
        "from pathlib import Path; "
        f"Path(r'{output}').write_text("
        "'{\"results\": {\"ifeval\": {"
        "\"prompt_level_strict_acc,none\": 0.5, "
        "\"inst_level_strict_acc,none\": 0.7, "
        "\"prompt_level_loose_acc,none\": 0.6, "
        "\"inst_level_loose_acc,none\": 0.8"
        "}}}', encoding='utf-8')"
    )
    config = ReferenceBenchmarkConfig(
        command=[sys.executable, "-c", script],
        cwd=tmp_path,
        output_path=output,
    )

    run_dir = run_reference_benchmark(
        name="ifeval",
        config=config,
        label="ifeval",
        runs_dir=tmp_path / "runs",
    )

    record = read_run_record(run_dir)
    assert record.cases[0].test_id == "ifeval"
    assert record.cases[0].overall_score == pytest.approx(0.65)
    assert record.cases[0].metric_scores["ifeval_average"] == pytest.approx(0.65)


def test_reference_benchmark_can_clean_stale_output_before_running(tmp_path):
    output_dir = tmp_path / "lm-eval-results"
    output_dir.mkdir()
    stale_file = output_dir / "stale.json"
    stale_file.write_text('{"results": {"old": {"acc,none": 1.0}}}', encoding="utf-8")
    script = "from pathlib import Path; Path('lm-eval-results').mkdir(exist_ok=True)"
    config = ReferenceBenchmarkConfig(
        command=[sys.executable, "-c", script],
        cwd=tmp_path,
        output_path=output_dir,
        clean_output_path=True,
    )

    run_dir = run_reference_benchmark(
        name="clean",
        config=config,
        label="clean",
        runs_dir=tmp_path / "runs",
    )

    record = read_run_record(run_dir)
    assert record.cases == []
    assert not stale_file.exists()


def test_reference_benchmark_records_error_case_when_command_fails(tmp_path):
    config = ReferenceBenchmarkConfig(
        command=[
            sys.executable,
            "-c",
            "import sys; print('Dataset is gated', file=sys.stderr); sys.exit(3)",
        ],
        cwd=tmp_path,
        benchmark_family="GPQA Diamond",
        leaderboard_comparable=False,
    )

    run_dir = run_reference_benchmark(
        name="gpqa-diamond",
        config=config,
        label="gpqa",
        runs_dir=tmp_path / "runs",
    )

    record = read_run_record(run_dir)
    assert record.exit_code == 3
    assert record.cases[0].status == "error"
    assert record.cases[0].passed is False
    assert record.cases[0].failure_labels == ["reference command failed"]
    assert "Dataset is gated" in "\n".join(record.cases[0].problems)


def test_reference_benchmark_does_not_score_stale_output_when_command_fails(tmp_path):
    output_dir = tmp_path / "official"
    output_dir.mkdir()
    (output_dir / "summary.json").write_text(
        """
        {
          "total_instances": 1,
          "submitted_instances": 1,
          "completed_instances": 1,
          "resolved_instances": 1,
          "unresolved_instances": 0,
          "resolved_ids": ["repo__issue"],
          "unresolved_ids": []
        }
        """,
        encoding="utf-8",
    )
    config = ReferenceBenchmarkConfig(
        command=[sys.executable, "-c", "import sys; print('docker unavailable', file=sys.stderr); sys.exit(1)"],
        cwd=tmp_path,
        output_path=output_dir,
        benchmark_family="SWE-bench Verified",
    )

    run_dir = run_reference_benchmark(
        name="swebench-official",
        config=config,
        label="swebench-official",
        runs_dir=tmp_path / "runs",
    )

    record = read_run_record(run_dir)
    assert record.exit_code == 1
    assert record.cases[0].test_id == "command"
    assert record.cases[0].status == "error"
    assert record.cases[0].overall_score == 0
    assert "docker unavailable" in "\n".join(record.cases[0].problems)


def test_reference_benchmark_parses_mini_swebench_artifacts(tmp_path):
    output_dir = tmp_path / "swebench"
    script = (
        "from pathlib import Path; "
        f"Path(r'{output_dir}').mkdir(); "
        f"Path(r'{output_dir / 'preds.json'}').write_text("
        "'{\"astropy__astropy-12907\":{\"model_name_or_path\":\"local\",\"instance_id\":\"astropy__astropy-12907\",\"model_patch\":\"\"}}', encoding='utf-8'); "
        f"Path(r'{output_dir / 'exit_statuses_1.yaml'}').write_text("
        "'instances_by_exit_status:\\n  CalledProcessError:\\n    - astropy__astropy-12907\\n', encoding='utf-8'); "
        f"Path(r'{output_dir / 'astropy__astropy-12907'}').mkdir(); "
        f"Path(r'{output_dir / 'astropy__astropy-12907' / 'astropy__astropy-12907.traj.json'}').write_text("
        "'{\"info\":{\"exit_status\":\"CalledProcessError\",\"submission\":\"\",\"model_stats\":{\"api_calls\":2}}}', encoding='utf-8')"
    )
    config = ReferenceBenchmarkConfig(
        command=[sys.executable, "-c", script],
        cwd=tmp_path,
        output_path=output_dir,
        benchmark_family="SWE-bench Verified",
    )

    run_dir = run_reference_benchmark(
        name="swebench-verified",
        config=config,
        label="swebench",
        runs_dir=tmp_path / "runs",
    )

    record = read_run_record(run_dir)
    assert record.cases[0].test_id == "astropy__astropy-12907"
    assert record.cases[0].status == "error"
    assert record.cases[0].overall_score == 0
    assert record.cases[0].attempts == 2
    assert record.cases[0].steps_path.endswith("astropy__astropy-12907.traj.json")
    assert record.cases[0].failure_labels == ["swebench CalledProcessError"]


def test_reference_benchmark_treats_swebench_submitted_as_generated(tmp_path):
    output_dir = tmp_path / "swebench"
    patch = "diff --git a/x.py b/x.py\n"
    instance_dir = output_dir / "repo__issue"
    instance_dir.mkdir(parents=True)
    (output_dir / "preds.json").write_text(
        '{"repo__issue":{"model_patch":"diff --git a/x.py b/x.py\\n"}}',
        encoding="utf-8",
    )
    (instance_dir / "repo__issue.traj.json").write_text(
        '{"info":{"exit_status":"Submitted","submission":"diff --git a/x.py b/x.py\\n","model_stats":{"api_calls":7}}}',
        encoding="utf-8",
    )
    config = ReferenceBenchmarkConfig(
        command=[sys.executable, "-c", "pass"],
        cwd=tmp_path,
        output_path=output_dir,
    )

    run_dir = run_reference_benchmark(
        name="swebench-verified",
        config=config,
        label="swebench",
        runs_dir=tmp_path / "runs",
    )

    record = read_run_record(run_dir)
    assert record.cases[0].status == "generated"
    assert record.cases[0].overall_score is None
    assert record.cases[0].attempts == 7
    assert record.cases[0].final_response == patch


def test_reference_benchmark_parses_official_swebench_report(tmp_path):
    output_dir = tmp_path / "official"
    instance_dir = output_dir / "logs" / "run_id" / "model" / "repo__issue"
    instance_dir.mkdir(parents=True)
    (output_dir / "summary.json").write_text(
        """
        {
          "total_instances": 1,
          "submitted_instances": 1,
          "completed_instances": 1,
          "resolved_instances": 0,
          "unresolved_instances": 1,
          "empty_patch_instances": 0,
          "error_instances": 0,
          "completed_ids": ["repo__issue"],
          "submitted_ids": ["repo__issue"],
          "resolved_ids": [],
          "unresolved_ids": ["repo__issue"],
          "empty_patch_ids": [],
          "error_ids": []
        }
        """,
        encoding="utf-8",
    )
    (instance_dir / "report.json").write_text(
        """
        {
          "repo__issue": {
            "patch_exists": true,
            "patch_successfully_applied": true,
            "resolved": false,
            "tests_status": {
              "FAIL_TO_PASS": {"success": [], "failure": ["tests/test_bug.py::test_fix"]},
              "PASS_TO_PASS": {"success": ["tests/test_ok.py::test_ok"], "failure": ["tests/test_ok.py::test_regressed"]}
            }
          }
        }
        """,
        encoding="utf-8",
    )
    config = ReferenceBenchmarkConfig(
        command=[sys.executable, "-c", "pass"],
        cwd=tmp_path,
        output_path=output_dir,
        benchmark_family="SWE-bench Verified",
    )

    run_dir = run_reference_benchmark(
        name="swebench-official",
        config=config,
        label="swebench-official",
        runs_dir=tmp_path / "runs",
    )

    record = read_run_record(run_dir)
    case = record.cases[0]
    assert case.test_id == "repo__issue"
    assert case.status == "unresolved"
    assert case.passed is False
    assert case.overall_score == 0
    assert case.metric_scores["resolved"] == 0
    assert case.metric_scores["patch_successfully_applied"] == 1
    assert case.metric_scores["fail_to_pass_failure"] == 1
    assert case.metric_scores["pass_to_pass_failure"] == 1
    assert "FAIL_TO_PASS failed: 1 test(s)." in case.problems
    assert "pass-to-pass regression" in case.failure_labels


def test_reference_benchmark_ignores_official_swebench_incomplete_placeholders(tmp_path):
    output_dir = tmp_path / "official"
    instance_dir = output_dir / "logs" / "run_id" / "model" / "repo__issue"
    instance_dir.mkdir(parents=True)
    (output_dir / "summary.json").write_text(
        """
        {
          "total_instances": 500,
          "submitted_instances": 1,
          "completed_instances": 1,
          "resolved_instances": 0,
          "unresolved_instances": 1,
          "empty_patch_instances": 0,
          "error_instances": 0,
          "completed_ids": ["repo__issue"],
          "submitted_ids": ["repo__issue"],
          "resolved_ids": [],
          "unresolved_ids": ["repo__issue"],
          "empty_patch_ids": [],
          "error_ids": [],
          "incomplete_ids": ["repo__missing"]
        }
        """,
        encoding="utf-8",
    )
    (instance_dir / "report.json").write_text(
        """
        {
          "repo__issue": {
            "patch_exists": true,
            "patch_successfully_applied": true,
            "resolved": false,
            "tests_status": {
              "FAIL_TO_PASS": {"success": [], "failure": ["tests/test_bug.py::test_fix"]},
              "PASS_TO_PASS": {"success": ["tests/test_ok.py::test_ok"], "failure": []}
            }
          }
        }
        """,
        encoding="utf-8",
    )
    config = ReferenceBenchmarkConfig(
        command=[sys.executable, "-c", "pass"],
        cwd=tmp_path,
        output_path=output_dir,
        benchmark_family="SWE-bench Verified",
    )

    run_dir = run_reference_benchmark(
        name="swebench-official",
        config=config,
        label="swebench-official",
        runs_dir=tmp_path / "runs",
    )

    record = read_run_record(run_dir)
    assert [case.test_id for case in record.cases] == ["repo__issue"]
    assert record.cases[0].metric_scores["submitted_instances"] == 1
    assert record.cases[0].metric_scores["total_instances"] == 500
