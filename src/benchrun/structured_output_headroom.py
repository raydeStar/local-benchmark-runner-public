from __future__ import annotations

import json
import math
import re
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any


_ARMS = (
    "unconstrained",
    "unconstrained_plus_repair",
    "constrained",
    "constrained_plus_validation",
)


def load_structured_output_suite(path: Path) -> dict[str, Any]:
    suite = json.loads(path.read_text(encoding="utf-8"))
    cases = suite.get("cases")
    if not isinstance(cases, list) or not cases:
        raise ValueError("Structured-output suite must contain at least one case.")

    seen: set[str] = set()
    for case in cases:
        case_id = case.get("id")
        if not isinstance(case_id, str) or not case_id.strip() or case_id in seen:
            raise ValueError("Every case must have a unique non-empty id.")
        seen.add(case_id)
        if not isinstance(case.get("input"), str) or not case["input"].strip():
            raise ValueError(f"Case {case_id} has no input text.")
        if not isinstance(case.get("schema"), dict):
            raise ValueError(f"Case {case_id} has no JSON schema.")
        if "expected" not in case:
            raise ValueError(f"Case {case_id} has no evaluator-only expected record.")
    return suite


def validate_schema(value: Any, schema: dict[str, Any], path: str = "$") -> list[str]:
    """Validate the answer-blind JSON-Schema subset used by the diagnostic."""
    errors: list[str] = []
    expected_type = schema.get("type")
    if expected_type and not _matches_type(value, expected_type):
        return [f"{path}: expected {expected_type}"]

    if "enum" in schema and value not in schema["enum"]:
        errors.append(f"{path}: value is outside the allowed enum")

    if expected_type == "object" and isinstance(value, dict):
        properties = schema.get("properties") or {}
        for key in schema.get("required") or []:
            if key not in value:
                errors.append(f"{path}: missing required property {key}")
        if schema.get("additionalProperties") is False:
            for key in value:
                if key not in properties:
                    errors.append(f"{path}: unexpected property {key}")
        for key, child in properties.items():
            if key in value and isinstance(child, dict):
                errors.extend(validate_schema(value[key], child, f"{path}.{key}"))

    if expected_type == "array" and isinstance(value, list):
        minimum = schema.get("minItems")
        maximum = schema.get("maxItems")
        if isinstance(minimum, int) and len(value) < minimum:
            errors.append(f"{path}: expected at least {minimum} items")
        if isinstance(maximum, int) and len(value) > maximum:
            errors.append(f"{path}: expected at most {maximum} items")
        item_schema = schema.get("items")
        if isinstance(item_schema, dict):
            for index, item in enumerate(value):
                errors.extend(validate_schema(item, item_schema, f"{path}[{index}]"))

    if expected_type == "string" and isinstance(value, str):
        pattern = schema.get("pattern")
        if isinstance(pattern, str) and re.fullmatch(pattern, value) is None:
            errors.append(f"{path}: string does not match required pattern")

    if expected_type in {"number", "integer"} and _is_number(value):
        minimum = schema.get("minimum")
        maximum = schema.get("maximum")
        if isinstance(minimum, (int, float)) and value < minimum:
            errors.append(f"{path}: value is below minimum {minimum}")
        if isinstance(maximum, (int, float)) and value > maximum:
            errors.append(f"{path}: value is above maximum {maximum}")
    return errors


def run_structured_output_headroom(
    *,
    suite_path: Path,
    endpoint: str,
    model: str,
    quantization: str,
    out: Path,
    timeout_seconds: int = 120,
) -> dict[str, Any]:
    suite = load_structured_output_suite(suite_path)
    rows: list[dict[str, Any]] = []
    for case in suite["cases"]:
        prompt = _prompt(case)
        plain = _request_completion(
            endpoint=endpoint,
            model=model,
            messages=_messages(prompt),
            response_schema=None,
            timeout_seconds=timeout_seconds,
        )
        plain_eval = _evaluate(plain, case)
        rows.append(_row(case["id"], "unconstrained", plain_eval, plain, calls=1))

        repaired = plain
        repair_calls = 1
        repair_latency = int(plain["latency_ms"])
        repair_usage = dict(plain.get("usage") or {})
        if plain_eval["schema_errors"]:
            repaired = _request_completion(
                endpoint=endpoint,
                model=model,
                messages=_repair_messages(prompt, plain, plain_eval["schema_errors"]),
                response_schema=None,
                timeout_seconds=timeout_seconds,
            )
            repair_calls += 1
            repair_latency += int(repaired["latency_ms"])
            repair_usage = _sum_usage(repair_usage, repaired.get("usage") or {})
        repaired_eval = _evaluate(repaired, case)
        repair_row = _row(
            case["id"],
            "unconstrained_plus_repair",
            repaired_eval,
            repaired,
            calls=repair_calls,
        )
        repair_row["latency_ms"] = repair_latency
        repair_row["usage"] = repair_usage
        repair_row["repair_activated"] = repair_calls == 2
        rows.append(repair_row)

        constrained = _request_completion(
            endpoint=endpoint,
            model=model,
            messages=_messages(prompt),
            response_schema=case["schema"],
            timeout_seconds=timeout_seconds,
        )
        constrained_eval = _evaluate(constrained, case)
        rows.append(_row(case["id"], "constrained", constrained_eval, constrained, calls=1))

        validated_row = _row(
            case["id"],
            "constrained_plus_validation",
            constrained_eval,
            constrained,
            calls=1,
        )
        validated_row["accepted"] = not constrained_eval["schema_errors"]
        rows.append(validated_row)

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
            "repair_limit": 1,
            "expected_values_visible_to_model": False,
            "product_code_exercised": False,
        },
        "summary": {arm: _summarize(rows, arm) for arm in _ARMS},
        "cases": rows,
    }
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    out.with_suffix(".md").write_text(_render_markdown(result), encoding="utf-8")
    return result


