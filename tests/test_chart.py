from __future__ import annotations

from datetime import datetime, timezone

from benchrun.chart import write_run_chart
from benchrun.models import CaseResult, RunRecord, write_json


def test_write_run_chart_outputs_html_and_json(tmp_path):
    run_dir = tmp_path / "run"
    record = RunRecord(
        label="with-harness",
        target="sir-thaddeus",
        adapter="sir-thaddeus",
        command=["cmd"],
        exit_code=0,
        started_at=datetime(2026, 1, 1, tzinfo=timezone.utc),
        ended_at=datetime(2026, 1, 1, tzinfo=timezone.utc),
        cases=[
            CaseResult(
                suite="smoke",
                test_id="case",
                bucket="no-tools",
                passed=True,
                overall_score=1,
                latency_ms=1000,
            )
        ],
    )
    write_json(run_dir / "run.json", record)

    json_path = write_run_chart([run_dir], ["With harness"], tmp_path / "chart.html")

    assert (tmp_path / "chart.html").exists()
    assert json_path.exists()
    html = (tmp_path / "chart.html").read_text(encoding="utf-8")
    assert "With Harness vs Without Harness" in html
    assert "With harness" in html
    assert "Bucket Breakdown" in html
    assert "no-tools" in html


def test_reference_chart_prioritizes_scores_not_pass_rate(tmp_path):
    run_dir = tmp_path / "reference"
    record = RunRecord(
        label="mmlu-ref",
        target="mmlu",
        adapter="reference",
        command=["cmd"],
        exit_code=0,
        started_at=datetime(2026, 1, 1, tzinfo=timezone.utc),
        ended_at=datetime(2026, 1, 1, tzinfo=timezone.utc),
        metadata={"model_name": "local-model"},
        cases=[
            CaseResult(
                suite="mmlu",
                test_id="mmlu_slice",
                bucket="reference",
                passed=True,
                status="score",
                overall_score=0.25,
                metric_scores={"sample_len": 20, "exact_match,get-answer": 0.25},
            )
        ],
    )
    write_json(run_dir / "run.json", record)

    write_run_chart([run_dir], ["MMLU slice"], tmp_path / "reference.html")

    html = (tmp_path / "reference.html").read_text(encoding="utf-8")
    assert "Reference Benchmark Scores" in html
    assert "25.0%" in html
    assert "logprobs: null" in html
    assert "With Harness vs Without Harness" not in html
