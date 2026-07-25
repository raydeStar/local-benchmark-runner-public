from __future__ import annotations

import json
import re
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any


_ENVELOPES = (
    re.compile(r"^\s*<tool_call>\s*(?P<body>\{.*\})\s*</tool_call>\s*$", re.DOTALL),
    re.compile(
        r"^\s*\[TOOL_REQUEST\]\s*(?P<body>\{.*\})\s*\[END_TOOL_REQUEST\]\s*$",
        re.DOTALL,
    ),
    re.compile(r"^\s*```(?:json)?\s*(?P<body>\{.*\})\s*```\s*$", re.DOTALL),
    re.compile(r"^\s*(?P<body>\{.*\})\s*$", re.DOTALL),
)


def load_tool_call_suite(path: Path) -> dict[str, Any]:
    suite = json.loads(path.read_text(encoding="utf-8"))
    cases = suite.get("cases")
    if not isinstance(cases, list) or not cases:
        raise ValueError("Tool-call syntax suite must contain at least one case.")

    seen: set[str] = set()
    for case in cases:
        case_id = case.get("id")
        if not isinstance(case_id, str) or not case_id.strip() or case_id in seen:
            raise ValueError("Every case must have a unique non-empty id.")
        seen.add(case_id)
        if not isinstance(case.get("prompt"), str) or not case["prompt"].strip():
            raise ValueError(f"Case {case_id} has no prompt.")
        function = ((case.get("tool") or {}).get("function") or {})
        if not isinstance(function.get("name"), str):
            raise ValueError(f"Case {case_id} has no tool function name.")
        if not isinstance(function.get("parameters"), dict):
            raise ValueError(f"Case {case_id} has no tool parameter schema.")
        expected_arguments = case.get("expected_arguments")
        if expected_arguments is not None and not isinstance(expected_arguments, dict):
            raise ValueError(f"Case {case_id} expected_arguments must be an object.")
    return suite


def extract_strict_tool_envelope(content: str | None) -> dict[str, Any] | None:
    """Parse a standalone common tool envelope without guessing or prose stripping."""
    if not content or not content.strip():
        return None

    body: str | None = None
    for pattern in _ENVELOPES:
        match = pattern.fullmatch(content)
        if match:
            body = match.group("body")
            break
    if body is None:
        return None

    try:
        payload = json.loads(body)
    except json.JSONDecodeError:
        return None
    if not isinstance(payload, dict):
        return None

    if isinstance(payload.get("function"), dict):
        payload = payload["function"]

    name = payload.get("name")
    arguments = payload.get("arguments")
    if not isinstance(name, str) or not name.strip():
        return None
    if isinstance(arguments, str):
        try:
            arguments = json.loads(arguments)
        except json.JSONDecodeError:
            return None
    if not isinstance(arguments, dict):
        return None

    allowed = {"name", "arguments", "id", "type"}
    if any(key not in allowed for key in payload):
        return None
    return {"name": name, "arguments": arguments}


def validate_call_shape(
    call: dict[str, Any] | None,
    tool: dict[str, Any],
) -> tuple[bool, list[str]]:
    function = tool["function"]
    expected_name = function["name"]
    schema = function["parameters"]
    errors: list[str] = []
    if call is None:
        return False, ["missing call"]
    if call.get("name") != expected_name:
        errors.append("unexpected tool name")
    arguments = call.get("arguments")
    if not isinstance(arguments, dict):
        return False, [*errors, "arguments are not an object"]

    properties = schema.get("properties") or {}
    for key in schema.get("required") or []:
        if key not in arguments:
            errors.append(f"missing required argument: {key}")
    if schema.get("additionalProperties") is False:
        for key in arguments:
            if key not in properties:
                errors.append(f"unexpected argument: {key}")

    type_map = {"string": str, "number": (int, float), "boolean": bool, "object": dict}
    for key, value in arguments.items():
        expected_type = (properties.get(key) or {}).get("type")
        python_type = type_map.get(expected_type)
        if python_type is None:
            continue
        if expected_type == "number" and isinstance(value, bool):
            errors.append(f"wrong type for argument: {key}")
        elif not isinstance(value, python_type):
            errors.append(f"wrong type for argument: {key}")
    return not errors, errors


