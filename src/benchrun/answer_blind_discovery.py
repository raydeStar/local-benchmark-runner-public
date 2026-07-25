from __future__ import annotations

import hashlib
import json
import math
from collections import Counter, defaultdict
from dataclasses import dataclass
from pathlib import Path
from statistics import median
from typing import Any, Iterable


@dataclass(frozen=True)
class _DiscoveryCase:
    case_ref: str
    bucket: str
    passed: bool
    valid: bool | None
    runtime_error: bool
    parse_error: bool
    problem_count: int
    failure_label_count: int
    model_calls: int
    retry_count: int
    tokens_in: int | None
    tokens_out: int | None
    total_tokens: int | None
    latency_ms: int | None
    first_token_ms: int | None
    prompt_build_ms: int | None
    peak_vram_mb: int | None
    tools: tuple[tuple[str, bool, bool], ...]


@dataclass(frozen=True)
class _DiscoveryRun:
    label: str
    suite: str
    model_id: str
    quantization: str
    cases: tuple[_DiscoveryCase, ...]
    metadata: dict[str, Any]


def build_answer_blind_discovery(
    run_paths: Iterable[Path],
    *,
    cohort_name: str | None = None,
) -> dict[str, Any]:
    """Summarize harness-only discovery runs without copying task content."""

    normalized_cohort = cohort_name.strip() if cohort_name is not None else None
    if normalized_cohort == "":
        raise ValueError("Cohort name must not be empty.")

    runs = [_load_discovery_run(path) for path in run_paths]
    if not runs:
        raise ValueError("At least one run is required.")

    grouped: dict[tuple[str, str, str], list[_DiscoveryRun]] = defaultdict(list)
    for run in runs:
        grouped[(run.model_id, run.quantization, normalized_cohort or run.suite)].append(run)

    return {
        "schema_version": 1,
        "answer_blind": True,
        "content_fields_emitted": False,
        "report_kind": "harness_only_discovery",
        "run_count": len(runs),
        "cohorts": [
            _build_cohort(model_id, quantization, suite, cohort_runs)
            for (model_id, quantization, suite), cohort_runs in sorted(grouped.items())
        ],
    }


def write_answer_blind_discovery(
    run_paths: Iterable[Path],
    json_path: Path,
    *,
    cohort_name: str | None = None,
) -> dict[str, Path]:
    report = build_answer_blind_discovery(run_paths, cohort_name=cohort_name)
    json_path.parent.mkdir(parents=True, exist_ok=True)
    json_path.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    markdown_path = json_path.with_suffix(".md")
    markdown_path.write_text(render_answer_blind_discovery(report), encoding="utf-8")
    return {"json": json_path, "markdown": markdown_path}


def render_answer_blind_discovery(report: dict[str, Any]) -> str:
    lines = [
        "# Answer-Blind Harness Discovery",
        "",
        "This report contains allowlisted telemetry only. It emits no prompts, expected",
        "answers, parsed answers, model responses, tool arguments/results, scorer",
        "predicates, repository paths, or raw failure text.",
        "",
        f"Runs: {report['run_count']}",
        "",
    ]
    for cohort in report["cohorts"]:
        overall = cohort["overall"]
        lines.extend(
            [
                f"## {cohort['model_id']} ({cohort['quantization']})",
                "",
                f"Suite: `{cohort['suite']}`  ",
                f"Items: {overall['item_count']}  ",
                f"Strict: {overall['strict_correct']}/{overall['item_count']}  ",
                f"Valid: {overall['valid']}/{overall['item_count']}  ",
                f"Runtime errors: {overall['runtime_errors']}  ",
                f"Model calls: {overall['model_calls']}  ",
                f"Tokens: {_display(overall['total_tokens'])}  ",
                f"First token p50/p95: {_display(overall['first_token_p50_ms'])}/"
                f"{_display(overall['first_token_p95_ms'])} ms  ",
                f"End-to-end p50/p95: {_display(overall['latency_p50_ms'])}/"
                f"{_display(overall['latency_p95_ms'])} ms",
                "",
                "| Bucket | Items | Strict | Valid | Runtime errors | Calls | Tool calls |",
                "|---|---:|---:|---:|---:|---:|---:|",
            ]
        )
        for bucket, summary in cohort["buckets"].items():
            lines.append(
                f"| `{bucket}` | {summary['item_count']} | {summary['strict_correct']} | "
                f"{summary['valid']} | {summary['runtime_errors']} | "
                f"{summary['model_calls']} | {summary['tool_calls']} |"
            )
        lines.extend(["", "Tool observations:"])
        if cohort["tools"]:
            for name, summary in cohort["tools"].items():
                lines.append(
                    f"- `{name}`: {summary['calls']} calls, {summary['successful']} successful, "
                    f"{summary['errored']} errored"
                )
        else:
            lines.append("- none")
        lines.append("")
    return "\n".join(lines).rstrip() + "\n"


