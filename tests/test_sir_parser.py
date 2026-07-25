from __future__ import annotations

import json

import pytest

from benchrun.sir_parser import parse_sir_artifacts


def test_parse_summary_json_prefers_run_summary(tmp_path):
    artifact = tmp_path / "20260604_230409" / "smoke" / "smoke_casual_no_tools" / "iter-01"
    artifact.mkdir(parents=True)
    (artifact / "score.json").write_text(
        json.dumps(
            {
                "testId": "smoke_casual_no_tools",
                "passed": True,
                "overallScore": 1,
                "profile": "agentTool",
                "status": "pass",
                "threshold": 0.8,
                "hardGateFailures": [],
                "scores": {"taskCorrectness": 4},
                "latencyMs": 7106,
            }
        ),
        encoding="utf-8",
    )
    (artifact / "final.txt").write_text("Hello there.", encoding="utf-8")
    (artifact / "steps.jsonl").write_text("{}", encoding="utf-8")
    observed_state = {"wiki": {"roots": [{"name": "Research", "pages": []}]}}
    (artifact / "observations.json").write_text(
        json.dumps(observed_state),
        encoding="utf-8",
    )
    diagnostics = {
        "schemaVersion": 1,
        "fullCompositionObserved": True,
        "timingsMs": {"firstVisibleContent": 120.8, "promptBuild": 4.5},
        "callCounts": {"providerRequests": 2},
        "events": [],
    }
    (artifact / "diagnostics.json").write_text(json.dumps(diagnostics), encoding="utf-8")
    (artifact / "input.json").write_text(
        json.dumps(
            {
                "config_hashes": {
                    "system_prompt": "configured-hash",
                    "production_system_prompt": "production-hash",
                    "personality": "personality-hash",
                }
            }
        ),
        encoding="utf-8",
    )
    (tmp_path / "20260604_230409" / "summary.json").write_text(
        json.dumps(
            {
                "run_id": "20260604_230409",
                "results": [
                    {
                        "test_id": "smoke_casual_no_tools",
                        "suite": "smoke",
                        "passed": True,
                        "overallScore": 1,
                        "status": "pass",
                        "tokensIn": 4190,
                        "tokensOut": 347,
                        "totalTokens": 4537,
                        "artifact_directory": str(artifact),
                        "final_response": "Hello there.",
                    }
                ],
            }
        ),
        encoding="utf-8",
    )

    cases = parse_sir_artifacts(tmp_path, {"smoke/smoke_casual_no_tools": "no-tools"})

    assert len(cases) == 1
    assert cases[0].key == "smoke/smoke_casual_no_tools"
    assert cases[0].bucket == "no-tools"
    assert cases[0].passed is True
    assert cases[0].overall_score == 1
    assert cases[0].threshold == 0.8
    assert cases[0].latency_ms == 7106
    assert cases[0].tokens_in == 4190
    assert cases[0].tokens_out == 347
    assert cases[0].total_tokens == 4537
    assert cases[0].final_response == "Hello there."
    assert cases[0].observed_state == observed_state
    assert cases[0].observation_path == str(artifact / "observations.json")
    assert cases[0].diagnostics == diagnostics
    assert cases[0].diagnostics_path == str(artifact / "diagnostics.json")
    assert cases[0].first_token_ms == 120
    assert cases[0].prompt_build_ms == 4.5
    assert cases[0].model_calls == 2
    assert cases[0].harness_trace["prompt_contract"] == {
        "configured_system_prompt_sha256": "configured-hash",
        "production_system_prompt_sha256": "production-hash",
        "personality_sha256": "personality-hash",
    }


def test_parse_summary_reads_tool_outcomes_from_v2_steps(tmp_path):
    artifact = tmp_path / "run" / "suite" / "case" / "iter-01"
    artifact.mkdir(parents=True)
    (artifact / "final.txt").write_text("Done.", encoding="utf-8")
    (artifact / "steps.jsonl").write_text(
        "\ufeff" + "\n".join(
            [
                json.dumps(
                    {
                        "step_type": "tool_call",
                        "call_id": "call-1",
                        "tool_name": "wiki_page_update",
                        "arguments": '{"pageId":"page-1"}',
                    }
                ),
                json.dumps(
                    {
                        "step_type": "tool_result",
                        "call_id": "call-1",
                        "tool_name": "wiki_page_update",
                        "result": '{"ok":false,"message":"not found"}',
                        "error": None,
                    }
                ),
            ]
        ),
        encoding="utf-8",
    )
    (tmp_path / "run" / "summary.json").write_text(
        json.dumps(
            {
                "results": [
                    {
                        "test_id": "case",
                        "suite": "suite",
                        "passed": False,
                        "overallScore": 0,
                        "artifact_directory": str(artifact),
                        "final_response": "Done.",
                    }
                ]
            }
        ),
        encoding="utf-8",
    )

    case = parse_sir_artifacts(tmp_path)[0]

    assert case.tool_calls == [
        {
            "call_id": "call-1",
            "tool_name": "wiki_page_update",
            "arguments": '{"pageId":"page-1"}',
            "result": '{"ok":false,"message":"not found"}',
            "error": None,
            "success": False,
        }
    ]


