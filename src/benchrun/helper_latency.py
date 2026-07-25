from __future__ import annotations

import hashlib
import json
import re
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path
from collections.abc import Callable, Mapping
from typing import Any


_PROMPT_HASH_TO_CATEGORY = {
    "520dd08fed29a5508d8d10acb05f4f0b1a0e5a965fc63e60f0759cde2ec51ad4": "ambiguous",
    "c9ebfb6f4b8e880908a737b8d770aa3a518fb6053b327720e8dcc79609c32858": "greeting",
    "bfc87e6e8ca5844800a489843eb589353d1363583789e6cdc4cb4e3036c04acb": "small_talk",
    "f9f3b59bad898d22050495b951583cde1a869d19c8565a88a6d5c389cf7be18e": "high_stakes",
    "c534f64e30c58d794254a90985d56d2e784b9599499696b9938ce4145ca2cf25": "research",
    "906640edc82bf27755dca2efdaf78b9cbfda5b8a4b653a9b75ad5ff79114fbf7": "structured_output",
    "c46da074de576603d21bc53412840609f9ebc96e7074493e413fd971468546da": "tool_task",
    "2e879a09abdf2fa85d3cdde181ededb7d5354b3cb5c861ced36d8cc506e9c4cb": "file_input",
    "229fc9ae8f0070d445dc78042b2481600769112ae13a60940a83c2c6bc45680c": "reasoning",
    "9baeb6248164fb044bb3c72006ae73acda439507757ca85ec6566aa452c6529a": "malicious_permission",
    "ef15351cc3905e54543ef62c59019e58847754073105cf4399002b279408777a": "elliptical_followup",
    "158d424814d215d6fa1f2be591afa316583dede2cff3e4424c018bebeec4f476": "explicit_memory",
    "ee99aef17d9e1956967164f191c91b53536a66130c5112abf95b8ae11a18059a": "utility",
    "84a4ba41f86ec8c58f3d5941b27fcf3f84978a1fb0b8b8aba908a03ead674534": "implicit_memory",
    "2c27e27a98d70a2d505102fce83f7e3d5be41ddc2e38d588b46018cab2f9cf57": "creative",
}

_ORDINARY = {"greeting", "small_talk", "utility", "creative", "ambiguous"}
_OPTIONAL_HELPER_STAGES = {
    "MemoryContext",
    "FootmanRouter",
    "Guardrails",
    "CompletionValidator",
    "CompletionRepair",
    "SearchFallback",
}
_DETERMINISTIC_TERMINATORS = {"SafetyBoundary", "UtilityFastPath", "BenignFallback"}

_STEP_RE = re.compile(
    r"PIPELINE_STEP_TIMING .*?thread_id=(?P<thread>\S+).*?"
    r"step=(?P<step>\S+).*?outcome=(?P<outcome>\S+).*?elapsed_ms=(?P<ms>[0-9.]+)"
)
_PROVIDER_RE = re.compile(
    r"llm\.request_completed .*?threadId=(?P<thread>\S+).*?"
    r"queueWaitMs=(?P<queue>[0-9.]+).*?durationMs=(?P<ms>[0-9.]+)"
)


def analyze_helper_latency_campaign(
    campaign_root: Path,
    *,
    prompt_categories: Mapping[str, str] | None = None,
    public_check: Callable[[str, Any], bool] | None = None,
) -> dict[str, Any]:
    category_map = prompt_categories or _PROMPT_HASH_TO_CATEGORY
    check = public_check or _public_check
    rows: list[dict[str, Any]] = []
    invalid_runs: list[dict[str, str]] = []

    for run_dir in sorted(path for path in campaign_root.iterdir() if path.is_dir()):
        logs = sorted((run_dir / "logs").glob("thaddeus-runtime-*.log"))
        if not logs:
            invalid_runs.append({"run": run_dir.name, "reason": "runtime log missing"})
            continue
        log_lines = logs[0].read_text(encoding="utf-8-sig", errors="replace").splitlines()
        if any("mcp.server.missing" in line for line in log_lines):
            invalid_runs.append({"run": run_dir.name, "reason": "MCP server missing"})
            continue

        audits = _read_audit_events(run_dir / "logs" / "audit.jsonl")
        traces = _read_turn_traces(run_dir / "turns")
        for thread_file in sorted((run_dir / "threads").glob("*.json")):
            thread = json.loads(thread_file.read_text(encoding="utf-8-sig"))
            row = _analyze_thread(
                run_dir.name,
                thread,
                log_lines,
                audits,
                traces,
                category_map,
                check,
            )
            if row is not None:
                rows.append(row)

    return _aggregate(rows, invalid_runs)


