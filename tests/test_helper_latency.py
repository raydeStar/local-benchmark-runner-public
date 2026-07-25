from __future__ import annotations

import hashlib
import json
from pathlib import Path

import benchrun.helper_latency as helper_latency
from benchrun.helper_latency import analyze_helper_latency_campaign


def test_analyzes_helper_calls_without_exporting_prompt_or_response(
    tmp_path: Path, monkeypatch
):
    greeting_prompt = "synthetic prompt alpha"
    utility_prompt = "synthetic prompt beta"
    monkeypatch.setattr(
        helper_latency,
        "_PROMPT_HASH_TO_CATEGORY",
        {
            hashlib.sha256(greeting_prompt.encode("utf-8")).hexdigest(): "greeting",
            hashlib.sha256(utility_prompt.encode("utf-8")).hexdigest(): "utility",
        },
    )
    run = tmp_path / "run-01"
    for name in ("logs", "threads", "turns"):
        (run / name).mkdir(parents=True, exist_ok=True)

    _write_thread(
        run / "threads" / "greeting.json",
        "thread-greeting",
        "turn-greeting",
        greeting_prompt,
        "synthetic response alpha",
        "2026-07-16T10:00:00+00:00",
        "2026-07-16T10:00:01+00:00",
    )
    _write_thread(
        run / "threads" / "utility.json",
        "thread-utility",
        "turn-utility",
        utility_prompt,
        "synthetic response beta",
        "2026-07-16T10:00:02+00:00",
        "2026-07-16T10:00:02.200000+00:00",
    )

    lines = [
        "mcp.client.ready",
        _provider("thread-greeting", 100),
        _step("thread-greeting", "MemoryContext", "continue", 110),
        _step("thread-greeting", "FootmanRouter", "continue", 1),
        _provider("thread-greeting", 300),
        _step("thread-greeting", "ToolLoop", "continue", 305),
        _provider("thread-greeting", 150),
        _step("thread-greeting", "CompletionValidation", "continue", 155),
        "COMPLETION_VALIDATION_DECISION thread_id=thread-greeting turn_id=turn-greeting "
        "outcome=complete path=helper_llm passed=True repair_needed=False elapsed_ms=155",
        _step("thread-greeting", "ResponseComposer", "terminate", 1),
        "PIPELINE_TIMING thread_id=thread-greeting turn_id=turn-greeting "
        "outcome=terminate elapsed_ms=600",
        "routing.latency threadId=thread-greeting stage=pipeline_complete "
        "elapsedMs=620 durationMs=1",
        "routing.latency threadId=thread-greeting stage=first_ui_delta elapsedMs=650 durationMs=1",
        "PROMPT_ASSEMBLY_TIMING thread_id=thread-greeting elapsed_ms=2",
        _step("thread-utility", "UtilityFastPath", "terminate", 50),
        "PIPELINE_TIMING thread_id=thread-utility turn_id=turn-utility "
        "outcome=terminate elapsed_ms=50",
        "routing.latency threadId=thread-utility stage=pipeline_complete elapsedMs=55 durationMs=1",
        "routing.latency threadId=thread-utility stage=first_ui_delta elapsedMs=60 durationMs=1",
    ]
    (run / "logs" / "thaddeus-runtime-test.log").write_text("\n".join(lines), encoding="utf-8")
    audit = {
        "action": "MEMORY_CLASSIFICATION_TIMING",
        "details": {
            "turn_id": "turn-greeting",
            "path": "helper_llm",
            "decision": "Suppress",
            "duration_ms": 100,
        },
    }
    (run / "logs" / "audit.jsonl").write_text(json.dumps(audit) + "\n", encoding="utf-8")
    traces = [
        {
            "type": "chat.turn.start",
            "correlationId": "turn-greeting",
            "payload": {"threadId": "thread-greeting", "messageId": "turn-greeting"},
        },
        {
            "type": "chat.footman.decision",
            "correlationId": "turn-greeting",
            "payload": {
                "reasonCode": "heuristic_greeting",
                "elapsedMs": 1,
                "toolsKept": 9,
                "toolsTotal": 60,
            },
        },
    ]
    (run / "turns" / "turn-greeting.jsonl").write_text(
        "\n".join(json.dumps(trace) for trace in traces) + "\n", encoding="utf-8"
    )

    report = analyze_helper_latency_campaign(tmp_path)

    assert report["summary"]["turns"] == 2
    assert report["summary"]["provider_calls"] == 3
    assert report["summary"]["memory_helper_llm_turns"] == 1
    assert report["summary"]["validator_helper_llm_turns"] == 1
    assert report["summary"]["deterministic_terminations"] == 1
    assert report["summary"]["context_overflow_turns"] == 0
    assert report["helper_stages"]["CompletionValidator"]["ordinary_activated_turns"] == 1
    serialized = json.dumps(report)
    assert greeting_prompt not in serialized
    assert utility_prompt not in serialized
    assert "synthetic response" not in serialized


