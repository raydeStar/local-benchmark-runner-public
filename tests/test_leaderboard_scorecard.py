from __future__ import annotations

import json
from datetime import datetime, timezone

from benchrun.leaderboard_scorecard import write_leaderboard_scorecard
from benchrun.models import CaseResult, RunRecord, write_json


def test_leaderboard_scorecard_renders_real_reference_rows(tmp_path):
    run_dir = tmp_path / "mmlu"
    write_json(
        run_dir / "run.json",
        RunRecord(
            label="mmlu",
            target="mmlu-lfm-hf-full",
            adapter="reference",
            command=["cmd"],
            exit_code=0,
            started_at=datetime(2026, 1, 1, tzinfo=timezone.utc),
            ended_at=datetime(2026, 1, 1, tzinfo=timezone.utc),
            metadata={
                "benchmark_family": "MMLU",
                "official_task": "mmlu",
                "expected_samples": 14042,
                "leaderboard_comparable": True,
                "model_name": "LiquidAI/LFM2.5-1.2B-Instruct",
                "score_kind": "acc",
                "methodology": "standard MMLU aggregate",
            },
            cases=[
                CaseResult(
                    suite="mmlu",
                    test_id="mmlu",
                    bucket="reference",
                    status="score",
                    passed=True,
                    overall_score=0.4925,
                    metric_scores={"sample_len": 14042, "acc,none": 0.4925},
                )
            ],
        ),
    )
    preflight = tmp_path / "preflight.json"
    preflight.write_text(
        json.dumps({"checks": [{"name": "SWE-bench full", "status": "warn", "detail": "partial"}]}),
        encoding="utf-8",
    )
    comparison = tmp_path / "summary.json"
    comparison.write_text(
        json.dumps(
            {
                "rollups": [
                    {"mode": "raw", "score": 0.22, "n": 45, "target": "proxy", "data_kind": "proxy"},
                    {"mode": "harness_full", "score": 0.62, "n": 45, "target": "proxy", "data_kind": "proxy"},
                    {"mode": "harness_no_tools", "score": 0.64, "n": 45, "target": "proxy", "data_kind": "proxy"},
                ],
                "comparisons": [
                    {
                        "suite_id": "math",
                        "harness_mode": "harness_full",
                        "raw_score": 0.1,
                        "harness_score": 0.4,
                        "delta": 0.3,
                        "paired_n": 10,
                    }
                ],
            }
        ),
        encoding="utf-8",
    )

    json_path = write_leaderboard_scorecard(
        [run_dir],
        tmp_path / "scorecard.html",
        preflight_path=preflight,
        comparison_path=comparison,
    )

    html = (tmp_path / "scorecard.html").read_text(encoding="utf-8")
    payload = json.loads(json_path.read_text(encoding="utf-8"))
    assert "Commons Five" in html
    assert "Headline Scores" in html
    assert "Benchmark gate" in html
    assert "Not ready as a final benchmark gate" in html
    assert "Show non-leaderboard proxy diagnostics" in html
    assert "Small-N same-item proxy slices" not in html
    assert "Base" in html
    assert "With harness" in html
    assert "MMLU-Pro" in html
    assert "IFEval" in html
    assert "Secondary Diagnostics" in html
    assert "0.492" in html
    assert "14042 / 14042" in html
    assert "not run" in html
    assert "Harness Diagnostics" in html
    assert "Tool-specific lift" in html
    assert "-0.020" in html
    assert payload["headline_rows"][0]["benchmark"] == "MMLU-Pro"
    assert payload["headline_rows"][0]["status"] == "not run"
    assert payload["headline_rows"][0]["harness_status"] == "not run"
    assert payload["diagnostic_rows"][0]["benchmark"] == "MMLU"
    assert payload["comparison"]["raw_score"] == 0.22
    assert payload["summary"]["preflight_warn"] == 1
    assert payload["summary"]["not_run"] == 5
    assert payload["summary"]["harness_missing"] == 5
    assert payload["summary"]["complete_pairs"] == 0
    assert payload["summary"]["leaderboard_ready_pairs"] == 0
    assert payload["summary"]["incomplete_pairs"] == 5