def _matches_type(value: Any, expected_type: str) -> bool:
    if expected_type == "object":
        return isinstance(value, dict)
    if expected_type == "array":
        return isinstance(value, list)
    if expected_type == "string":
        return isinstance(value, str)
    if expected_type == "boolean":
        return isinstance(value, bool)
    if expected_type == "integer":
        return isinstance(value, int) and not isinstance(value, bool)
    if expected_type == "number":
        return _is_number(value)
    return True


def _is_number(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def _prompt(case: dict[str, Any]) -> str:
    contract = _contract_description(case["schema"])
    return (
        "Extract the record from the input. Return exactly one JSON object and no prose. "
        "Use this field contract:\n"
        f"{contract}\n"
        f"Input: {case['input']}"
    )


def _contract_description(schema: dict[str, Any]) -> str:
    properties = schema.get("properties") or {}
    required = set(schema.get("required") or [])
    fields: list[str] = []
    for name, child in properties.items():
        if not isinstance(child, dict):
            continue
        details = [_type_description(child)]
        enum = child.get("enum")
        if isinstance(enum, list):
            details.append("one of " + ", ".join(json.dumps(value) for value in enum))
        pattern = child.get("pattern")
        if isinstance(pattern, str):
            details.append(f"matching {pattern}")
        minimum = child.get("minimum")
        maximum = child.get("maximum")
        if isinstance(minimum, (int, float)):
            details.append(f"minimum {minimum}")
        if isinstance(maximum, (int, float)):
            details.append(f"maximum {maximum}")
        requirement = "required" if name in required else "optional"
        fields.append(f'- "{name}": {", ".join(details)}; {requirement}')
    return "\n".join(fields)


def _type_description(schema: dict[str, Any]) -> str:
    expected_type = str(schema.get("type") or "value")
    if expected_type != "array":
        return expected_type
    item_schema = schema.get("items") or {}
    item_type = item_schema.get("type") if isinstance(item_schema, dict) else "value"
    minimum = schema.get("minItems")
    maximum = schema.get("maxItems")
    size = ""
    if isinstance(minimum, int) and isinstance(maximum, int) and minimum == maximum:
        size = f", exactly {minimum} items"
    elif isinstance(minimum, int) or isinstance(maximum, int):
        lower = minimum if isinstance(minimum, int) else 0
        upper = maximum if isinstance(maximum, int) else "unbounded"
        size = f", {lower} to {upper} items"
    return f"array of {item_type}{size}"


def _messages(prompt: str) -> list[dict[str, str]]:
    return [
        {
            "role": "system",
            "content": "Extract only information stated in the input. Do not infer missing values.",
        },
        {"role": "user", "content": prompt},
    ]


def _repair_messages(
    prompt: str,
    initial: dict[str, Any],
    errors: list[str],
) -> list[dict[str, str]]:
    content = initial.get("content")
    rendered = content if isinstance(content, str) and content else "[empty response]"
    feedback = "; ".join(errors[:8])
    return [
        *_messages(prompt),
        {"role": "assistant", "content": rendered},
        {
            "role": "user",
            "content": (
                "Deterministic schema validation failed: "
                f"{feedback}. Correct the structure only. Return exactly one JSON object and no prose."
            ),
        },
    ]


def _request_completion(
    *,
    endpoint: str,
    model: str,
    messages: list[dict[str, str]],
    response_schema: dict[str, Any] | None,
    timeout_seconds: int,
) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "model": model,
        "messages": messages,
        "temperature": 0,
        "max_tokens": 256,
        "stream": False,
    }
    if response_schema is not None:
        payload["response_format"] = {
            "type": "json_schema",
            "json_schema": {
                "name": "extracted_record",
                "strict": True,
                "schema": response_schema,
            },
        }

    started = time.perf_counter()
    try:
        response = _post_json(endpoint, payload, timeout_seconds)
        choice = (response.get("choices") or [{}])[0]
        message = choice.get("message") or {}
        return {
            "content": message.get("content"),
            "latency_ms": round((time.perf_counter() - started) * 1000),
            "usage": response.get("usage") or {},
            "finish_reason": choice.get("finish_reason"),
            "runtime_error": None,
            "constrained": response_schema is not None,
        }
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as error:
        return {
            "content": None,
            "latency_ms": round((time.perf_counter() - started) * 1000),
            "usage": {},
            "finish_reason": None,
            "runtime_error": f"{type(error).__name__}: {error}",
            "constrained": response_schema is not None,
        }


