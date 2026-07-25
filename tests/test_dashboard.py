from __future__ import annotations

import json
from datetime import datetime, timezone

from benchrun.dashboard import write_dashboard
from benchrun.models import CaseResult, RunRecord, write_json


def _record(label: str, adapter: str, passed: bool, score: float) -> RunRecord:
    return RunRecord(
        label=label,
        target=label,
        adapter=adapter,
        command=["cmd"],
        exit_code=0,
        started_at=datetime(2026, 1, 1, tzinfo=timezone.utc),
        ended_at=datetime(2026, 1, 1, tzinfo=timezone.utc),
        metadata={"model": "local"},
        cases=[
            CaseResult(
                suite=label,
                test_id="case",
                bucket="reasoning",
                status="pass" if passed else "fail",
                passed=passed,
                overall_score=score,
                problems=[] if passed else ["Expected exactly '42'."],
            )
        ],
    )


def test_dashboard_shows_harness_uplift_and_reference_context(tmp_path):
    with_dir = tmp_path / "with"
    without_dir = tmp_path / "without"
    ref_dir = tmp_path / "ref"
    harness_ref_dir = tmp_path / "harness-ref"
    swe_generated_dir = tmp_path / "swe-generated"
    swe_official_dir = tmp_path / "swe-official"
    preflight_path = tmp_path / "preflight.json"
    write_json(with_dir / "run.json", _record("with", "sir-thaddeus", True, 1))
    write_json(without_dir / "run.json", _record("without", "direct-lmstudio", False, 0))
    write_json(
        ref_dir / "run.json",
        RunRecord(
            label="mmlu",
            target="mmlu",
            adapter="reference",
            command=["cmd"],
            exit_code=0,
            started_at=datetime(2026, 1, 1, tzinfo=timezone.utc),
            ended_at=datetime(2026, 1, 1, tzinfo=timezone.utc),
            metadata={
                "benchmark_family": "AIME 2025",
                "official_task": "aime25",
                "expected_samples": 30,
                "leaderboard_comparable": True,
                "methodology": "full exact-match run",
            },
            cases=[
                CaseResult(
                    suite="mmlu",
                    test_id="slice",
                    bucket="reference",
                    status="score",
                    passed=True,
                    overall_score=0.25,
                    metric_scores={"sample_len": 30, "exact_match": 0.25},
                )
            ],
        ),
    )
    write_json(
        harness_ref_dir / "run.json",
        RunRecord(
            label="aime-harness",
            target="aime-harness",
            adapter="sir-thaddeus-benchmark",
            command=["cmd"],
            exit_code=0,
            started_at=datetime(2026, 1, 1, tzinfo=timezone.utc),
            ended_at=datetime(2026, 1, 1, tzinfo=timezone.utc),
            metadata={
                "benchmark_family": "AIME 2025",
                "official_task": "aime25",
                "expected_samples": 30,
                "leaderboard_comparable": False,
                "methodology": "generated harness suite",
            },
            cases=[
                CaseResult(
                    suite="aime-harness",
                    test_id="sample-1",
                    bucket="aime-style-math",
                    status="pass",
                    passed=True,
                    overall_score=0.75,
                    metric_scores={"taskCorrectness": 3},
                )
            ],
        ),
    )
    write_json(
        swe_generated_dir / "run.json",
        RunRecord(
            label="swe-generated",
            target="swe-generated",
            adapter="reference",
            command=["cmd"],
            exit_code=0,
            started_at=datetime(2026, 1, 1, tzinfo=timezone.utc),
            ended_at=datetime(2026, 1, 1, tzinfo=timezone.utc),
            metadata={
                "benchmark_family": "SWE-bench Verified",
                "official_task": "mini-extra swebench",
                "expected_samples": 500,
                "leaderboard_comparable": False,
            },
            cases=[
                CaseResult(
                    suite="swe",
                    test_id="issue",
                    bucket="swebench",
                    status="generated",
                    passed=False,
                    overall_score=None,
                )
            ],
        ),
    )
    write_json(
        swe_official_dir / "run.json",
        RunRecord(
            label="swe-official",
            target="swe-official",
            adapter="reference",
            command=["cmd"],
            exit_code=0,
            started_at=datetime(2026, 1, 1, tzinfo=timezone.utc),
            ended_at=datetime(2026, 1, 1, tzinfo=timezone.utc),
            metadata={
                "benchmark_family": "SWE-bench Verified",
                "official_task": "swebench.harness.run_evaluation issue",
                "expected_samples": 500,
                "leaderboard_comparable": False,
            },
            cases=[
                CaseResult(
                    suite="swe",
                    test_id="issue",
                    bucket="swebench",
                    status="unresolved",
                    passed=False,
                    overall_score=0,
                    metric_scores={"sample_len": 1, "resolved": 0},
                )
            ],
        ),
    )
    preflight_path.write_text(
        json.dumps(
            {
                "checks": [
                    {"name": "LM Studio", "status": "ok", "detail": "reachable"},
                    {
                        "name": "SWE-bench full predictions",
                        "status": "warn",
                        "detail": "missing full preds",
                        "next_action": "run full SWE",
                    },
                    {
                        "name": "GPQA Diamond access",
                        "status": "blocked",
                        "detail": "dataset gated",
                        "next_action": "request access",
                    },
                ]
            }
        ),
        encoding="utf-8",
    )

    json_path = write_dashboard(
        [with_dir, without_dir, ref_dir, harness_ref_dir, swe_generated_dir, swe_official_dir],
        tmp_path / "dashboard.html",
        preflight_path=preflight_path,
    )

    html = (tmp_path / "dashboard.html").read_text(encoding="utf-8")
    assert json_path.exists()
    assert "Sir Thaddeus Benchmark Scorecard" in html
    assert "LFM 2.5 1.2B harness scorecard" in html
    assert "Controlled harness lift" in html
    assert "Same-Model Smoke Lift" in html
    assert "Industry Benchmark Lanes" in html
    assert "Before: raw model" in html
    assert "After: with harness" in html
    assert "Before: raw reference" in html
    assert "After: harness benchmark" in html
    assert "Comparable delta: pending" in html
    assert "Smoke-pack lift" in html
    assert "Comparable benchmark deltas" in html
    assert "Current interpretation" in html
    assert "Pilot score is kept in the audit trail and excluded from benchmark deltas." in html
    assert "same local model" in html
    assert "1 of 30 captured" in html
    assert "not run" in html
    assert "+1.000" in html
    assert "MMLU (standard)" in html
    assert "Machine Readiness" in html
    assert "GPQA Diamond access" in html
    assert "Same-model comparison" in html
    assert "0.000" in html
    assert "Run Artifacts" in html
    assert "ready" in html
    assert "30" in html
    assert "format miss" in html

    payload = json.loads(json_path.read_text(encoding="utf-8"))
    assert payload["leaderboard_readiness"][0]["status"] == "ready"
    assert any(row["role"] == "harness_benchmark" for row in payload["leaderboard_readiness"])
    assert payload["preflight"]["ok"] == 1
    assert payload["preflight"]["warn"] == 1
    assert payload["preflight"]["blocked"] == 1
    assert payload["leaderboard_readiness"][0]["samples"] == "30 / 30"
    capabilities = {row["benchmark"]: row for row in payload["benchmark_capabilities"]}
    assert capabilities["AIME 2025"]["status"] == "ready"
    assert capabilities["MMLU (standard)"]["status"] == "blocked"
    assert "No standard MMLU reference run" in capabilities["MMLU (standard)"]["evidence"]
    assert capabilities["GPQA Diamond"]["status"] == "blocked"
    assert "dataset gated" in capabilities["GPQA Diamond"]["evidence"]
    assert capabilities["SWE-bench Verified"]["status"] == "partial"
    assert "missing full preds" in capabilities["SWE-bench Verified"]["evidence"]
    assert [row["benchmark"] for row in payload["leaderboard_snapshot"]] == [
        "AIME 2025",
        "SWE-bench Verified",
    ]
    swe_snapshot = payload["leaderboard_snapshot"][1]
    assert swe_snapshot["status"] == "pilot"
    assert swe_snapshot["samples"] == "1 / 500"


