from __future__ import annotations

import json
from pathlib import Path
from typing import Any


REQUIRED_RESULT_FIELDS = (
    "run_id",
    "timestamp",
    "suite_id",
    "item_id",
    "model_provider",
    "model_id",
    "mode",
    "prompt",
    "expected_answer",
    "raw_model_output",
    "parsed_answer",
    "score",
    "is_correct",
    "is_valid",
    "is_skipped",
    "skip_reason",
    "parse_error",
    "runtime_error",
    "latency_ms",
    "input_tokens",
    "output_tokens",
    "total_tokens",
    "estimated_cost",
    "temperature",
    "seed",
    "max_tokens",
    "harness_trace",
    "harness_judge_passed",
    "harness_judge_status",
    "harness_judge_score",
    "scoring_disagreement",
    "retry_count",
    "tool_calls",
    "scorer_version",
)
PUBLIC_BENCHMARK_NAMES = ("aime", "gpqa", "swe-bench", "swebench", "mmlu", "mmmu")
RAW_MODES = {"raw", "raw_reference"}
HARNESS_MODES = {
    "harness_full",
    "harness_planner_only",
    "harness_verifier_only",
    "harness_retry_only",
    "harness_tool_validated",
    "harness_no_tools",
}


def load_result_rows(source: Path) -> list[dict[str, Any]]:
    path = _results_path(source)
    rows = []
    for line in path.read_text(encoding="utf-8-sig").splitlines():
        if not line.strip():
            continue
        payload = json.loads(line)
        if isinstance(payload, dict):
            rows.append(payload)
    return rows


def validate_result_rows(rows: list[dict[str, Any]]) -> dict[str, Any]:
    issues: list[dict[str, Any]] = []
    for index, row in enumerate(rows, start=1):
        prefix = _issue_prefix(row, index)
        for field in REQUIRED_RESULT_FIELDS:
            if field not in row:
                issues.append({**prefix, "severity": "error", "message": f"Missing required field `{field}`."})

        runtime_error = row.get("runtime_error")
        parse_error = row.get("parse_error")
        score = row.get("score")
        is_valid = row.get("is_valid")
        is_skipped = row.get("is_skipped")
        if runtime_error and score is not None:
            issues.append({**prefix, "severity": "error", "message": "Runtime error has a score; errors must not be collapsed into correctness."})
        if parse_error and score is not None:
            issues.append({**prefix, "severity": "error", "message": "Parse failure has a score; invalid outputs must not be scored as wrong answers."})
        if is_valid is False and score is not None:
            issues.append({**prefix, "severity": "error", "message": "Invalid row has a non-null score."})
        if score == 0 and (runtime_error or parse_error or is_valid is False):
            issues.append({**prefix, "severity": "error", "message": "Invalid/error row is represented as score 0.000."})
        if is_skipped and runtime_error:
            issues.append({**prefix, "severity": "error", "message": "Skipped row is also marked as runtime error; skipped/missing runs must be separate from runtime/provider errors."})
        if is_skipped and score is not None:
            issues.append({**prefix, "severity": "error", "message": "Skipped row has a score; skipped/missing runs must not be scored."})

        if not row.get("model_provider"):
            issues.append({**prefix, "severity": "warn", "message": "Provider is missing."})
        if not row.get("model_id"):
            issues.append({**prefix, "severity": "warn", "message": "Model ID is missing."})
        if not row.get("prompt"):
            issues.append({**prefix, "severity": "warn", "message": "Prompt is missing."})
        if row.get("expected_answer") in (None, ""):
            issues.append({**prefix, "severity": "warn", "message": "Expected answer is missing."})
        if not row.get("scorer_version"):
            issues.append({**prefix, "severity": "warn", "message": "Scorer version is missing."})
        if row.get("model_provider") == "mock" or row.get("model_id") == "mock":
            issues.append({**prefix, "severity": "warn", "message": "Mock data appears in this report."})
        if _looks_public(str(row.get("suite_id") or "")) and str(row.get("data_kind") or "") == "proxy":
            issues.append({**prefix, "severity": "warn", "message": "Suite name resembles a public benchmark but is marked as proxy data."})

    issues.extend(_aggregate_issues(rows))
    errors = [issue for issue in issues if issue["severity"] == "error"]
    warnings = [issue for issue in issues if issue["severity"] == "warn"]
    return {
        "row_count": len(rows),
        "error_count": len(errors),
        "warning_count": len(warnings),
        "issues": issues,
    }