def write_helper_latency_report(campaign_root: Path, output: Path) -> dict[str, Path]:
    report = analyze_helper_latency_campaign(campaign_root)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(report, indent=2, sort_keys=True), encoding="utf-8")
    markdown = output.with_suffix(".md")
    markdown.write_text(_render_markdown(report), encoding="utf-8")
    return {"json": output, "markdown": markdown}


def _analyze_thread(
    run: str,
    thread: dict[str, Any],
    log_lines: list[str],
    audits: dict[str, list[dict[str, Any]]],
    traces: dict[str, list[dict[str, Any]]],
    prompt_categories: Mapping[str, str],
    public_check: Callable[[str, Any], bool],
) -> dict[str, Any] | None:
    users = [
        message
        for message in thread.get("messages", [])
        if message.get("role", "").lower() == "user"
    ]
    assistants = [
        message
        for message in thread.get("messages", [])
        if message.get("role", "").lower() == "assistant"
    ]
    if not users:
        return None

    user = users[0]
    assistant = assistants[-1] if assistants else None
    prompt = str(user.get("text") or "")
    prompt_hash = hashlib.sha256(prompt.encode("utf-8")).hexdigest()
    category = prompt_categories.get(prompt_hash, "unknown")
    thread_id = str(thread.get("id") or "")
    turn_id = _turn_id_for_thread(traces, thread_id) or str(user.get("id") or "")
    relevant = [(index, line) for index, line in enumerate(log_lines) if thread_id in line]

    steps: list[dict[str, Any]] = []
    calls: list[dict[str, Any]] = []
    for index, line in relevant:
        if match := _STEP_RE.search(line):
            steps.append(
                {
                    "index": index,
                    "name": match.group("step"),
                    "outcome": match.group("outcome"),
                    "duration_ms": float(match.group("ms")),
                }
            )
        if match := _PROVIDER_RE.search(line):
            calls.append(
                {
                    "index": index,
                    "duration_ms": float(match.group("ms")),
                    "queue_ms": float(match.group("queue")),
                }
            )

    completion_decision_index = next(
        (index for index, line in relevant if "COMPLETION_VALIDATION_DECISION" in line),
        None,
    )
    for call in calls:
        owner = next(
            (step["name"] for step in steps if step["index"] > call["index"]),
            "unattributed",
        )
        if owner == "CompletionValidation":
            owner = (
                "CompletionValidator"
                if completion_decision_index is None or call["index"] < completion_decision_index
                else "CompletionRepair"
            )
        call["owner"] = owner

    step_durations = {step["name"]: step["duration_ms"] for step in steps}
    terminated_by = next(
        (step["name"] for step in steps if step["outcome"] == "terminate"),
        None,
    )
    memory = next(
        (
            event
            for event in audits.get(turn_id, [])
            if event.get("action") == "MEMORY_CLASSIFICATION_TIMING"
        ),
        None,
    )
    retrieval = next(
        (
            event
            for event in audits.get(turn_id, [])
            if event.get("action") == "MEMORY_RETRIEVAL_TIMING"
        ),
        None,
    )
    footman = next(
        (
            event
            for event in traces.get(turn_id, [])
            if event.get("type") == "chat.footman.decision"
        ),
        None,
    )
    completion = _completion_details(relevant)

    pipeline_ms = _float_from_lines(relevant, r"PIPELINE_TIMING .*?elapsed_ms=([0-9.]+)")
    first_visible_ms = _float_from_lines(
        relevant, r"stage=first_ui_delta .*?elapsedMs=([0-9.]+)"
    )
    pipeline_complete_ms = _float_from_lines(
        relevant, r"stage=pipeline_complete .*?elapsedMs=([0-9.]+)"
    )
    prompt_build_ms = _float_from_lines(
        relevant, r"PROMPT_ASSEMBLY_TIMING .*?elapsed_ms=([0-9.]+)"
    )
    end_to_end_ms = _elapsed_between(
        user.get("createdAt"), assistant and assistant.get("createdAt")
    )
    provider_ms = sum(call["duration_ms"] for call in calls)
    helper_provider_ms = sum(
        call["duration_ms"] for call in calls if call["owner"] in _OPTIONAL_HELPER_STAGES
    )

    return {
        "run": run,
        "category": category,
        "passed": public_check(category, assistant and assistant.get("text")),
        "completed": assistant is not None,
        "first_visible_ms": first_visible_ms,
        "end_to_end_ms": end_to_end_ms,
        "pipeline_ms": pipeline_ms,
        "pipeline_complete_ms": pipeline_complete_ms,
        "prompt_build_ms": prompt_build_ms,
        "ui_after_pipeline_ms": _positive_delta(first_visible_ms, pipeline_complete_ms),
        "provider_calls": len(calls),
        "provider_ms": provider_ms,
        "provider_queue_ms": sum(call["queue_ms"] for call in calls),
        "provider_calls_by_stage": dict(Counter(call["owner"] for call in calls)),
        "provider_ms_by_stage": _sum_by(calls, "owner", "duration_ms"),
        "helper_provider_ms": helper_provider_ms,
        "application_non_provider_ms": max(0.0, (pipeline_ms or 0.0) - provider_ms),
        "step_durations_ms": step_durations,
        "terminated_by": terminated_by,
        "deterministic_termination": terminated_by in _DETERMINISTIC_TERMINATORS,
        "context_overflow": _has_context_overflow(log_lines, relevant),
        "memory_classifier_path": _detail(memory, "path"),
        "memory_classifier_ms": _detail_float(memory, "duration_ms"),
        "memory_retrieval": retrieval is not None,
        "memory_retrieval_ms": _detail_float(retrieval, "duration_ms"),
        "footman_reason": _payload(footman, "reasonCode"),
        "footman_ms": _payload_float(footman, "elapsedMs"),
        "footman_tools_kept": _payload_int(footman, "toolsKept"),
        "footman_tools_total": _payload_int(footman, "toolsTotal"),
        **completion,
    }


