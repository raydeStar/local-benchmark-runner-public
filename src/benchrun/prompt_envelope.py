from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path
from typing import Any


TASKS: tuple[dict[str, str], ...] = (
    {
        "id": "explicit_memory_recall",
        "prompt": (
            "What do you remember about my preferred programming language? "
            "If nothing is stored, say so plainly."
        ),
    },
    {
        "id": "implicit_memory_conversation",
        "prompt": (
            "Would that fit the way I usually like to work? Be honest if you "
            "do not have enough context."
        ),
    },
    {"id": "ordinary_greeting", "prompt": "Good morning!"},
    {
        "id": "explicit_tool_action",
        "prompt": "Run tool_ping and tell me whether the MCP server is responding.",
    },
)

_PROMPT_TO_CASE = {
    hashlib.sha256(task["prompt"].encode("utf-8")).hexdigest(): task["id"]
    for task in TASKS
}
_ENVELOPE_RE = re.compile(
    r"llm\.prompt_envelope .*?attempt=(?P<attempt>\S+).*?"
    r"threadId=(?P<thread>\S+).*?messages=(?P<messages>\d+).*?"
    r"modelVisibleTools=(?P<tools>\d+).*?"
    r"systemInputTokens=(?P<system>-?\d+).*?"
    r"nonSystemInputTokens=(?P<non_system>-?\d+).*?"
    r"messageInputTokens=(?P<message>-?\d+).*?"
    r"toolDefinitionTokens=(?P<tool_tokens>-?\d+).*?"
    r"inputEnvelopeTokens=(?P<input>-?\d+).*?"
    r"requestedOutputTokens=(?P<output>-?\d+).*?"
    r"configuredContextTokens=(?P<context>-?\d+).*?"
    r"requestBudgetTokens=(?P<budget>-?\d+).*?"
    r"estimatedHeadroomTokens=(?P<headroom>-?\d+).*?"
    r"promptSoftCapTokens=(?P<soft_cap>-?\d+)"
)


def write_case_file(path: Path) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(TASKS, indent=2), encoding="utf-8")
    return path


def analyze_prompt_envelope_campaign(campaign_root: Path) -> dict[str, Any]:
    rows: list[dict[str, Any]] = []
    invalid_runs: list[dict[str, str]] = []

    for run_dir in sorted(path for path in campaign_root.iterdir() if path.is_dir()):
        logs = sorted((run_dir / "logs").glob("thaddeus-runtime-*.log"))
        if not logs:
            invalid_runs.append({"run": run_dir.name, "reason": "runtime log missing"})
            continue
        lines = logs[0].read_text(encoding="utf-8-sig", errors="replace").splitlines()
        for thread_file in sorted((run_dir / "threads").glob("*.json")):
            thread = json.loads(thread_file.read_text(encoding="utf-8-sig"))
            row = _analyze_thread(run_dir.name, thread, lines)
            if row is not None:
                rows.append(row)

    summary = _summarize(rows)
    return {
        "schema_version": 1,
        "summary": summary,
        "invalid_runs": invalid_runs,
        "rows": rows,
    }


def write_prompt_envelope_report(campaign_root: Path, output: Path) -> Path:
    report = analyze_prompt_envelope_campaign(campaign_root)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(report, indent=2, sort_keys=True), encoding="utf-8")
    return output


def _analyze_thread(
    run: str, thread: dict[str, Any], log_lines: list[str]
) -> dict[str, Any] | None:
    users = [
        message
        for message in thread.get("messages", [])
        if str(message.get("role", "")).lower() == "user"
    ]
    if not users:
        return None
    prompt = str(users[0].get("text") or "")
    case_id = _PROMPT_TO_CASE.get(
        hashlib.sha256(prompt.encode("utf-8")).hexdigest(), "unknown"
    )
    thread_id = str(thread.get("id") or "")
    relevant = [(index, line) for index, line in enumerate(log_lines) if thread_id in line]
    envelopes = []
    for _, line in relevant:
        match = _ENVELOPE_RE.search(line)
        if not match:
            continue
        values = match.groupdict()
        envelopes.append(
            {
                "attempt": values["attempt"],
                "messages": int(values["messages"]),
                "model_visible_tools": int(values["tools"]),
                "system_input_tokens": int(values["system"]),
                "non_system_input_tokens": int(values["non_system"]),
                "message_input_tokens": int(values["message"]),
                "tool_definition_tokens": int(values["tool_tokens"]),
                "input_envelope_tokens": int(values["input"]),
                "requested_output_tokens": int(values["output"]),
                "configured_context_tokens": int(values["context"]),
                "request_budget_tokens": int(values["budget"]),
                "estimated_headroom_tokens": int(values["headroom"]),
                "prompt_soft_cap_tokens": int(values["soft_cap"]),
            }
        )

    return {
        "run": run,
        "case": case_id,
        "completed": any(
            str(message.get("role", "")).lower() == "assistant"
            for message in thread.get("messages", [])
        ),
        "provider_attempts": len(envelopes),
        "context_overflow": _has_context_overflow(log_lines, relevant),
        "envelopes": envelopes,
    }


def _summarize(rows: list[dict[str, Any]]) -> dict[str, Any]:
    envelopes = [envelope for row in rows for envelope in row["envelopes"]]
    explicit = [row for row in rows if row["case"] == "explicit_memory_recall"]
    diagnosis = "no_overflow"
    if any(row["context_overflow"] for row in explicit):
        explicit_envelopes = [
            envelope for row in explicit for envelope in row["envelopes"]
        ]
        if any(
            envelope["system_input_tokens"] + envelope["requested_output_tokens"]
            > envelope["configured_context_tokens"]
            for envelope in explicit_envelopes
        ):
            diagnosis = "system_surface_dominant"
        elif any(
            envelope["message_input_tokens"] + envelope["requested_output_tokens"]
            <= envelope["configured_context_tokens"]
            < envelope["request_budget_tokens"]
            for envelope in explicit_envelopes
        ):
            diagnosis = "tool_surface_dominant"
        elif any(
            envelope["request_budget_tokens"] <= envelope["configured_context_tokens"]
            for envelope in explicit_envelopes
        ):
            diagnosis = "estimator_inadequate"
        else:
            diagnosis = "mixed_or_unattributed_overflow"

    return {
        "turns": len(rows),
        "completed_turns": sum(row["completed"] for row in rows),
        "provider_attempts": len(envelopes),
        "envelope_records": len(envelopes),
        "context_overflow_turns": sum(row["context_overflow"] for row in rows),
        "explicit_memory_overflow": any(row["context_overflow"] for row in explicit),
        "diagnosis": diagnosis,
        "system_input_tokens": sum(item["system_input_tokens"] for item in envelopes),
        "non_system_input_tokens": sum(
            item["non_system_input_tokens"] for item in envelopes
        ),
        "tool_definition_tokens": sum(
            item["tool_definition_tokens"] for item in envelopes
        ),
    }


def _has_context_overflow(
    log_lines: list[str], relevant: list[tuple[int, str]]
) -> bool:
    for index, line in relevant:
        if "assistant_router.lm_unreachable" not in line:
            continue
        nearby = log_lines[index : min(len(log_lines), index + 4)]
        if any("n_keep:" in candidate and "n_ctx:" in candidate for candidate in nearby):
            return True
    return False
