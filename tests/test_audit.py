from __future__ import annotations

import json
from datetime import datetime, timezone

from benchrun.audit import write_audit_package
from benchrun.models import CaseResult, RunRecord, write_json


def _run(
    path,
    *,
    label: str,
    adapter: str,
    cases: list[CaseResult],
    model: str = "local-small",
    target: str | None = None,
) -> None:
    record = RunRecord(
        label=label,
        target=target or label,
        adapter=adapter,
        command=["cmd"],
        exit_code=0,
        started_at=datetime(2026, 1, 1, tzinfo=timezone.utc),
        ended_at=datetime(2026, 1, 1, tzinfo=timezone.utc),
        cases=cases,
        metadata={"model": model, "base_url": "http://127.0.0.1:1234/v1"},
    )
    write_json(path / "run.json", record)


def test_audit_separates_wrong_invalid_and_runtime_error(tmp_path):
    raw_dir = tmp_path / "raw"
    harness_dir = tmp_path / "harness"
    _run(
        raw_dir,
        label="raw",
        adapter="direct-lmstudio",
        cases=[
            CaseResult(
                suite="challenge",
                test_id="wrong",
                bucket="aime_style_math",
                status="fail",
                passed=False,
                prompt="2+2?",
                expected_answer="4",
                raw_model_output="5",
                parsed_answer="5",
                is_valid=True,
                overall_score=0,
                latency_ms=100,
                model_calls=1,
                peak_vram_mb=1000,
                total_tokens=10,
                estimated_cost=0,
                scorer_version="test-scorer",
            ),
            CaseResult(
                suite="challenge",
                test_id="invalid",
                bucket="aime_style_math",
                status="invalid",
                passed=False,
                prompt="JSON only",
                expected_answer='{"answer":4}',
                raw_model_output="answer is 4",
                parsed_answer="answer is 4",
                is_valid=False,
                parse_error="Expected valid JSON: Expecting value.",
                overall_score=None,
                latency_ms=120,
                total_tokens=12,
                estimated_cost=0,
                scorer_version="test-scorer",
            ),
            CaseResult(
                suite="challenge",
                test_id="error",
                bucket="aime_style_math",
                status="error",
                passed=False,
                prompt="2+2?",
                expected_answer="4",
                is_valid=False,
                runtime_error="HTTP 500",
                overall_score=None,
                latency_ms=90,
                estimated_cost=0,
                scorer_version="test-scorer",
                problems=["HTTP 500"],
            ),
        ],
    )
    _run(
        harness_dir,
        label="harness",
        adapter="sir-thaddeus",
        cases=[
            CaseResult(
                suite="challenge",
                test_id="wrong",
                bucket="aime_style_math",
                status="pass",
                passed=True,
                prompt="2+2?",
                expected_answer="4",
                raw_model_output="4",
                parsed_answer="4",
                is_valid=True,
                overall_score=1,
                latency_ms=200,
                model_calls=2,
                peak_vram_mb=1100,
                total_tokens=20,
                estimated_cost=0,
                scorer_version="test-scorer",
            )
        ],
    )

    paths = write_audit_package([raw_dir, harness_dir], tmp_path / "audit")

    rows = [
        json.loads(line)
        for line in paths["results"].read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    wrong = next(row for row in rows if row["item_id"] == "wrong" and row["mode"] == "raw")
    invalid = next(row for row in rows if row["item_id"] == "invalid")
    error = next(row for row in rows if row["item_id"] == "error")
    assert wrong["score"] == 0
    assert wrong["is_valid"] is True
    assert invalid["score"] is None
    assert invalid["is_valid"] is False
    assert invalid["parse_error"].startswith("Expected valid JSON")
    assert error["score"] is None
    assert error["runtime_error"] == "HTTP 500"

    summary = json.loads(paths["summary"].read_text(encoding="utf-8"))
    raw_summary = next(row for row in summary["summary"] if row["mode"] == "raw")
    assert raw_summary["score"] == 0
    assert raw_summary["n"] == 3
    assert raw_summary["valid_n"] == 1
    assert raw_summary["invalid_rate"] == 1 / 3
    assert raw_summary["error_rate"] == 1 / 3
    assert raw_summary["skipped_rate"] == 0
    assert raw_summary["parse_failure_rate"] == 1 / 3
    assert raw_summary["median_latency_ms"] == 100
    assert raw_summary["p95_latency_ms"] == 120
    assert raw_summary["total_model_calls"] == 1
    assert raw_summary["peak_vram_mb"] == 1000
    assert summary["comparisons"][0]["delta"] == 1
    assert summary["comparisons"][0]["harness_p95_latency_ms"] == 200
    assert summary["comparisons"][0]["harness_total_model_calls"] == 2
    assert any("Raw score is exactly 0.000" in flag["message"] for flag in summary["red_flags"])
    claim_safety = {row["id"]: row for row in summary["claim_safety"]}
    assert claim_safety["benchmark_scope"]["status"] == "warn"
    assert "proxy" in claim_safety["benchmark_scope"]["evidence"]
    assert claim_safety["error_separation"]["status"] == "pass"
    assert "invalid=1" in claim_safety["error_separation"]["evidence"]
    assert claim_safety["provider_auth"]["status"] == "pass"
    report = paths["report"].read_text(encoding="utf-8")
    assert "`benchmark_scope`" in report
    assert "Provider access is opt-in" in report
    html = paths["html"].read_text(encoding="utf-8")
    assert "Benchmark Audit Report" in html
    assert "Meaningful local benchmark" in html
    assert "Raw Vs Full Harness" in html
    assert "Claim Safety" in html
    assert "Full audit tables" in html
    assert "Failure Browser" in html
    assert "Harness Vs Raw" in html
    assert "prompt_tuning" in html
    assert "aime_style_math / invalid / raw" in html
    assert "Expected valid JSON" in html
    extreme_scores = paths["extreme_scores"].read_text(encoding="utf-8")
    assert "Raw score = 0.000" in extreme_scores
    assert "Harness score = 1.000" in extreme_scores
    assert "aime_style_math / wrong / raw" in extreme_scores
    assert "aime_style_math / wrong / harness_full" in extreme_scores


def test_audit_compares_same_prompt_direct_with_raw(tmp_path):
    raw_dir = tmp_path / "raw"
    direct_dir = tmp_path / "direct"
    common = dict(
        suite="mmlu-dev-20-v1",
        test_id="item-1",
        prompt="Choose A or B.",
        expected_answer="A",
        parsed_answer="A",
        is_valid=True,
        overall_score=1,
        passed=True,
        status="pass",
        scorer_version="test-scorer",
    )
    _run(raw_dir, label="raw", adapter="eval-raw", cases=[CaseResult(**common)])
    _run(
        direct_dir,
        label="direct",
        adapter="eval-same-prompt-direct",
        cases=[CaseResult(**common, model_calls=1)],
    )

    paths = write_audit_package([raw_dir, direct_dir], tmp_path / "audit")
    summary = json.loads(paths["summary"].read_text(encoding="utf-8"))

    assert [row["harness_mode"] for row in summary["comparisons"]] == ["same_prompt_direct"]


def test_audit_classifies_connection_refused_output_as_runtime_error(tmp_path):
    run_dir = tmp_path / "harness"
    refused = "No connection could be made because the target machine actively refused it. (127.0.0.1:8010)"
    _run(
        run_dir,
        label="harness",
        adapter="eval-harness-full",
        cases=[
            CaseResult(
                suite="challenge",
                test_id="science",
                bucket="gpqa_style_science",
                status="fail",
                passed=False,
                prompt="Choose the best answer.",
                expected_answer="A",
                raw_model_output=refused,
                parsed_answer=refused,
                is_valid=True,
                overall_score=0,
                scorer_version="test-scorer",
            )
        ],
    )

    paths = write_audit_package([run_dir], tmp_path / "audit")

    row = json.loads(paths["results"].read_text(encoding="utf-8").splitlines()[0])
    assert row["runtime_error"] == refused
    assert row["score"] is None
    assert row["is_valid"] is False

    summary = json.loads(paths["summary"].read_text(encoding="utf-8"))
    science = summary["summary"][0]
    assert science["score"] == 0
    assert science["error_rate"] == 1


def test_audit_separates_skipped_rows_from_runtime_errors(tmp_path):
    run_dir = tmp_path / "skipped"
    _run(
        run_dir,
        label="skipped",
        adapter="eval-raw",
        cases=[
            CaseResult(
                suite="challenge",
                test_id="provider-missing",
                bucket="instruction_contract",
                status="skipped",
                passed=False,
                prompt="Return JSON.",
                expected_answer='{"ok": true}',
                is_valid=False,
                runtime_error="Missing OPENAI_API_KEY.",
                overall_score=None,
                scorer_version="test-scorer",
            )
        ],
    )

    paths = write_audit_package([run_dir], tmp_path / "audit")

    row = json.loads(paths["results"].read_text(encoding="utf-8").strip())
    assert row["is_skipped"] is True
    assert row["skip_reason"] == "Missing OPENAI_API_KEY."
    assert row["runtime_error"] is None
    assert row["score"] is None

    summary = json.loads(paths["summary"].read_text(encoding="utf-8"))
    raw_summary = summary["summary"][0]
    assert raw_summary["skipped_n"] == 1
    assert raw_summary["skipped_rate"] == 1
    assert raw_summary["error_rate"] == 0
    assert raw_summary["invalid_rate"] == 0
    assert any("Skipped/missing rate is 100.0%" in flag["message"] for flag in summary["red_flags"])
    claim_safety = {row["id"]: row for row in summary["claim_safety"]}
    assert claim_safety["provider_auth"]["evidence"] == "1 skipped/missing provider row(s)."
    report = paths["report"].read_text(encoding="utf-8")
    assert "Skipped %" in report
    assert "Skipped raw/harness" in report
    assert paths["html"].exists()
    failures = paths["failures"].read_text(encoding="utf-8")
    assert "Skip reason: Missing OPENAI_API_KEY." in failures
    extreme_scores = paths["extreme_scores"].read_text(encoding="utf-8")
    assert "Skipped or missing provider rows" in extreme_scores
    assert "provider-missing" in extreme_scores
    assert "Runtime error: n/a" in extreme_scores


def test_audit_does_not_compare_different_models(tmp_path):
    raw_dir = tmp_path / "raw"
    harness_dir = tmp_path / "harness"
    case = CaseResult(
        suite="challenge",
        test_id="math",
        bucket="aime_style_math",
        status="pass",
        passed=True,
        prompt="2+2?",
        expected_answer="4",
        raw_model_output="4",
        parsed_answer="4",
        is_valid=True,
        overall_score=1,
        scorer_version="test-scorer",
    )
    _run(raw_dir, label="raw", adapter="eval-raw", cases=[case], model="raw-model")
    _run(harness_dir, label="harness", adapter="eval-harness-full", cases=[case], model="harness-model")

    paths = write_audit_package([raw_dir, harness_dir], tmp_path / "audit")

    summary = json.loads(paths["summary"].read_text(encoding="utf-8"))
    assert summary["comparisons"] == []
    report = paths["report"].read_text(encoding="utf-8")
    assert "| Suite | Provider | Model | Harness mode | Harness score | Raw score |" in report
    assert "| Suite | Provider | Model | Mode | Score |" in report


def test_audit_compares_each_harness_ablation_to_raw(tmp_path):
    raw_dir = tmp_path / "raw"
    full_dir = tmp_path / "full"
    no_tools_dir = tmp_path / "no-tools"
    raw_case = CaseResult(
        suite="challenge",
        test_id="math",
        bucket="aime_style_math",
        status="fail",
        passed=False,
        prompt="What is 2+2?",
        expected_answer="4",
        raw_model_output="3",
        parsed_answer="3",
        is_valid=True,
        overall_score=0,
        scorer_version="test-scorer",
    )
    full_case = CaseResult(
        suite="challenge",
        test_id="math",
        bucket="aime_style_math",
        status="pass",
        passed=True,
        prompt="What is 2+2?",
        expected_answer="4",
        raw_model_output="4",
        parsed_answer="4",
        is_valid=True,
        overall_score=1,
        scorer_version="test-scorer",
    )
    no_tools_case = CaseResult(
        suite="challenge",
        test_id="math",
        bucket="aime_style_math",
        status="fail",
        passed=False,
        prompt="What is 2+2?",
        expected_answer="4",
        raw_model_output="4, but with extra commentary",
        parsed_answer="4, but with extra commentary",
        is_valid=True,
        overall_score=0.5,
        scorer_version="test-scorer",
    )
    _run(raw_dir, label="raw", adapter="eval-raw", cases=[raw_case])
    _run(full_dir, label="full", adapter="eval-harness-full", cases=[full_case])
    _run(no_tools_dir, label="no-tools", adapter="eval-harness-no-tools", cases=[no_tools_case])

    paths = write_audit_package([raw_dir, full_dir, no_tools_dir], tmp_path / "audit")

    summary = json.loads(paths["summary"].read_text(encoding="utf-8"))
    comparisons = sorted(summary["comparisons"], key=lambda row: row["harness_mode"])
    assert [row["harness_mode"] for row in comparisons] == ["harness_full", "harness_no_tools"]
    assert {row["harness_mode"]: row["delta"] for row in comparisons} == {
        "harness_full": 1,
        "harness_no_tools": 0.5,
    }
    assert {row["harness_mode"]: row["paired_n"] for row in comparisons} == {
        "harness_full": 1,
        "harness_no_tools": 1,
    }
    assert {row["harness_mode"]: row["delta_ci"] for row in comparisons} == {
        "harness_full": [1.0, 1.0],
        "harness_no_tools": [0.5, 0.5],
    }
    assert all(row["delta_ci_method"] == "paired_bootstrap_mean" for row in comparisons)
    coverage = sorted(summary["ablation_coverage"], key=lambda row: row["harness_mode"])
    assert [row["harness_mode"] for row in coverage] == ["harness_full", "harness_no_tools"]
    assert {row["harness_mode"]: row["status"] for row in coverage} == {
        "harness_full": "scored",
        "harness_no_tools": "scored",
    }
    assert {row["harness_mode"]: row["comparison_status"] for row in coverage} == {
        "harness_full": "paired",
        "harness_no_tools": "paired",
    }
    claim_safety = {row["id"]: row for row in summary["claim_safety"]}
    assert "2 provider/model-matched comparison row(s)" in claim_safety["raw_harness_parity"]["evidence"]
    assert claim_safety["ablation_coverage"]["status"] == "pass"
    assert "scored_modes=harness_full, harness_no_tools" in claim_safety["ablation_coverage"]["evidence"]
    assert claim_safety["lift_attribution"]["status"] == "warn"
    assert "ceiling_rows=1" in claim_safety["lift_attribution"]["evidence"]
    attribution = summary["lift_attribution"]
    assert attribution[0]["comparison_mode"] == "harness_no_tools"
    assert attribution[0]["tool_or_component_increment"] == 0.5
    assert "appears to contribute measurable lift" in attribution[0]["interpretation"]
    report = paths["report"].read_text(encoding="utf-8")
    assert "harness_no_tools" in report
    assert "Delta CI" in report
    assert "Ablation Coverage" in report
    html = paths["html"].read_text(encoding="utf-8")
    assert "Harness mode" in html
    assert "Paired N" in html
    assert "harness_no_tools" in html
    assert "Ablation Checks" in html
    assert "Lift Attribution" in html
    assert "Ablation Coverage" in html


def test_audit_warns_when_no_tools_ablation_ties_full_harness(tmp_path):
    raw_dir = tmp_path / "raw"
    full_dir = tmp_path / "full"
    no_tools_dir = tmp_path / "no-tools"
    raw_case = CaseResult(
        suite="challenge",
        test_id="tool",
        bucket="tau_style_tool_routing",
        status="fail",
        passed=False,
        prompt="Choose the best tool.",
        expected_answer="{}",
        raw_model_output="wrong",
        parsed_answer="wrong",
        is_valid=True,
        overall_score=0,
        scorer_version="test-scorer",
    )
    harness_case = CaseResult(
        suite="challenge",
        test_id="tool",
        bucket="tau_style_tool_routing",
        status="pass",
        passed=True,
        prompt="Choose the best tool.",
        expected_answer="{}",
        raw_model_output="{}",
        parsed_answer="{}",
        is_valid=True,
        overall_score=1,
        scorer_version="test-scorer",
    )
    _run(raw_dir, label="raw", adapter="eval-raw", cases=[raw_case])
    _run(full_dir, label="full", adapter="eval-harness-full", cases=[harness_case])
    _run(no_tools_dir, label="no-tools", adapter="eval-harness-no-tools", cases=[harness_case])

    paths = write_audit_package([raw_dir, full_dir, no_tools_dir], tmp_path / "audit")

    summary = json.loads(paths["summary"].read_text(encoding="utf-8"))
    attribution = summary["lift_attribution"][0]
    assert attribution["tool_or_component_increment"] == 0
    assert "not attributable to that component" in attribution["interpretation"]
    claim_safety = {row["id"]: row for row in summary["claim_safety"]}
    assert claim_safety["lift_attribution"]["status"] == "warn"
    assert "tied_full_vs_ablation=1" in claim_safety["lift_attribution"]["evidence"]
    html = paths["html"].read_text(encoding="utf-8")
    assert "ceiling / tied" in html
    assert "not evidence of tool-use lift" in html


def test_audit_marks_unconfigured_ablation_as_skipped(tmp_path):
    raw_dir = tmp_path / "raw"
    planner_dir = tmp_path / "planner"
    raw_case = CaseResult(
        suite="challenge",
        test_id="math",
        bucket="aime_style_math",
        status="pass",
        passed=True,
        prompt="What is 2+2?",
        expected_answer="4",
        raw_model_output="4",
        parsed_answer="4",
        is_valid=True,
        overall_score=1,
        scorer_version="test-scorer",
    )
    skipped_case = CaseResult(
        suite="challenge",
        test_id="math",
        bucket="aime_style_math",
        status="skipped",
        passed=False,
        prompt="What is 2+2?",
        expected_answer="4",
        is_valid=False,
        runtime_error="Ablation mode harness_planner_only is not configured.",
        overall_score=None,
        scorer_version="test-scorer",
    )
    _run(raw_dir, label="raw", adapter="eval-raw", cases=[raw_case])
    _run(planner_dir, label="planner", adapter="eval-harness-planner-only", cases=[skipped_case])

    paths = write_audit_package([raw_dir, planner_dir], tmp_path / "audit")

    summary = json.loads(paths["summary"].read_text(encoding="utf-8"))
    coverage = summary["ablation_coverage"][0]
    assert coverage["harness_mode"] == "harness_planner_only"
    assert coverage["status"] == "skipped"
    assert coverage["comparison_status"] == "no_delta"
    assert coverage["skipped_n"] == 1
    assert coverage["paired_n"] == 0
    assert coverage["skip_reason"] == "Ablation mode harness_planner_only is not configured."
    claim_safety = {row["id"]: row for row in summary["claim_safety"]}
    assert claim_safety["ablation_coverage"]["status"] == "warn"
    report = paths["report"].read_text(encoding="utf-8")
    assert "harness_planner_only" in report
    assert "Ablation mode harness_planner_only is not configured." in report


def test_audit_emits_overall_same_item_rollup(tmp_path):
    raw_dir = tmp_path / "raw"
    harness_dir = tmp_path / "harness"
    raw_cases = [
        CaseResult(
            suite="challenge",
            test_id="math",
            bucket="aime_style_math",
            status="fail",
            passed=False,
            prompt="What is 2+2?",
            expected_answer="4",
            raw_model_output="3",
            parsed_answer="3",
            is_valid=True,
            overall_score=0,
            scorer_version="test-scorer",
        ),
        CaseResult(
            suite="challenge",
            test_id="tool",
            bucket="tau_style_tool_routing",
            status="pass",
            passed=True,
            prompt="Choose a tool.",
            expected_answer='{"tool":"time_now"}',
            raw_model_output='{"tool":"time_now"}',
            parsed_answer='{"tool":"time_now"}',
            is_valid=True,
            overall_score=1,
            scorer_version="test-scorer",
        ),
    ]
    harness_cases = [
        CaseResult(
            suite="challenge",
            test_id="math",
            bucket="aime_style_math",
            status="pass",
            passed=True,
            prompt="What is 2+2?",
            expected_answer="4",
            raw_model_output="4",
            parsed_answer="4",
            is_valid=True,
            overall_score=1,
            scorer_version="test-scorer",
        ),
        CaseResult(
            suite="challenge",
            test_id="tool",
            bucket="tau_style_tool_routing",
            status="pass",
            passed=True,
            prompt="Choose a tool.",
            expected_answer='{"tool":"time_now"}',
            raw_model_output='{"tool":"time_now"}',
            parsed_answer='{"tool":"time_now"}',
            is_valid=True,
            overall_score=1,
            scorer_version="test-scorer",
        ),
    ]
    _run(raw_dir, label="raw", adapter="eval-raw", cases=raw_cases, target="meaningful_proxy")
    _run(harness_dir, label="harness", adapter="eval-harness-full", cases=harness_cases, target="meaningful_proxy")

    paths = write_audit_package([raw_dir, harness_dir], tmp_path / "audit")

    summary = json.loads(paths["summary"].read_text(encoding="utf-8"))
    rollup = next(row for row in summary["rollups"] if row["target"] == "meaningful_proxy" and row["mode"] == "harness_full")
    assert rollup["n"] == 2
    assert rollup["suite_count"] == 2
    assert rollup["item_count"] == 2
    comparison = summary["rollup_comparisons"][0]
    assert comparison["target"] == "meaningful_proxy"
    assert comparison["raw_score"] == 0.5
    assert comparison["harness_score"] == 1
    assert comparison["delta"] == 0.5
    assert comparison["paired_n"] == 2
    assert comparison["suite_count"] == 2
    assert comparison["item_count"] == 2
    report = paths["report"].read_text(encoding="utf-8")
    assert "Overall Same-Item Rollups" in report
    assert "meaningful_proxy" in report
    html = paths["html"].read_text(encoding="utf-8")
    assert "Overall Same-Item Rollups" in html
    assert "Meaningful Proxy shows measurable harness lift" in html


def test_audit_surfaces_sir_judge_disagreement(tmp_path):
    harness_dir = tmp_path / "harness"
    _run(
        harness_dir,
        label="harness",
        adapter="sir-thaddeus",
        cases=[
            CaseResult(
                suite="challenge",
                test_id="judge-too-generous",
                bucket="tau_style_tool_routing",
                status="fail",
                passed=False,
                prompt="Return exactly the requested JSON.",
                expected_answer='{"tool":"calendar_lookup"}',
                raw_model_output='{"tool":"calendar_lookup","extra":"commentary"}',
                parsed_answer='{"tool":"calendar_lookup","extra":"commentary"}',
                is_valid=True,
                overall_score=0,
                metric_scores={"sir_harness_score": 0.96},
                harness_trace={"sir_status": "pass", "sir_passed": True},
                scorer_version="test-scorer",
            ),
            CaseResult(
                suite="challenge",
                test_id="judge-too-strict",
                bucket="instruction_contract",
                status="pass",
                passed=True,
                prompt="Return OK.",
                expected_answer="OK",
                raw_model_output="OK",
                parsed_answer="OK",
                is_valid=True,
                overall_score=1,
                metric_scores={"sir_harness_score": 0.0},
                harness_trace={"sir_status": "fail", "sir_passed": False},
                scorer_version="test-scorer",
            ),
        ],
    )

    paths = write_audit_package([harness_dir], tmp_path / "audit")

    rows = [
        json.loads(line)
        for line in paths["results"].read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    generous = next(row for row in rows if row["item_id"] == "judge-too-generous")
    strict = next(row for row in rows if row["item_id"] == "judge-too-strict")
    assert generous["harness_judge_passed"] is True
    assert generous["harness_judge_status"] == "pass"
    assert generous["harness_judge_score"] == 0.96
    assert generous["scoring_disagreement"] is True
    assert strict["scoring_disagreement"] is True

    summary = json.loads(paths["summary"].read_text(encoding="utf-8"))
    by_suite = {row["suite_id"]: row for row in summary["summary"]}
    assert by_suite["tau_style_tool_routing"]["scoring_disagreement_count"] == 1
    assert by_suite["tau_style_tool_routing"]["scoring_disagreement_rate"] == 1
    assert any(
        "Sir judge/deterministic scorer disagreement is 100.0%" in flag["message"]
        for flag in summary["red_flags"]
    )
    assert "Judge disagreement" in paths["report"].read_text(encoding="utf-8")
    failures = paths["failures"].read_text(encoding="utf-8")
    assert "Sir judge: status=pass, passed=True, score=0.960" in failures


def test_audit_infers_prompt_and_tokens_from_legacy_direct_artifact(tmp_path):
    run_dir = tmp_path / "legacy"
    raw_artifacts = run_dir / "raw"
    raw_artifacts.mkdir(parents=True)
    (raw_artifacts / "case.json").write_text(
        json.dumps(
            {
                "prompt": "Reply with 4.",
                "text": "4",
                "response": {
                    "usage": {
                        "prompt_tokens": 7,
                        "completion_tokens": 1,
                        "total_tokens": 8,
                    }
                },
            }
        ),
        encoding="utf-8",
    )
    _run(
        run_dir,
        label="legacy",
        adapter="direct-lmstudio",
        cases=[
            CaseResult(
                suite="legacy",
                test_id="case",
                status="pass",
                passed=True,
                overall_score=1,
                artifact_path=str(raw_artifacts),
            )
        ],
    )

    paths = write_audit_package([run_dir], tmp_path / "audit")

    row = json.loads(paths["results"].read_text(encoding="utf-8").strip())
    assert row["prompt"] == "Reply with 4."
    assert row["raw_model_output"] == "4"
    assert row["total_tokens"] == 8


def test_audit_expands_lm_eval_sample_jsonl(tmp_path):
    run_dir = tmp_path / "aime-ref"
    sample_dir = run_dir / "reference-output" / "model"
    sample_dir.mkdir(parents=True)
    (sample_dir / "samples_aime25_2026-01-01T00-00-00.jsonl").write_text(
        json.dumps(
            {
                "doc_id": 0,
                "target": "70",
                "arguments": {"gen_args_0": {"arg_0": "Question: first\nAnswer:", "arg_1": {"temperature": 0, "max_gen_toks": 128}}},
                "filtered_resps": ["70"],
                "metrics": ["exact_match"],
                "exact_match": 1,
            }
        )
        + "\n"
        + json.dumps(
            {
                "doc_id": 1,
                "target": "11",
                "arguments": {"gen_args_0": {"arg_0": "Question: second\nAnswer:", "arg_1": {"temperature": 0}}},
                "filtered_resps": ["[invalid]"],
                "metrics": ["exact_match"],
                "exact_match": 0,
            }
        )
        + "\n",
        encoding="utf-8",
    )
    _run(
        run_dir,
        label="aime-ref",
        adapter="reference",
        cases=[
            CaseResult(
                suite="aime",
                test_id="aggregate",
                status="score",
                passed=False,
                overall_score=0.5,
            )
        ],
    )
    record = json.loads((run_dir / "run.json").read_text(encoding="utf-8"))
    record["metadata"]["benchmark_family"] = "AIME 2025"
    record["metadata"]["leaderboard_comparable"] = True
    record["metadata"]["score_kind"] = "exact_match"
    (run_dir / "run.json").write_text(json.dumps(record), encoding="utf-8")

    paths = write_audit_package([run_dir], tmp_path / "audit")

    rows = [json.loads(line) for line in paths["results"].read_text(encoding="utf-8").splitlines()]
    assert len(rows) == 2
    assert rows[0]["suite_id"] == "AIME 2025"
    assert rows[0]["score"] == 1
    assert rows[1]["score"] is None
    assert rows[1]["is_valid"] is False
    summary = json.loads(paths["summary"].read_text(encoding="utf-8"))
    raw_summary = summary["summary"][0]
    assert raw_summary["n"] == 2
    assert raw_summary["scored_n"] == 1
    assert raw_summary["invalid_rate"] == 0.5