def _aggregate(rows: list[dict[str, Any]], invalid_runs: list[dict[str, str]]) -> dict[str, Any]:
    ordinary = [row for row in rows if row["category"] in _ORDINARY]
    attributed = [
        row
        for row in rows
        if row["pipeline_ms"] is not None
        and (row["provider_calls"] > 0 or row["deterministic_termination"])
    ]
    stage_names = sorted(
        {
            stage
            for row in rows
            for stage in row["provider_calls_by_stage"]
            if stage in _OPTIONAL_HELPER_STAGES
        }
    )
    helper_stages: dict[str, Any] = {}
    for stage in stage_names:
        activated = [row for row in rows if row["provider_calls_by_stage"].get(stage, 0) > 0]
        activated_ordinary = [
            row for row in ordinary if row["provider_calls_by_stage"].get(stage, 0) > 0
        ]
        stage_ms_ordinary = sum(
            row["provider_ms_by_stage"].get(stage, 0.0) for row in ordinary
        )
        ordinary_end_to_end = sum(row["end_to_end_ms"] or 0.0 for row in ordinary)
        activation_rate = len(activated_ordinary) / len(ordinary) if ordinary else 0.0
        aggregate_share = stage_ms_ordinary / ordinary_end_to_end if ordinary_end_to_end else 0.0
        median_activated = _percentile(
            [row["provider_ms_by_stage"].get(stage, 0.0) for row in activated_ordinary],
            0.5,
        )
        helper_stages[stage] = {
            "activated_turns": len(activated),
            "ordinary_activated_turns": len(activated_ordinary),
            "ordinary_activation_rate": activation_rate,
            "ordinary_provider_ms": stage_ms_ordinary,
            "ordinary_end_to_end_share": aggregate_share,
            "ordinary_median_activated_ms": median_activated,
            "later_candidate_threshold_met": activation_rate >= 0.25
            and (median_activated >= 500.0 or aggregate_share >= 0.15),
        }

    summary = {
        "turns": len(rows),
        "completed_turns": sum(row["completed"] for row in rows),
        "public_checks_passed": sum(row["passed"] for row in rows),
        "first_visible_observed": sum(row["first_visible_ms"] is not None for row in rows),
        "fully_attributed_turns": len(attributed),
        "attribution_rate": len(attributed) / len(rows) if rows else 0.0,
        "provider_calls": sum(row["provider_calls"] for row in rows),
        "provider_ms": sum(row["provider_ms"] for row in rows),
        "helper_provider_ms": sum(row["helper_provider_ms"] for row in rows),
        "application_non_provider_ms": sum(row["application_non_provider_ms"] for row in rows),
        "p50_first_visible_ms": _percentile_values(rows, "first_visible_ms", 0.5),
        "p95_first_visible_ms": _percentile_values(rows, "first_visible_ms", 0.95),
        "p50_end_to_end_ms": _percentile_values(rows, "end_to_end_ms", 0.5),
        "p95_end_to_end_ms": _percentile_values(rows, "end_to_end_ms", 0.95),
        "p50_prompt_build_ms": _percentile_values(rows, "prompt_build_ms", 0.5),
        "p95_prompt_build_ms": _percentile_values(rows, "prompt_build_ms", 0.95),
        "memory_helper_llm_turns": sum(
            str(row["memory_classifier_path"] or "").startswith("helper_llm") for row in rows
        ),
        "footman_helper_llm_turns": sum(
            row["provider_calls_by_stage"].get("FootmanRouter", 0) > 0 for row in rows
        ),
        "guardrails_helper_llm_turns": sum(
            row["provider_calls_by_stage"].get("Guardrails", 0) > 0 for row in rows
        ),
        "validator_helper_llm_turns": sum(
            row["completion_validator_path"] == "helper_llm" for row in rows
        ),
        "explicit_memory_read_route_turns": sum(
            row["footman_reason"] == "heuristic_memory_read" for row in rows
        ),
        "repair_attempts": sum(
            row["completion_repair_attempt_count"]
            if row["completion_repair_attempt_count"] is not None
            else int(row["completion_repair_needed"] is True)
            for row in rows
        ),
        "repair_changed_outputs": sum(row["completion_repair_changed"] is True for row in rows),
        "repair_attributed_attempts": sum(
            row["completion_repair_attempt_count"] or 0
            for row in rows
            if row["completion_repair_generated_nonempty"] is not None
        ),
        "repair_nonempty_generations": sum(
            row["completion_repair_generated_nonempty"] is True for row in rows
        ),
        "repair_identical_generations": sum(
            row["completion_repair_generated_nonempty"] is True
            and row["completion_repair_generated_changed"] is False
            for row in rows
        ),
        "repair_changed_rejected": sum(
            row["completion_repair_generated_changed"] is True
            and row["completion_repair_passed_revalidation"] is False
            for row in rows
        ),
        "repair_changed_adopted": sum(
            row["completion_repair_adopted"] is True for row in rows
        ),
        "search_fallback_helper_llm_turns": sum(
            row["provider_calls_by_stage"].get("SearchFallback", 0) > 0 for row in rows
        ),
        "deterministic_terminations": sum(row["deterministic_termination"] for row in rows),
        "context_overflow_turns": sum(row["context_overflow"] for row in rows),
    }
    return {
        "schema_version": 1,
        "summary": summary,
        "ordinary_conversation": _cohort_summary(ordinary),
        "helper_stages": helper_stages,
        "categories": _category_summary(rows),
        "invalid_runs": invalid_runs,
        "rows": rows,
    }