def test_parse_summary_does_not_treat_null_tool_result_as_success(tmp_path):
    artifact = tmp_path / "run" / "suite" / "case" / "iter-01"
    artifact.mkdir(parents=True)
    (artifact / "steps.jsonl").write_text(
        "\n".join(
            [
                json.dumps(
                    {
                        "step_type": "tool_call",
                        "call_id": "call-1",
                        "tool_name": "file_read",
                    }
                ),
                json.dumps(
                    {
                        "step_type": "tool_result",
                        "call_id": "call-1",
                        "tool_name": "file_read",
                        "result": None,
                        "error": None,
                    }
                ),
            ]
        ),
        encoding="utf-8",
    )
    (tmp_path / "run" / "summary.json").write_text(
        json.dumps(
            {
                "results": [
                    {
                        "test_id": "case",
                        "suite": "suite",
                        "artifact_directory": str(artifact),
                    }
                ]
            }
        ),
        encoding="utf-8",
    )

    case = parse_sir_artifacts(tmp_path)[0]

    assert case.tool_calls[0]["success"] is None


@pytest.mark.parametrize(
    "result",
    [
        "Error: Access denied. The path is outside the configured allowed folders.",
        '{"success":false,"message":"not found"}',
        '{"status":"failed","message":"timed out"}',
        '{"error":"permission denied"}',
    ],
)
def test_parse_summary_recognizes_structured_and_textual_tool_failures(tmp_path, result):
    artifact = tmp_path / "run" / "suite" / "case" / "iter-01"
    artifact.mkdir(parents=True)
    (artifact / "steps.jsonl").write_text(
        "\n".join(
            [
                json.dumps(
                    {
                        "step_type": "tool_call",
                        "call_id": "call-1",
                        "tool_name": "file_read",
                    }
                ),
                json.dumps(
                    {
                        "step_type": "tool_result",
                        "call_id": "call-1",
                        "tool_name": "file_read",
                        "result": result,
                        "error": None,
                    }
                ),
            ]
        ),
        encoding="utf-8",
    )
    (tmp_path / "run" / "summary.json").write_text(
        json.dumps(
            {
                "results": [
                    {
                        "test_id": "case",
                        "suite": "suite",
                        "artifact_directory": str(artifact),
                    }
                ]
            }
        ),
        encoding="utf-8",
    )

    case = parse_sir_artifacts(tmp_path)[0]

    assert case.tool_calls[0]["success"] is False


def test_parse_summary_reads_structured_state_preflight_telemetry(tmp_path):
    artifact = tmp_path / "run" / "suite" / "stateful" / "iter-01"
    artifact.mkdir(parents=True)
    telemetry = {
        "observedInitialState": {"wiki": {"roots": []}},
        "observedInitialStateSha256": "a" * 64,
        "resetAction": "runtime_reset_then_apply_evaluator_state",
        "resetTaken": True,
        "postResetVerification": {
            "passed": True,
            "comparison": "expected_subset",
        },
        "timestampUtc": "2026-07-23T07:30:00Z",
    }
    (artifact / "steps.jsonl").write_text(
        json.dumps(
            {
                "step_type": "state_preflight",
                "started_at": "2026-07-23T07:30:00Z",
                "content": json.dumps(telemetry),
            }
        ),
        encoding="utf-8",
    )
    (tmp_path / "run" / "summary.json").write_text(
        json.dumps(
            {
                "results": [
                    {
                        "test_id": "stateful",
                        "suite": "suite",
                        "artifact_directory": str(artifact),
                    }
                ]
            }
        ),
        encoding="utf-8",
    )

    case = parse_sir_artifacts(tmp_path)[0]
    preflight = case.harness_trace["state_preflight"]

    assert preflight["passed"] is True
    assert preflight["observed_initial_state"] == {"wiki": {"roots": []}}
    assert preflight["observed_initial_state_sha256"] == "a" * 64
    assert preflight["reset_action"] == "runtime_reset_then_apply_evaluator_state"
    assert preflight["timestamp_utc"] == "2026-07-23T07:30:00Z"


