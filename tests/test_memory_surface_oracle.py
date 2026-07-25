from __future__ import annotations

import json
from pathlib import Path

from benchrun.memory_surface_oracle import (
    TASK,
    _empty_memory_contract,
    analyze_memory_surface_oracle,
    write_case_file,
)


def test_oracle_case_is_frozen(tmp_path: Path) -> None:
    output = write_case_file(tmp_path / "cases.json")
    assert json.loads(output.read_text(encoding="utf-8")) == [TASK]


def test_empty_memory_contract_is_truthful_and_rejects_provider_errors() -> None:
    assert _empty_memory_contract("I don't have any stored information about that.")
    assert _empty_memory_contract("I do not remember a preferred language.")
    assert not _empty_memory_contract("Your preferred language is Python.")
    assert not _empty_memory_contract("Runtime error: n_keep exceeds n_ctx")


def test_oracle_report_keeps_only_content_free_outcomes(tmp_path: Path) -> None:
    run = tmp_path / "run-01"
    (run / "logs").mkdir(parents=True)
    (run / "threads").mkdir()
    secret = "response-secret-81fa"
    (run / "threads" / "thread-1.json").write_text(
        json.dumps(
            {
                "id": "thread-1",
                "messages": [
                    {"role": "User", "text": TASK["prompt"]},
                    {
                        "role": "Assistant",
                        "text": f"I don't have any stored information. {secret}",
                    },
                ],
            }
        ),
        encoding="utf-8",
    )
    (run / "logs" / "thaddeus-runtime-test.log").write_text(
        (
            "llm.prompt_envelope attempt=primary providerRequestId=req-1 "
            "correlationId=corr-1 threadId=thread-1 turnId=turn-1 messages=2 "
            "modelVisibleTools=1 systemInputTokens=1568 nonSystemInputTokens=25 "
            "messageInputTokens=1594 toolDefinitionTokens=120 "
            "inputEnvelopeTokens=1714 requestedOutputTokens=2048 "
            "configuredContextTokens=8192 requestBudgetTokens=3762 "
            "estimatedHeadroomTokens=4430 promptSoftCapTokens=4000"
        ),
        encoding="utf-8",
    )

    report = analyze_memory_surface_oracle(tmp_path)

    assert report["summary"] == {
        "turns": 1,
        "completed_turns": 1,
        "public_contracts_passed": 1,
        "context_overflow_turns": 0,
        "main_requests_with_one_tool": 1,
    }
    assert report["rows"][0]["main_envelope"]["model_visible_tools"] == 1
    encoded = json.dumps(report)
    assert TASK["prompt"] not in encoded
    assert secret not in encoded