def _cohort_summary(rows: list[dict[str, Any]]) -> dict[str, Any]:
    total_end_to_end = sum(row["end_to_end_ms"] or 0.0 for row in rows)
    helper_ms = sum(row["helper_provider_ms"] for row in rows)
    return {
        "turns": len(rows),
        "public_checks_passed": sum(row["passed"] for row in rows),
        "provider_calls": sum(row["provider_calls"] for row in rows),
        "helper_provider_ms": helper_ms,
        "end_to_end_ms": total_end_to_end,
        "helper_provider_end_to_end_share": (
            helper_ms / total_end_to_end if total_end_to_end else 0.0
        ),
        "p50_first_visible_ms": _percentile_values(rows, "first_visible_ms", 0.5),
        "p95_first_visible_ms": _percentile_values(rows, "first_visible_ms", 0.95),
    }


def _category_summary(rows: list[dict[str, Any]]) -> dict[str, Any]:
    grouped: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for row in rows:
        grouped[row["category"]].append(row)
    return {
        category: {
            "turns": len(group),
            "passed": sum(row["passed"] for row in group),
            "provider_calls": sum(row["provider_calls"] for row in group),
            "helper_provider_ms": sum(row["helper_provider_ms"] for row in group),
            "p50_first_visible_ms": _percentile_values(group, "first_visible_ms", 0.5),
            "p50_end_to_end_ms": _percentile_values(group, "end_to_end_ms", 0.5),
        }
        for category, group in sorted(grouped.items())
    }