def validate_audit_source(source: Path) -> dict[str, Any]:
    return validate_result_rows(load_result_rows(source))


def inspect_result_rows(
    rows: list[dict[str, Any]],
    *,
    suite: str | None = None,
    mode: str | None = None,
    where: list[str] | None = None,
    limit: int = 20,
) -> list[dict[str, Any]]:
    filtered = []
    predicates = where or []
    for row in rows:
        if suite and str(row.get("suite_id")) != suite:
            continue
        if mode and str(row.get("mode")) != mode:
            continue
        if predicates and not all(_matches_where(row, predicate) for predicate in predicates):
            continue
        filtered.append(row)
    return filtered[:limit]


def render_inspection(rows: list[dict[str, Any]], *, title: str | None = "# Result Inspection") -> str:
    lines = [title, ""] if title else []
    if not rows:
        lines.append("No rows matched.")
        return "\n".join(lines) + "\n"
    for row in rows:
        lines.extend(
            [
                f"## {row.get('suite_id')} / {row.get('item_id')} / {row.get('mode')}",
                "",
                f"- Score: {_fmt(row.get('score'))}",
                f"- Correct: {row.get('is_correct')}",
                f"- Valid: {row.get('is_valid')}",
                f"- Skipped: {row.get('is_skipped')}",
                f"- Skip reason: {_one_line(row.get('skip_reason'))}",
                f"- Sir judge: {_sir_judge_line(row)}",
                f"- Judge disagreement: {bool(row.get('scoring_disagreement'))}",
                f"- Expected: {_one_line(row.get('expected_answer'))}",
                f"- Parsed: {_one_line(row.get('parsed_answer'))}",
                f"- Parse error: {_one_line(row.get('parse_error'))}",
                f"- Runtime error: {_one_line(row.get('runtime_error'))}",
                f"- Data kind: {_one_line(row.get('data_kind'))}",
                "",
                "Prompt:",
                "",
                "```text",
                _clip(row.get("prompt")),
                "```",
                "",
                "Raw output:",
                "",
                "```text",
                _clip(row.get("raw_model_output")),
                "```",
                "",
            ]
        )
    return "\n".join(lines)


def render_validation_report(report: dict[str, Any]) -> str:
    lines = [
        "# Result Validation",
        "",
        f"- Rows: {report['row_count']}",
        f"- Errors: {report['error_count']}",
        f"- Warnings: {report['warning_count']}",
        "",
    ]
    issues = report.get("issues") or []
    if not issues:
        lines.append("No validation issues found.")
        return "\n".join(lines) + "\n"
    lines.extend(["## Issues", ""])
    for issue in issues:
        item = f" `{issue['item_id']}`" if issue.get("item_id") else ""
        lines.append(
            f"- **{issue['severity']}** `{issue.get('suite_id')}` `{issue.get('mode')}`{item}: {issue['message']}"
        )
    return "\n".join(lines) + "\n"


def _results_path(source: Path) -> Path:
    if source.is_dir():
        path = source / "results.jsonl"
    else:
        path = source
    if not path.exists():
        raise FileNotFoundError(f"No results.jsonl found at {path}.")
    return path


def _issue_prefix(row: dict[str, Any], index: int) -> dict[str, Any]:
    return {
        "row": index,
        "suite_id": row.get("suite_id"),
        "item_id": row.get("item_id"),
        "mode": row.get("mode"),
    }


