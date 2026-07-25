from __future__ import annotations

import json
from pathlib import Path

from benchrun.config import BenchConfig
from benchrun.preflight import (
    PreflightCheck,
    PreflightReport,
    _check_required_reference_configs,
    _check_swebench_predictions,
    run_leaderboard_preflight,
    write_preflight_report,
)


def test_required_reference_configs_reports_missing_full_lanes():
    check = _check_required_reference_configs(BenchConfig())

    assert check.status == "blocked"
    assert "full SWE-bench Verified prediction reference" in check.detail
    assert "full GPQA Diamond reference" in check.detail


def test_swebench_prediction_check_counts_prediction_file(tmp_path):
    preds = tmp_path / "preds.json"
    preds.write_text(json.dumps({"repo__issue": {"model_patch": "diff --git a/x b/x\n"}}), encoding="utf-8")

    check = _check_swebench_predictions(tmp_path, "pilot", Path("preds.json"))

    assert check.status == "ok"
    assert "1 of 1 expected" in check.detail


def test_swebench_full_prediction_check_warns_when_missing(tmp_path):
    check = _check_swebench_predictions(tmp_path, "full", Path("missing.json"))

    assert check.status == "warn"
    assert "benchrun reference swebench-verified-next" in (check.next_action or "")
    assert "benchrun reference swebench-verified-chunk --slice 0:10" in (check.next_action or "")


def test_swebench_full_prediction_check_is_resumable_when_partial(tmp_path):
    preds = tmp_path / "preds.json"
    preds.write_text(
        json.dumps({f"repo__issue_{index}": {"model_patch": ""} for index in range(3)}),
        encoding="utf-8",
    )

    check = _check_swebench_predictions(tmp_path, "full", Path("preds.json"))

    assert check.status == "warn"
    assert "3 of 500 expected" in check.detail
    assert "swebench-verified-next" in (check.next_action or "")
    assert "swebench-verified-chunk --slice 3:13" in (check.next_action or "")


def test_leaderboard_preflight_can_skip_remote_checks(monkeypatch, tmp_path):
    config = BenchConfig.model_validate(
        {
            "reference_benchmarks": {
                "mmlu-pro-lfm-full": {
                    "command": ["cmd"],
                    "benchmark_family": "MMLU-Pro",
                },
                "ifeval-lfm-full": {
                    "command": ["cmd"],
                    "benchmark_family": "IFEval",
                },
                "aime25-lfm-full": {
                    "command": ["cmd"],
                    "benchmark_family": "AIME 2025",
                },
                "gpqa-diamond-lfm-full": {
                    "command": ["cmd"],
                    "benchmark_family": "GPQA Diamond",
                },
                "swebench-verified-lfm-full": {
                    "command": ["cmd"],
                    "benchmark_family": "SWE-bench Verified",
                    "output_path": "reports/swebench/lfm-verified-full",
                    "official_task": "mini-extra swebench --subset verified --split test",
                },
                "swebench-verified-lfm-full-official-eval": {
                    "command": ["cmd"],
                    "benchmark_family": "SWE-bench Verified",
                    "official_task": "swebench.harness.run_evaluation full verified",
                },
            }
        }
    )

    import benchrun.preflight as preflight

    monkeypatch.setattr(
        preflight,
        "_check_lm_studio",
        lambda config: PreflightCheck(name="lm", status="ok", detail="ok"),
    )
    monkeypatch.setattr(
        preflight,
        "_check_mini_swe_agent",
        lambda cwd: PreflightCheck(name="mini", status="ok", detail="ok"),
    )
    monkeypatch.setattr(
        preflight,
        "_check_docker",
        lambda: PreflightCheck(name="docker", status="ok", detail="ok"),
    )
    monkeypatch.setattr(
        preflight,
        "_check_wsl_swebench",
        lambda: PreflightCheck(name="wsl", status="ok", detail="ok"),
    )
    monkeypatch.setattr(
        preflight,
        "_check_swebench_predictions",
        lambda cwd, label, path: PreflightCheck(name=f"preds {label}", status="ok", detail="ok"),
    )

    report = run_leaderboard_preflight(config, cwd=tmp_path, check_remote=False)

    assert report.blocked is False
    assert any(check.name == "remote dataset access" for check in report.checks)
    assert any(check.status == "warn" for check in report.checks)


def test_write_preflight_report(tmp_path):
    out = tmp_path / "reports" / "preflight.json"
    write_preflight_report(
        report=PreflightReport(checks=[PreflightCheck(name="x", status="ok", detail="done")]),
        out=out,
    )

    payload = json.loads(out.read_text(encoding="utf-8"))
    assert payload["checks"][0]["name"] == "x"
