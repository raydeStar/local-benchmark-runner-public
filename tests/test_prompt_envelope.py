from __future__ import annotations

import json
from pathlib import Path

from benchrun.prompt_envelope import (
    TASKS,
    analyze_prompt_envelope_campaign,
    write_case_file,
)


def test_frozen_prompt_envelope_cases_are_unique(tmp_path: Path) -> None:
    assert len(TASKS) == 4
    assert len({task["id"] for task in TASKS}) == 4
    assert len({task["prompt"] for task in TASKS}) == 4
    output = write_case_file(tmp_path / "cases.json")
    assert len(json.loads(output.read_text(encoding="utf-8"))) == 4


def test_report_is_content_free_and_attributes_tool_surface_overflow(
    tmp_path: Path,
) -> None:
    task = next(task for task in TASKS if task["id"] == "explicit_memory_recall")
    run = tmp_path / "run-01"
    (run / "logs").mkdir(parents=True)
    (run / "threads").mkdir()
    (run / "threads" / "thread-1.json").write_text(
        json.dumps(
            {
                "id": "thread-1",
                "messages": [
                    {"role": "User", "text": task["prompt"]},
                    {"role": "Assistant", "text": "content-secret"},
                ],
            }
        ),
        encoding="utf-8",
    )
    (run / "logs" / "thaddeus-runtime-test.log").write_text(
        "\n".join(
            [
                (
                    "llm.prompt_envelope attempt=primary providerRequestId=req-1 "
                    "correlationId=corr-1 threadId=thread-1 turnId=turn-1 messages=4 "
                    "modelVisibleTools=12 systemInputTokens=4000 nonSystemInputTokens=300 "
                    "messageInputTokens=4300 toolDefinitionTokens=2200 "
                    "inputEnvelopeTokens=6500 requestedOutputTokens=2048 "
                    "configuredContextTokens=8192 requestBudgetTokens=8548 "
                    "estimatedHeadroomTokens=-356 promptSoftCapTokens=4000"
                ),
                "assistant_router.lm_unreachable threadId=thread-1 turnId=turn-1",
                "provider error n_keep: 9000 n_ctx: 8192",
            ]
        ),
        encoding="utf-8",
    )

    report = analyze_prompt_envelope_campaign(tmp_path)

    assert report["summary"]["diagnosis"] == "tool_surface_dominant"
    assert report["summary"]["explicit_memory_overflow"] is True
    assert report["summary"]["provider_attempts"] == 1
    assert report["summary"]["envelope_records"] == 1
    encoded = json.dumps(report)
    assert task["prompt"] not in encoded
    assert "content-secret" not in encoded


def test_overflow_inside_estimated_budget_reports_estimator_gap(tmp_path: Path) -> None:
    task = next(task for task in TASKS if task["id"] == "explicit_memory_recall")
    run = tmp_path / "run-01"
    (run / "logs").mkdir(parents=True)
    (run / "threads").mkdir()
    (run / "threads" / "thread-2.json").write_text(
        json.dumps(
            {
                "id": "thread-2",
                "messages": [{"role": "User", "text": task["prompt"]}],
            }
        ),
        encoding="utf-8",
    )
    (run / "logs" / "thaddeus-runtime-test.log").write_text(
        "\n".join(
            [
                (
                    "llm.prompt_envelope attempt=primary providerRequestId=req-2 "
                    "correlationId=corr-2 threadId=thread-2 turnId=turn-2 messages=2 "
                    "modelVisibleTools=0 systemInputTokens=2000 nonSystemInputTokens=100 "
                    "messageInputTokens=2100 toolDefinitionTokens=0 "
                    "inputEnvelopeTokens=2100 requestedOutputTokens=2048 "
                    "configuredContextTokens=8192 requestBudgetTokens=4148 "
                    "estimatedHeadroomTokens=4044 promptSoftCapTokens=4000"
                ),
                "assistant_router.lm_unreachable threadId=thread-2 turnId=turn-2",
                "provider error n_keep: 9000 n_ctx: 8192",
            ]
        ),
        encoding="utf-8",
    )

    report = analyze_prompt_envelope_campaign(tmp_path)

    assert report["summary"]["diagnosis"] == "estimator_inadequate"