def _post_json(url: str, payload: dict[str, Any], timeout_seconds: int) -> dict[str, Any]:
    request = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(request, timeout=timeout_seconds) as response:
        return json.loads(response.read().decode("utf-8"))


def _evaluate(response: dict[str, Any], case: dict[str, Any]) -> dict[str, Any]:
    content = response.get("content")
    parsed: Any = None
    errors: list[str] = []
    if response.get("runtime_error"):
        errors.append("$: provider request failed")
    elif not isinstance(content, str) or not content.strip():
        errors.append("$: missing response content")
    else:
        try:
            parsed = json.loads(content)
        except json.JSONDecodeError as error:
            errors.append(f"$: invalid JSON at position {error.pos}")
    if not errors:
        errors.extend(validate_schema(parsed, case["schema"]))
    semantic_correct = not errors and _semantic_equal(parsed, case["expected"])
    return {
        "parsed": parsed,
        "schema_errors": errors,
        "schema_valid": not errors,
        "semantic_correct": semantic_correct,
        "valid_and_correct": not errors and semantic_correct,
    }


def _semantic_equal(actual: Any, expected: Any) -> bool:
    if _is_number(actual) and _is_number(expected):
        return math.isclose(float(actual), float(expected), rel_tol=1e-9, abs_tol=1e-9)
    if isinstance(actual, dict) and isinstance(expected, dict):
        return actual.keys() == expected.keys() and all(
            _semantic_equal(actual[key], expected[key]) for key in actual
        )
    if isinstance(actual, list) and isinstance(expected, list):
        return len(actual) == len(expected) and all(
            _semantic_equal(left, right) for left, right in zip(actual, expected)
        )
    return actual == expected


def _row(
    case_id: str,
    arm: str,
    evaluation: dict[str, Any],
    response: dict[str, Any],
    *,
    calls: int,
) -> dict[str, Any]:
    return {
        "case_id": case_id,
        "arm": arm,
        **evaluation,
        "content": response.get("content"),
        "runtime_error": response.get("runtime_error"),
        "finish_reason": response.get("finish_reason"),
        "calls": calls,
        "latency_ms": response.get("latency_ms", 0),
        "usage": response.get("usage") or {},
    }


def _sum_usage(left: dict[str, Any], right: dict[str, Any]) -> dict[str, int]:
    keys = {"prompt_tokens", "completion_tokens", "total_tokens"}
    return {key: int(left.get(key) or 0) + int(right.get(key) or 0) for key in keys}


def _summarize(rows: list[dict[str, Any]], arm: str) -> dict[str, Any]:
    selected = [row for row in rows if row["arm"] == arm]
    latencies = sorted(int(row["latency_ms"]) for row in selected)
    return {
        "cases": len(selected),
        "schema_valid": sum(bool(row["schema_valid"]) for row in selected),
        "semantic_correct": sum(bool(row["semantic_correct"]) for row in selected),
        "valid_and_correct": sum(bool(row["valid_and_correct"]) for row in selected),
        "runtime_errors": sum(bool(row["runtime_error"]) for row in selected),
        "repair_activations": sum(bool(row.get("repair_activated")) for row in selected),
        "calls": sum(int(row["calls"]) for row in selected),
        "prompt_tokens": sum(int(row["usage"].get("prompt_tokens") or 0) for row in selected),
        "completion_tokens": sum(
            int(row["usage"].get("completion_tokens") or 0) for row in selected
        ),
        "p50_latency_ms": _percentile(latencies, 0.50),
        "p95_latency_ms": _percentile(latencies, 0.95),
    }


def _percentile(values: list[int], fraction: float) -> int | None:
    if not values:
        return None
    return values[int((len(values) - 1) * fraction)]


def _render_markdown(result: dict[str, Any]) -> str:
    lines = [
        "# Structured-output headroom diagnostic",
        "",
        f"Model: `{result['model']}` ({result['quantization']})  ",
        f"Suite: `{result['suite']}`  ",
        "Expected records visible to model: **no**  ",
        "Product code exercised: **no**",
        "",
        "| Arm | Valid | Semantic | Valid + correct | Calls | Repair | P50 / P95 ms |",
        "|---|---:|---:|---:|---:|---:|---:|",
    ]
    for arm in _ARMS:
        row = result["summary"][arm]
        lines.append(
            f"| `{arm}` | {row['schema_valid']}/{row['cases']} | "
            f"{row['semantic_correct']}/{row['cases']} | "
            f"{row['valid_and_correct']}/{row['cases']} | {row['calls']} | "
            f"{row['repair_activations']} | "
            f"{row['p50_latency_ms']} / {row['p95_latency_ms']} |"
        )
    lines.extend(
        [
            "",
            "Structural validity and semantic correctness are intentionally separate. ",
            "The constrained-plus-validation arm reuses the constrained generation and ",
            "adds deterministic acceptance; it does not spend a hidden model call.",
            "",
        ]
    )
    return "\n".join(lines)