def _load_discovery_run(path: Path) -> _DiscoveryRun:
    run_json = path if path.name == "run.json" else path / "run.json"
    payload = json.loads(run_json.read_text(encoding="utf-8-sig"))
    metadata = payload.get("metadata") or {}
    mode = str(metadata.get("mode") or "")
    if mode != "harness_full":
        raise ValueError(
            f"Harness-only discovery requires mode 'harness_full', got '{mode}' in {run_json}."
        )

    provider = metadata.get("provider") or {}
    model_id = str(provider.get("model_id") or metadata.get("model") or "")
    quantization = str(provider.get("quantization") or "unknown")
    suite = str(metadata.get("suite_name") or payload.get("target") or "")
    if not model_id or not suite:
        raise ValueError(f"Run {run_json} is missing model or suite metadata.")

    cases = []
    seen_refs: set[str] = set()
    for case in payload.get("cases") or []:
        identity = f"{case.get('suite')}/{case.get('test_id')}"
        case_ref = hashlib.sha256(identity.encode("utf-8")).hexdigest()
        if case_ref in seen_refs:
            raise ValueError(f"Duplicate case identity in {run_json}.")
        seen_refs.add(case_ref)
        tools = tuple(
            (
                str(tool.get("tool_name") or "unknown"),
                tool.get("success") is True,
                bool(tool.get("error")),
            )
            for tool in (case.get("tool_calls") or [])
            if isinstance(tool, dict)
        )
        cases.append(
            _DiscoveryCase(
                case_ref=case_ref,
                bucket=str(case.get("bucket") or case.get("suite") or "unbucketed"),
                passed=case.get("passed") is True,
                valid=case.get("is_valid") if isinstance(case.get("is_valid"), bool) else None,
                runtime_error=bool(case.get("runtime_error")),
                parse_error=bool(case.get("parse_error")),
                problem_count=_collection_count(case.get("problems")),
                failure_label_count=_collection_count(case.get("failure_labels")),
                model_calls=_non_negative_int(case.get("model_calls")),
                retry_count=_non_negative_int(case.get("retry_count")),
                tokens_in=_optional_non_negative_int(case.get("tokens_in")),
                tokens_out=_optional_non_negative_int(case.get("tokens_out")),
                total_tokens=_optional_non_negative_int(case.get("total_tokens")),
                latency_ms=_optional_non_negative_int(case.get("latency_ms")),
                first_token_ms=_optional_non_negative_int(case.get("first_token_ms")),
                prompt_build_ms=_optional_non_negative_int(case.get("prompt_build_ms")),
                peak_vram_mb=_optional_non_negative_int(case.get("peak_vram_mb")),
                tools=tools,
            )
        )
    if not cases:
        raise ValueError(f"Run {run_json} contains no cases.")

    return _DiscoveryRun(
        label=str(payload.get("label") or ""),
        suite=suite,
        model_id=model_id,
        quantization=quantization,
        cases=tuple(cases),
        metadata=_safe_metadata(payload, metadata),
    )