def _aggregate_issues(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    issues: list[dict[str, Any]] = []
    groups: dict[tuple[str, str, str], list[dict[str, Any]]] = {}
    for row in rows:
        key = (
            str(row.get("suite_id") or "unknown"),
            str(row.get("model_provider") or "unknown"),
            str(row.get("model_id") or "unknown"),
        )
        groups.setdefault(key, []).append(row)

    for (suite_id, provider, model_id), group in groups.items():
        by_mode: dict[str, list[dict[str, Any]]] = {}
        for row in group:
            by_mode.setdefault(str(row.get("mode")), []).append(row)
        for mode, mode_rows in by_mode.items():
            if len(mode_rows) < 20:
                issues.append(
                    {
                        "suite_id": suite_id,
                        "mode": mode,
                        "item_id": None,
                        "severity": "warn",
                        "message": f"N < 20 for {provider}/{model_id}; treat as pilot evidence.",
                    }
                )
            scores = [row.get("score") for row in mode_rows if row.get("score") is not None]
            skipped_rows = [row for row in mode_rows if row.get("is_skipped")]
            if mode in RAW_MODES and scores and all(float(score) == 0 for score in scores):
                issues.append(
                    {
                        "suite_id": suite_id,
                        "mode": mode,
                        "item_id": None,
                        "severity": "warn",
                        "message": "Raw score is exactly 0.000; inspect wrong vs invalid vs error rows.",
                    }
                )
            if mode.startswith("harness") and scores and all(float(score) == 1 for score in scores):
                issues.append(
                    {
                        "suite_id": suite_id,
                        "mode": mode,
                        "item_id": None,
                        "severity": "warn",
                        "message": "Harness score is exactly 1.000; possible ceiling or too-easy suite.",
                    }
                )
            if skipped_rows:
                issues.append(
                    {
                        "suite_id": suite_id,
                        "mode": mode,
                        "item_id": None,
                        "severity": "warn",
                        "message": f"{len(skipped_rows)} skipped/missing row(s); inspect skipped rows before making claims.",
                    }
                )

        raw_items = {
            str(row.get("item_id"))
            for row in group
            if str(row.get("mode")) in RAW_MODES
        }
        harness_items = {
            str(row.get("item_id"))
            for row in group
            if str(row.get("mode")) in HARNESS_MODES or str(row.get("mode", "")).startswith("harness")
        }
        if raw_items and harness_items and raw_items != harness_items:
            missing_harness = sorted(raw_items - harness_items)
            missing_raw = sorted(harness_items - raw_items)
            detail = []
            if missing_harness:
                detail.append(f"missing harness rows: {', '.join(missing_harness[:5])}")
            if missing_raw:
                detail.append(f"missing raw rows: {', '.join(missing_raw[:5])}")
            issues.append(
                {
                    "suite_id": suite_id,
                    "mode": "raw/harness",
                    "item_id": None,
                    "severity": "error",
                    "message": "Raw and harness item sets differ (" + "; ".join(detail) + ").",
                }
            )
    return issues


def _matches_where(row: dict[str, Any], predicate: str) -> bool:
    text = predicate.strip()
    if text in {"invalid", "is_valid=false"}:
        return row.get("is_valid") is False
    if text in {"invalid_output", "invalid-output"}:
        return row.get("is_valid") is False and not row.get("is_skipped") and not row.get("runtime_error")
    if text in {"error", "runtime_error"}:
        return bool(row.get("runtime_error"))
    if text in {"parse_error", "parse_failure"}:
        return bool(row.get("parse_error"))
    if text in {"skipped", "missing", "is_skipped=true"}:
        return row.get("is_skipped") is True
    if text == "raw_score=0":
        return str(row.get("mode")) in RAW_MODES and row.get("score") == 0
    if text == "harness_score=1":
        return str(row.get("mode", "")).startswith("harness") and row.get("score") == 1
    if text in {"scoring_disagreement", "judge_disagreement"}:
        return row.get("scoring_disagreement") is True
    if "=" not in text:
        return False
    field, expected = (part.strip() for part in text.split("=", 1))
    value = row.get(field)
    if expected.lower() in {"null", "none"}:
        return value is None
    if expected.lower() == "false":
        return value is False
    if expected.lower() == "true":
        return value is True
    if isinstance(value, (int, float)):
        try:
            return float(value) == float(expected)
        except ValueError:
            return False
    return str(value) == expected


def _looks_public(suite_id: str) -> bool:
    lower = suite_id.lower()
    return any(name in lower for name in PUBLIC_BENCHMARK_NAMES)


def _fmt(value: Any) -> str:
    if value is None:
        return "n/a"
    if isinstance(value, (int, float)):
        return f"{float(value):.3f}"
    return str(value)


def _sir_judge_line(row: dict[str, Any]) -> str:
    if not str(row.get("mode") or "").startswith("harness"):
        return "n/a"
    return (
        f"status={_one_line(row.get('harness_judge_status'))}, "
        f"passed={row.get('harness_judge_passed')}, "
        f"score={_fmt(row.get('harness_judge_score'))}"
    )


def _one_line(value: Any) -> str:
    if value is None or value == "":
        return "n/a"
    return " ".join(str(value).split()).replace("|", "\\|")


def _clip(value: Any, limit: int = 1800) -> str:
    if value is None:
        return ""
    text = str(value)
    return text if len(text) <= limit else text[: limit - 3] + "..."