def test_dashboard_aggregates_official_swebench_submitted_cases(tmp_path):
    with_dir = tmp_path / "with"
    without_dir = tmp_path / "without"
    swe_official_dir = tmp_path / "swe-official"
    write_json(with_dir / "run.json", _record("with", "sir-thaddeus", True, 1))
    write_json(without_dir / "run.json", _record("without", "direct-lmstudio", False, 0))
    write_json(
        swe_official_dir / "run.json",
        RunRecord(
            label="swe-official",
            target="swe-official",
            adapter="reference",
            command=["cmd"],
            exit_code=0,
            started_at=datetime(2026, 1, 1, tzinfo=timezone.utc),
            ended_at=datetime(2026, 1, 1, tzinfo=timezone.utc),
            metadata={
                "benchmark_family": "SWE-bench Verified",
                "official_task": "swebench.harness.run_evaluation full verified",
                "expected_samples": 500,
                "leaderboard_comparable": False,
            },
            cases=[
                CaseResult(
                    suite="swe",
                    test_id="one",
                    bucket="swebench",
                    status="unresolved",
                    passed=False,
                    overall_score=0,
                    metric_scores={
                        "sample_len": 1,
                        "resolved": 0,
                        "submitted_instances": 11,
                        "completed_instances": 2,
                        "total_instances": 500,
                    },
                    failure_labels=["swebench unresolved"],
                ),
                CaseResult(
                    suite="swe",
                    test_id="two",
                    bucket="swebench",
                    status="unresolved",
                    passed=False,
                    overall_score=0,
                    metric_scores={
                        "sample_len": 1,
                        "resolved": 0,
                        "submitted_instances": 11,
                        "completed_instances": 2,
                        "total_instances": 500,
                    },
                    failure_labels=["swebench unresolved"],
                ),
                CaseResult(
                    suite="swe",
                    test_id="three",
                    bucket="swebench",
                    status="empty_patch",
                    passed=False,
                    overall_score=0,
                    metric_scores={
                        "sample_len": 1,
                        "resolved": 0,
                        "submitted_instances": 11,
                        "completed_instances": 2,
                        "total_instances": 500,
                    },
                    failure_labels=["swebench empty_patch"],
                ),
            ],
        ),
    )

    json_path = write_dashboard(
        [with_dir, without_dir, swe_official_dir],
        tmp_path / "dashboard.html",
    )

    payload = json.loads(json_path.read_text(encoding="utf-8"))
    swe = payload["leaderboard_snapshot"][0]
    assert swe["benchmark"] == "SWE-bench Verified"
    assert swe["score"] == "0.0%"
    assert swe["samples"] == "11 / 500"
    assert swe["status"] == "pilot"
    reference = payload["references"][0]
    assert reference["sample_len"] == 11
    assert reference["metric_scores"]["submitted_instances"] == 11