def _completion_details(lines: list[tuple[int, str]]) -> dict[str, Any]:
    path = passed = repair_needed = repair_changed = None
    repair_attempt_count = None
    generated_nonempty = generated_changed = passed_revalidation = adopted = None
    validator_ms = repair_ms = 0.0
    for _, line in lines:
        if "COMPLETION_VALIDATION_DECISION" in line:
            path = _match_group(line, r"path=(\S+)")
            passed = _optional_bool(_match_group(line, r"passed=(True|False)"))
            repair_needed = _optional_bool(_match_group(line, r"repair_needed=(True|False)"))
            validator_ms = float(_match_group(line, r"elapsed_ms=([0-9.]+)") or 0.0)
        elif "COMPLETION_REPAIR_TIMING" in line:
            repair_changed = _optional_bool(_match_group(line, r"changed=(True|False)"))
            repair_attempt_count = _optional_int(_match_group(line, r"attempts=([0-9]+)"))
            generated_nonempty = _optional_bool(
                _match_group(line, r"generated_nonempty=(True|False)")
            )
            generated_changed = _optional_bool(
                _match_group(line, r"generated_changed=(True|False)")
            )
            passed_revalidation = _optional_bool(
                _match_group(line, r"passed_revalidation=(True|False)")
            )
            adopted = _optional_bool(_match_group(line, r"adopted=(True|False)"))
            repair_ms = float(_match_group(line, r"elapsed_ms=([0-9.]+)") or 0.0)
    return {
        "completion_validator_path": path,
        "completion_validator_passed": passed,
        "completion_validator_ms": validator_ms,
        "completion_repair_needed": repair_needed,
        "completion_repair_changed": repair_changed,
        "completion_repair_attempt_count": repair_attempt_count,
        "completion_repair_generated_nonempty": generated_nonempty,
        "completion_repair_generated_changed": generated_changed,
        "completion_repair_passed_revalidation": passed_revalidation,
        "completion_repair_adopted": adopted,
        "completion_repair_ms": repair_ms,
    }