def _safe_metadata(payload: dict[str, Any], metadata: dict[str, Any]) -> dict[str, Any]:
    provider = metadata.get("provider") or {}
    repositories = metadata.get("repositories") or {}
    integrity = metadata.get("integrity") or {}
    selection = metadata.get("selection") or {}
    return {
        "git_sha": _string_or_none(payload.get("git_sha")),
        "git_dirty": (
            payload.get("git_dirty")
            if isinstance(payload.get("git_dirty"), bool)
            else None
        ),
        "provider_name": _string_or_none(provider.get("provider_name")),
        "max_context_tokens": _optional_non_negative_int(provider.get("max_context_tokens")),
        "repositories": {
            name: {
                "sha": _string_or_none(value.get("sha")),
                "dirty": value.get("dirty") if isinstance(value.get("dirty"), bool) else None,
            }
            for name, value in repositories.items()
            if name in {"evaluator", "product"} and isinstance(value, dict)
        },
        "integrity": {
            key: _string_or_none(integrity.get(key))
            for key in (
                "config_sha256",
                "public_slice_sha256",
                "tool_manifest_sha256",
                "provider_settings_sha256",
                "raw_system_prompt_sha256",
            )
            if integrity.get(key) is not None
        },
        "selection_fingerprint": _string_or_none(selection.get("selection_fingerprint")),
    }


def _build_cohort(
    model_id: str,
    quantization: str,
    suite: str,
    runs: list[_DiscoveryRun],
) -> dict[str, Any]:
    _validate_comparable_runs(model_id, suite, runs)
    all_cases = [case for run in runs for case in run.cases]
    refs = [case.case_ref for case in all_cases]
    if len(refs) != len(set(refs)):
        raise ValueError(
            f"Case identities overlap across harness-only runs for {model_id} suite {suite}."
        )

    bucket_cases: dict[str, list[_DiscoveryCase]] = defaultdict(list)
    for case in all_cases:
        bucket_cases[case.bucket].append(case)

    tool_counter: dict[str, Counter[str]] = defaultdict(Counter)
    for case in all_cases:
        for name, success, errored in case.tools:
            tool_counter[name]["calls"] += 1
            tool_counter[name]["successful"] += success
            tool_counter[name]["errored"] += errored

    return {
        "model_id": model_id,
        "quantization": quantization,
        "suite": suite,
        "run_count": len(runs),
        "runs": [
            {
                "label_sha256": hashlib.sha256(run.label.encode("utf-8")).hexdigest(),
                "item_count": len(run.cases),
                "metadata": run.metadata,
            }
            for run in runs
        ],
        "overall": _summarize_cases(all_cases),
        "buckets": {
            bucket: _summarize_cases(cases)
            for bucket, cases in sorted(bucket_cases.items())
        },
        "tools": {
            name: dict(sorted(counts.items()))
            for name, counts in sorted(tool_counter.items())
        },
        "cases": [
            {
                "case_ref": case.case_ref,
                "bucket": case.bucket,
                "passed": case.passed,
                "valid": case.valid,
                "runtime_error": case.runtime_error,
                "parse_error": case.parse_error,
                "problem_count": case.problem_count,
                "failure_label_count": case.failure_label_count,
                "model_calls": case.model_calls,
                "retry_count": case.retry_count,
                "tokens_in": case.tokens_in,
                "tokens_out": case.tokens_out,
                "total_tokens": case.total_tokens,
                "latency_ms": case.latency_ms,
                "first_token_ms": case.first_token_ms,
                "prompt_build_ms": case.prompt_build_ms,
                "peak_vram_mb": case.peak_vram_mb,
                "tools": [
                    {"name": name, "success": success, "errored": errored}
                    for name, success, errored in case.tools
                ],
            }
            for case in sorted(all_cases, key=lambda item: item.case_ref)
        ],
    }