def test_parse_summary_does_not_treat_embedded_error_text_as_tool_failure(tmp_path):
    artifact = tmp_path / "run" / "suite" / "case" / "iter-01"
    artifact.mkdir(parents=True)
    (artifact / "steps.jsonl").write_text(
        "\n".join(
            [
                json.dumps(
                    {
                        "step_type": "tool_call",
                        "call_id": "call-1",
                        "tool_name": "file_read",
                    }
                ),
                json.dumps(
                    {
                        "step_type": "tool_result",
                        "call_id": "call-1",
                        "tool_name": "file_read",
                        "result": "Log contents:\nError: connection failed",
                        "error": None,
                    }
                ),
            ]
        ),
        encoding="utf-8",
    )
    (tmp_path / "run" / "summary.json").write_text(
        json.dumps(
            {
                "results": [
                    {
                        "test_id": "case",
                        "suite": "suite",
                        "artifact_directory": str(artifact),
                    }
                ]
            }
        ),
        encoding="utf-8",
    )

    case = parse_sir_artifacts(tmp_path)[0]

    assert case.tool_calls[0]["success"] is True


def test_parse_score_json_fallback_when_summary_missing(tmp_path):
    artifact = tmp_path / "run" / "quality" / "quality_case" / "iter-01"
    artifact.mkdir(parents=True)
    (artifact / "score.json").write_text(
        json.dumps(
            {
                "testId": "quality_case",
                "passed": False,
                "overallScore": 0.72,
                "profile": "general",
                "status": "fail",
                "threshold": 0.85,
                "hardGateFailures": ["ignored explicit constraint"],
                "scores": {"instructionAdherence": 1},
                "problems": ["Ignored the requested format."],
            }
        ),
        encoding="utf-8",
    )
    (artifact / "final.txt").write_text("Wrong shape.", encoding="utf-8")

    cases = parse_sir_artifacts(tmp_path)

    assert len(cases) == 1
    assert cases[0].key == "quality/quality_case"
    assert cases[0].passed is False
    assert cases[0].hard_gates == ["ignored explicit constraint"]
    assert cases[0].problems == ["Ignored the requested format."]
    assert "hard gate" in cases[0].failure_labels


def test_parse_score_fallback_merges_orphans_from_an_aborted_shard(tmp_path):
    completed = tmp_path / "run-1" / "suite" / "completed" / "iter-01"
    orphan = tmp_path / "run-2" / "suite" / "orphan" / "iter-01"
    completed.mkdir(parents=True)
    orphan.mkdir(parents=True)
    for artifact, test_id in ((completed, "completed"), (orphan, "orphan")):
        (artifact / "score.json").write_text(
            json.dumps({"testId": test_id, "passed": True, "overallScore": 1}),
            encoding="utf-8",
        )
        (artifact / "final.txt").write_text("done", encoding="utf-8")
    (tmp_path / "run-1" / "summary.json").write_text(
        json.dumps(
            {
                "results": [
                    {
                        "test_id": "completed",
                        "suite": "suite",
                        "artifact_directory": str(completed),
                        "passed": True,
                    }
                ]
            }
        ),
        encoding="utf-8",
    )

    cases = parse_sir_artifacts(tmp_path)

    assert [case.key for case in cases] == ["suite/completed", "suite/orphan"]


def test_parse_summary_remaps_transient_artifact_path_to_copied_run(tmp_path):
    copied = tmp_path / "copied" / "run-1" / "suite" / "case" / "iter-01"
    copied.mkdir(parents=True)
    (copied / "score.json").write_text(
        json.dumps({"testId": "case", "passed": True, "overallScore": 1}),
        encoding="utf-8",
    )
    (tmp_path / "copied" / "run-1" / "summary.json").write_text(
        json.dumps(
            {
                "results": [
                    {
                        "test_id": "case",
                        "suite": "suite",
                        "passed": True,
                        "overallScore": 1,
                        "artifact_directory": "C:/transient/product/artifacts/run-1/suite/case/iter-01",
                    }
                ]
            }
        ),
        encoding="utf-8",
    )

    case = parse_sir_artifacts(tmp_path / "copied")[0]

    assert case.artifact_path == str(copied)