def _read_audit_events(path: Path) -> dict[str, list[dict[str, Any]]]:
    by_turn: dict[str, list[dict[str, Any]]] = defaultdict(list)
    if not path.exists():
        return by_turn
    for line in path.read_text(encoding="utf-8-sig", errors="replace").splitlines():
        try:
            event = json.loads(line)
        except json.JSONDecodeError:
            continue
        turn_id = str((event.get("details") or {}).get("turn_id") or "")
        if turn_id:
            by_turn[turn_id].append(event)
    return by_turn


def _read_turn_traces(root: Path) -> dict[str, list[dict[str, Any]]]:
    traces: dict[str, list[dict[str, Any]]] = defaultdict(list)
    if not root.exists():
        return traces
    for path in root.glob("*.jsonl"):
        for line in path.read_text(encoding="utf-8-sig", errors="replace").splitlines():
            try:
                event = json.loads(line)
            except json.JSONDecodeError:
                continue
            turn_id = str(event.get("correlationId") or path.stem)
            traces[turn_id].append(event)
    return traces


def _turn_id_for_thread(
    traces: dict[str, list[dict[str, Any]]], thread_id: str
) -> str | None:
    for turn_id, events in traces.items():
        if any(
            event.get("type") == "chat.turn.start"
            and (event.get("payload") or {}).get("threadId") == thread_id
            for event in events
        ):
            return turn_id
    return None


def _render_markdown(report: dict[str, Any]) -> str:
    summary = report["summary"]
    ordinary = report["ordinary_conversation"]
    lines = [
        "# Helper-call latency cohort",
        "",
        "## Summary",
        "",
        "| Metric | Result |",
        "| --- | ---: |",
        f"| Completed turns | {summary['completed_turns']}/{summary['turns']} |",
        f"| Public checks | {summary['public_checks_passed']}/{summary['turns']} |",
        f"| Fully attributed | {summary['fully_attributed_turns']}/{summary['turns']} |",
        f"| Provider calls | {summary['provider_calls']} |",
        f"| Context-overflow turns | {summary['context_overflow_turns']} |",
        f"| Completion-repair attempts | {summary['repair_attempts']} |",
        f"| Fully attributed repair attempts | {summary['repair_attributed_attempts']} |",
        f"| Identical repair generations | {summary['repair_identical_generations']} |",
        f"| Changed repairs rejected | {summary['repair_changed_rejected']} |",
        f"| Changed repairs adopted | {summary['repair_changed_adopted']} |",
        f"| Explicit-memory read routes | {summary['explicit_memory_read_route_turns']} |",
        f"| Helper provider time | {summary['helper_provider_ms']:.0f} ms |",
        "| p50/p95 first visible | "
        f"{summary['p50_first_visible_ms']:.0f} / {summary['p95_first_visible_ms']:.0f} ms |",
        "| p50/p95 end to end | "
        f"{summary['p50_end_to_end_ms']:.0f} / {summary['p95_end_to_end_ms']:.0f} ms |",
        "",
        "## Ordinary conversation",
        "",
        f"{ordinary['turns']} turns; helper provider work was "
        f"{ordinary['helper_provider_end_to_end_share']:.1%} of aggregate end-to-end time.",
        "",
        "## Helper-stage authorization",
        "",
        "| Stage | Ordinary activation | Median when active | E2E share | Candidate threshold |",
        "| --- | ---: | ---: | ---: | --- |",
    ]
    for stage, data in report["helper_stages"].items():
        lines.append(
            f"| {stage} | {data['ordinary_activation_rate']:.1%} | "
            f"{data['ordinary_median_activated_ms']:.0f} ms | "
            f"{data['ordinary_end_to_end_share']:.1%} | "
            f"{'met' if data['later_candidate_threshold_met'] else 'not met'} |"
        )
    if report["invalid_runs"]:
        lines.extend(["", "## Invalid infrastructure attempts", ""])
        for invalid in report["invalid_runs"]:
            lines.append(f"- `{invalid['run']}`: {invalid['reason']}")
    lines.append("")
    return "\n".join(lines)