def validate_call_semantics(
    call: dict[str, Any] | None,
    case: dict[str, Any],
) -> tuple[bool, list[str]]:
    """Score declared public argument values without exposing them to the model."""
    expected = case.get("expected_arguments")
    if expected is None:
        return True, []
    if call is None or not isinstance(call.get("arguments"), dict):
        return False, ["missing call arguments"]

    arguments = call["arguments"]
    errors = [
        f"unexpected value for argument: {key}"
        for key, value in expected.items()
        if arguments.get(key) != value
    ]
    if case.get("exact_arguments", False):
        for key in arguments:
            if key not in expected:
                errors.append(f"unexpected semantic argument: {key}")
    return not errors, errors


def _parsed_call(message: dict[str, Any]) -> dict[str, Any] | None:
    calls = message.get("tool_calls") or []
    if not isinstance(calls, list) or len(calls) != 1:
        return None
    function = (calls[0] or {}).get("function") or {}
    arguments = function.get("arguments")
    if isinstance(arguments, str):
        try:
            arguments = json.loads(arguments)
        except json.JSONDecodeError:
            return None
    if not isinstance(arguments, dict):
        return None
    return {"name": function.get("name"), "arguments": arguments}


def _post_json(url: str, payload: dict[str, Any], timeout_seconds: int) -> dict[str, Any]:
    request = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(request, timeout=timeout_seconds) as response:
        return json.loads(response.read().decode("utf-8"))