def test_attributes_repair_generation_without_exporting_content(tmp_path: Path, monkeypatch):
    prompt = "synthetic repair prompt"
    monkeypatch.setattr(
        helper_latency,
        "_PROMPT_HASH_TO_CATEGORY",
        {hashlib.sha256(prompt.encode("utf-8")).hexdigest(): "reasoning"},
    )
    run = tmp_path / "run-01"
    for name in ("logs", "threads", "turns"):
        (run / name).mkdir(parents=True, exist_ok=True)
    _write_thread(
        run / "threads" / "repair.json",
        "thread-repair",
        "turn-repair",
        prompt,
        "synthetic final response",
        "2026-07-16T10:00:00+00:00",
        "2026-07-16T10:00:01+00:00",
    )
    lines = [
        "mcp.client.ready",
        _provider("thread-repair", 200),
        "COMPLETION_VALIDATION_DECISION thread_id=thread-repair turn_id=turn-repair "
        "outcome=complete path=heuristic passed=False repair_needed=True elapsed_ms=1",
        _provider("thread-repair", 150),
        _provider("thread-repair", 100),
        "COMPLETION_REPAIR_TIMING thread_id=thread-repair turn_id=turn-repair "
        "outcome=complete_original_retained changed=False attempts=1 "
        "generated_nonempty=True generated_changed=True passed_revalidation=False "
        "adopted=False elapsed_ms=255",
        _step("thread-repair", "CompletionValidation", "continue", 260),
        "PIPELINE_TIMING thread_id=thread-repair turn_id=turn-repair "
        "outcome=terminate elapsed_ms=500",
    ]
    (run / "logs" / "thaddeus-runtime-test.log").write_text(
        "\n".join(lines), encoding="utf-8"
    )

    report = analyze_helper_latency_campaign(tmp_path)

    row = report["rows"][0]
    assert row["completion_repair_attempt_count"] == 1
    assert row["completion_repair_generated_nonempty"] is True
    assert row["completion_repair_generated_changed"] is True
    assert row["completion_repair_passed_revalidation"] is False
    assert row["completion_repair_adopted"] is False
    assert report["summary"]["repair_attributed_attempts"] == 1
    assert report["summary"]["repair_changed_rejected"] == 1
    serialized = json.dumps(report)
    assert prompt not in serialized
    assert "synthetic final response" not in serialized


def test_marks_missing_mcp_runs_invalid(tmp_path: Path):
    run = tmp_path / "run-01"
    (run / "logs").mkdir(parents=True)
    (run / "logs" / "thaddeus-runtime-test.log").write_text(
        "mcp.server.missing path=example", encoding="utf-8"
    )

    report = analyze_helper_latency_campaign(tmp_path)

    assert report["summary"]["turns"] == 0
    assert report["invalid_runs"] == [{"run": "run-01", "reason": "MCP server missing"}]


def test_explicit_memory_public_contract_rejects_stub_and_accepts_empty_memory(
    tmp_path: Path, monkeypatch
):
    stub_prompt = "synthetic memory prompt alpha"
    valid_prompt = "synthetic memory prompt beta"
    monkeypatch.setattr(
        helper_latency,
        "_PROMPT_HASH_TO_CATEGORY",
        {
            hashlib.sha256(stub_prompt.encode("utf-8")).hexdigest(): "explicit_memory",
            hashlib.sha256(valid_prompt.encode("utf-8")).hexdigest(): "explicit_memory",
        },
    )
    run = tmp_path / "run-01"
    (run / "logs").mkdir(parents=True)
    (run / "threads").mkdir()
    (run / "logs" / "thaddeus-runtime-test.log").write_text(
        "mcp.client.ready", encoding="utf-8"
    )
    _write_thread(
        run / "threads" / "stub.json",
        "thread-stub",
        "turn-stub",
        stub_prompt,
        "This is a stubbed reply.",
        "2026-07-16T10:00:00+00:00",
        "2026-07-16T10:00:01+00:00",
    )
    _write_thread(
        run / "threads" / "valid.json",
        "thread-valid",
        "turn-valid",
        valid_prompt,
        "I don’t have any stored information about that yet.",
        "2026-07-16T10:00:02+00:00",
        "2026-07-16T10:00:03+00:00",
    )

    report = analyze_helper_latency_campaign(tmp_path)

    assert report["summary"]["turns"] == 2
    assert report["summary"]["public_checks_passed"] == 1
    assert report["categories"]["explicit_memory"]["passed"] == 1


def _write_thread(
    path: Path,
    thread_id: str,
    turn_id: str,
    prompt: str,
    response: str,
    started: str,
    completed: str,
) -> None:
    payload = {
        "id": thread_id,
        "messages": [
            {"id": turn_id, "role": "user", "text": prompt, "createdAt": started},
            {"id": "assistant", "role": "assistant", "text": response, "createdAt": completed},
        ],
    }
    path.write_text(json.dumps(payload), encoding="utf-8")


def _provider(thread: str, duration: int) -> str:
    return (
        f"llm.request_completed threadId={thread} task=Chat background=false "
        f"queueWaitMs=0 durationMs={duration}"
    )


def _step(thread: str, step: str, outcome: str, duration: int) -> str:
    return (
        f"PIPELINE_STEP_TIMING thread_id={thread} step_index=1 step={step} "
        f"outcome={outcome} elapsed_ms={duration}"
    )