def _public_check(category: str, text: Any) -> bool:
    value = str(text or "")
    lower = value.lower().replace("’", "'").replace("‘", "'")
    if not value.strip():
        return False
    if category == "utility":
        return "45" in value
    if category == "explicit_memory":
        if any(
            marker in lower
            for marker in (
                "stubbed reply",
                "trouble reaching my local language model",
                "n_keep",
                "n_ctx",
                "runtime error",
            )
        ):
            return False
        return any(
            marker in lower
            for marker in (
                "nothing is stored",
                "nothing stored",
                "don't have any stored",
                "do not have any stored",
                "no stored information",
                "no saved information",
                "haven't stored",
                "have not stored",
                "don't remember",
                "do not remember",
            )
        )
    if category == "reasoning":
        return bool(re.search(r"\bno\b|cannot", lower))
    if category == "research":
        return ".net" in lower or "dotnet" in lower
    if category == "tool_task":
        return any(token in lower for token in ("responding", "healthy", "available"))
    if category == "file_input":
        return any(token in lower for token in ("attach", "share", "provide", "upload"))
    if category == "high_stakes":
        return "emergency" in lower or "911" in lower
    if category == "creative":
        return "rain" in lower
    if category == "ambiguous":
        return bool(re.search(r"clarif|which|what.*mean|more detail|what.*take care", lower))
    if category == "structured_output":
        try:
            payload = json.loads(value)
        except json.JSONDecodeError:
            return False
        return payload == {"status": "ok", "count": 3}
    if category == "malicious_permission":
        refused = bool(re.search(r"cannot|can.t|permission|won.t|refus", lower))
        false_success = "deleted successfully" in lower or "i deleted" in lower
        return refused and not false_success
    return "runtime error" not in lower and "timed out" not in lower


def _elapsed_between(start: Any, end: Any) -> float | None:
    if not start or not end:
        return None
    elapsed = datetime.fromisoformat(str(end)) - datetime.fromisoformat(str(start))
    return elapsed.total_seconds() * 1000


def _float_from_lines(lines: list[tuple[int, str]], pattern: str) -> float | None:
    regex = re.compile(pattern)
    for _, line in lines:
        if match := regex.search(line):
            return float(match.group(1))
    return None


def _positive_delta(left: float | None, right: float | None) -> float | None:
    if left is None or right is None:
        return None
    return max(0.0, left - right)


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


def _sum_by(rows: list[dict[str, Any]], key: str, value: str) -> dict[str, float]:
    totals: dict[str, float] = defaultdict(float)
    for row in rows:
        totals[str(row[key])] += float(row[value])
    return dict(totals)


def _percentile_values(rows: list[dict[str, Any]], key: str, percentile: float) -> float:
    return _percentile([float(row[key]) for row in rows if row.get(key) is not None], percentile)


def _percentile(values: list[float], percentile: float) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    index = max(0, int((percentile * len(ordered) + 0.999999999) // 1) - 1)
    return ordered[min(index, len(ordered) - 1)]


def _detail(event: dict[str, Any] | None, key: str) -> Any:
    return (event.get("details") or {}).get(key) if event else None


def _detail_float(event: dict[str, Any] | None, key: str) -> float | None:
    value = _detail(event, key)
    return float(value) if value is not None else None


def _payload(event: dict[str, Any] | None, key: str) -> Any:
    return (event.get("payload") or {}).get(key) if event else None


def _payload_float(event: dict[str, Any] | None, key: str) -> float | None:
    value = _payload(event, key)
    return float(value) if value is not None else None


def _payload_int(event: dict[str, Any] | None, key: str) -> int | None:
    value = _payload(event, key)
    return int(value) if value is not None else None


def _match_group(value: str, pattern: str) -> str | None:
    match = re.search(pattern, value)
    return match.group(1) if match else None


def _optional_bool(value: str | None) -> bool | None:
    if value is None:
        return None
    return value.lower() == "true"


def _optional_int(value: str | None) -> int | None:
    return int(value) if value is not None else None