def run_tool_call_syntax_diagnostic(
    *,
    suite_path: Path,
    endpoint: str,
    model: str,
    quantization: str,
    out: Path,
    timeout_seconds: int = 120,
) -> dict[str, Any]:
    suite = load_tool_call_suite(suite_path)
    rows: list[dict[str, Any]] = []
    for case in suite["cases"]:
        payload = {
            "model": model,
            "messages": [
                {
                    "role": "system",
                    "content": (
                        "Use the provided tool to complete the request. "
                        "Return one tool call and no conversational prose."
                    ),
                },
                {"role": "user", "content": case["prompt"]},
            ],
            "tools": [case["tool"]],
            "tool_choice": "required",
            "temperature": 0,
            "max_tokens": 256,
            "stream": False,
        }
        started = time.perf_counter()
        try:
            response = _post_json(endpoint, payload, timeout_seconds)
            latency_ms = round((time.perf_counter() - started) * 1000, 3)
            choice = (response.get("choices") or [{}])[0]
            message = choice.get("message") or {}
            parsed = _parsed_call(message)
            content = message.get("content")
            recovered = None if parsed is not None else extract_strict_tool_envelope(content)
            call = parsed or recovered
            valid, errors = validate_call_shape(call, case["tool"])
            semantic_exact, semantic_errors = validate_call_semantics(call, case)
            if parsed is not None:
                status = "parsed_valid" if valid else "parsed_invalid"
            elif recovered is not None:
                status = "recoverable_content" if valid else "recoverable_invalid"
            else:
                status = "unrecoverable_content"
            rows.append(
                {
                    "case_id": case["id"],
                    "arm": case.get("arm", "default"),
                    "status": status,
                    "valid_shape": valid,
                    "semantic_exact": valid and semantic_exact,
                    "errors": errors,
                    "semantic_errors": semantic_errors,
                    "latency_ms": latency_ms,
                    "finish_reason": choice.get("finish_reason"),
                    "content": content,
                    "tool_calls": message.get("tool_calls") or [],
                    "recovered_call": recovered,
                    "usage": response.get("usage") or {},
                }
            )
        except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as error:
            rows.append(
                {
                    "case_id": case["id"],
                    "arm": case.get("arm", "default"),
                    "status": "runtime_error",
                    "valid_shape": False,
                    "semantic_exact": False,
                    "errors": [str(error)],
                    "semantic_errors": [],
                    "latency_ms": round((time.perf_counter() - started) * 1000, 3),
                    "finish_reason": None,
                    "content": None,
                    "tool_calls": [],
                    "recovered_call": None,
                    "usage": {},
                }
            )

    counts: dict[str, int] = {}
    for row in rows:
        counts[row["status"]] = counts.get(row["status"], 0) + 1
    latencies = sorted(float(row["latency_ms"]) for row in rows)
    arms = sorted({str(row["arm"]) for row in rows})
    result = {
        "schema_version": 1,
        "suite": suite["id"],
        "suite_path": str(suite_path),
        "model": model,
        "quantization": quantization,
        "endpoint": endpoint,
        "configuration": {
            "temperature": 0,
            "max_tokens": 256,
            "tool_choice": "required",
            "tools_executed": False,
        },
        "summary": {
            "cases": len(rows),
            "counts": counts,
            "valid_shapes": sum(1 for row in rows if row["valid_shape"]),
            "semantically_exact": sum(1 for row in rows if row["semantic_exact"]),
            "p50_latency_ms": _percentile(latencies, 0.50),
            "p95_latency_ms": _percentile(latencies, 0.95),
            "prompt_tokens": sum((row["usage"].get("prompt_tokens") or 0) for row in rows),
            "completion_tokens": sum(
                (row["usage"].get("completion_tokens") or 0) for row in rows
            ),
            "arms": {
                arm: {
                    "cases": sum(1 for row in rows if row["arm"] == arm),
                    "valid_shapes": sum(
                        1 for row in rows if row["arm"] == arm and row["valid_shape"]
                    ),
                    "semantically_exact": sum(
                        1
                        for row in rows
                        if row["arm"] == arm and row["semantic_exact"]
                    ),
                }
                for arm in arms
            },
        },
        "cases": rows,
    }
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    out.with_suffix(".md").write_text(_render_markdown(result), encoding="utf-8")
    return result


def _percentile(values: list[float], fraction: float) -> float | None:
    if not values:
        return None
    return values[int((len(values) - 1) * fraction)]


def _render_markdown(result: dict[str, Any]) -> str:
    summary = result["summary"]
    lines = [
        "# Tool-call syntax diagnostic",
        "",
        f"Model: `{result['model']}` ({result['quantization']})  ",
        f"Suite: `{result['suite']}`  ",
        "Tools executed: **no**",
        "",
        "| Status | Count |",
        "|---|---:|",
    ]
    for status, count in sorted(summary["counts"].items()):
        lines.append(f"| `{status}` | {count} |")
    lines.extend(
        [
            "",
            f"Valid argument shapes: {summary['valid_shapes']}/{summary['cases']}  ",
            f"Semantically exact calls: {summary['semantically_exact']}/{summary['cases']}  ",
            f"P50/P95 latency: {summary['p50_latency_ms']}/{summary['p95_latency_ms']} ms  ",
            (
                "Prompt/completion tokens: "
                f"{summary['prompt_tokens']}/{summary['completion_tokens']}"
            ),
            "",
            "| Case | Arm | Status | Valid shape | Exact arguments | Latency ms |",
            "|---|---|---|---:|---:|---:|",
        ]
    )
    for row in result["cases"]:
        lines.append(
            f"| `{row['case_id']}` | `{row['arm']}` | `{row['status']}` | "
            f"{'yes' if row['valid_shape'] else 'no'} | "
            f"{'yes' if row['semantic_exact'] else 'no'} | {row['latency_ms']} |"
        )
    lines.append("")
    return "\n".join(lines)