def test_dashboard_preserves_failed_harness_benchmark_score(tmp_path):
    with_dir = tmp_path / "with"
    without_dir = tmp_path / "without"
    harness_ref_dir = tmp_path / "harness-ref"
    write_json(with_dir / "run.json", _record("with", "sir-thaddeus", True, 1))
    write_json(without_dir / "run.json", _record("without", "direct-lmstudio", False, 0))
    write_json(
        harness_ref_dir / "run.json",
        RunRecord(
            label="mmlu-harness",
            target="mmlu-harness",
            adapter="sir-thaddeus-benchmark",
            command=["cmd"],
            exit_code=1,
            started_at=datetime(2026, 1, 1, tzinfo=timezone.utc),
            ended_at=datetime(2026, 1, 1, tzinfo=timezone.utc),
            metadata={
                "benchmark_family": "MMLU high school mathematics",
                "expected_samples": 270,
            },
            cases=[
                CaseResult(
                    suite="mmlu-harness",
                    test_id="sample-1",
                    bucket="mmlu",
                    status="fail",
                    passed=False,
                    overall_score=0.495,
                    problems=["taskCorrectness scored 0/4."],
                )
            ],
        ),
    )

    json_path = write_dashboard(
        [with_dir, without_dir, harness_ref_dir],
        tmp_path / "dashboard.html",
    )

    html = (tmp_path / "dashboard.html").read_text(encoding="utf-8")
    payload = json.loads(json_path.read_text(encoding="utf-8"))
    assert "49.5%" in html
    assert "Pilot score is kept in the audit trail and excluded from benchmark deltas." in html
    assert payload["references"][0]["status"] == "score"
    assert payload["references"][0]["score"] == 0.495


def test_dashboard_does_not_collapse_invalid_case_into_average_score(tmp_path):
    with_dir = tmp_path / "with"
    without_dir = tmp_path / "without"
    write_json(
        with_dir / "run.json",
        RunRecord(
            label="with",
            target="with",
            adapter="eval-harness-full",
            command=["cmd"],
            exit_code=1,
            started_at=datetime(2026, 1, 1, tzinfo=timezone.utc),
            ended_at=datetime(2026, 1, 1, tzinfo=timezone.utc),
            metadata={"model": "local"},
            cases=[
                CaseResult(
                    suite="proxy",
                    test_id="invalid",
                    bucket="aime_style_math",
                    status="invalid",
                    passed=False,
                    is_valid=False,
                    parse_error="Could not parse a numeric answer.",
                    overall_score=None,
                ),
                CaseResult(
                    suite="proxy",
                    test_id="pass",
                    bucket="swe_style_code_repair",
                    status="pass",
                    passed=True,
                    is_valid=True,
                    overall_score=1,
                ),
            ],
        ),
    )
    write_json(without_dir / "run.json", _record("without", "eval-raw", False, 0))

    json_path = write_dashboard([with_dir, without_dir], tmp_path / "dashboard.html")

    payload = json.loads(json_path.read_text(encoding="utf-8"))
    assert payload["with_harness"]["average_score"] == 1
    assert payload["with_harness"]["pass_rate"] == 0.5
    buckets = {row["bucket"]: row for row in payload["with_harness"]["buckets"]}
    assert buckets["aime_style_math"]["average_score"] is None