def _validate_comparable_runs(
    model_id: str,
    suite: str,
    runs: list[_DiscoveryRun],
) -> None:
    reference = _comparability_signature(runs[0].metadata)
    for run in runs[1:]:
        if _comparability_signature(run.metadata) != reference:
            raise ValueError(
                f"Incompatible provider, prompt, config, or repository metadata for "
                f"{model_id} cohort {suite}."
            )


def _comparability_signature(metadata: dict[str, Any]) -> tuple[Any, ...]:
    repositories = metadata["repositories"]
    integrity = metadata["integrity"]
    return (
        metadata["provider_name"],
        metadata["max_context_tokens"],
        integrity.get("config_sha256"),
        integrity.get("provider_settings_sha256"),
        integrity.get("raw_system_prompt_sha256"),
        tuple(
            (name, values.get("sha"), values.get("dirty"))
            for name, values in sorted(repositories.items())
        ),
    )


def _summarize_cases(cases: list[_DiscoveryCase]) -> dict[str, Any]:
    latencies = [case.latency_ms for case in cases if case.latency_ms is not None]
    first_tokens = [case.first_token_ms for case in cases if case.first_token_ms is not None]
    prompt_builds = [case.prompt_build_ms for case in cases if case.prompt_build_ms is not None]
    total_tokens = [case.total_tokens for case in cases if case.total_tokens is not None]
    peak_vram = [case.peak_vram_mb for case in cases if case.peak_vram_mb is not None]
    return {
        "item_count": len(cases),
        "strict_correct": sum(case.passed for case in cases),
        "valid": sum(case.valid is True for case in cases),
        "unknown_validity": sum(case.valid is None for case in cases),
        "runtime_errors": sum(case.runtime_error for case in cases),
        "parse_errors": sum(case.parse_error for case in cases),
        "problem_count": sum(case.problem_count for case in cases),
        "failure_label_count": sum(case.failure_label_count for case in cases),
        "model_calls": sum(case.model_calls for case in cases),
        "multi_call_items": sum(case.model_calls > 1 for case in cases),
        "retry_items": sum(case.retry_count > 0 for case in cases),
        "tool_calls": sum(len(case.tools) for case in cases),
        "successful_tool_calls": sum(success for case in cases for _, success, _ in case.tools),
        "errored_tool_calls": sum(errored for case in cases for _, _, errored in case.tools),
        "tokens_in": _sum_optional(case.tokens_in for case in cases),
        "tokens_out": _sum_optional(case.tokens_out for case in cases),
        "total_tokens": sum(total_tokens) if total_tokens else None,
        "latency_p50_ms": _percentile(latencies, 0.50),
        "latency_p95_ms": _percentile(latencies, 0.95),
        "first_token_p50_ms": _percentile(first_tokens, 0.50),
        "first_token_p95_ms": _percentile(first_tokens, 0.95),
        "prompt_build_p50_ms": _percentile(prompt_builds, 0.50),
        "prompt_build_p95_ms": _percentile(prompt_builds, 0.95),
        "peak_vram_mb": max(peak_vram) if peak_vram else None,
    }


def _collection_count(value: Any) -> int:
    return len(value) if isinstance(value, (list, tuple, set, dict)) else 0


def _non_negative_int(value: Any) -> int:
    parsed = _optional_non_negative_int(value)
    return parsed if parsed is not None else 0


def _optional_non_negative_int(value: Any) -> int | None:
    if isinstance(value, bool):
        return None
    if isinstance(value, int) and value >= 0:
        return value
    return None


def _sum_optional(values: Iterable[int | None]) -> int | None:
    present = [value for value in values if value is not None]
    return sum(present) if present else None


def _percentile(values: list[int], percentile: float) -> int | None:
    if not values:
        return None
    ordered = sorted(values)
    if percentile == 0.50:
        return int(round(median(ordered)))
    index = max(0, math.ceil(percentile * len(ordered)) - 1)
    return ordered[index]


def _string_or_none(value: Any) -> str | None:
    return value if isinstance(value, str) and value else None


def _display(value: Any) -> str:
    return "n/a" if value is None else str(value)
