from __future__ import annotations

import hashlib
import json
import math
from collections import Counter, defaultdict
from pathlib import Path
from statistics import median
from typing import Any, Iterable

from benchrun.answer_blind_discovery import build_answer_blind_discovery


def build_answer_blind_census(
    run_paths: Iterable[Path],
    *,
    census_name: str,
) -> dict[str, Any]:
    """Aggregate heterogeneous harness discoveries through their safe reports."""

    normalized_name = census_name.strip()
    if not normalized_name:
        raise ValueError("Census name must not be empty.")

    inputs = list(run_paths)
    if not inputs:
        raise ValueError("At least one run is required.")

    strata: list[dict[str, Any]] = []
    all_cases: list[dict[str, Any]] = []
    signatures: list[tuple[Any, ...]] = []
    model_id = ""
    quantization = ""

    for path in inputs:
        report = build_answer_blind_discovery([path])
        cohort = report["cohorts"][0]
        run = cohort["runs"][0]
        metadata = run["metadata"]
        _require_clean_repositories(metadata, path)

        signature = _cross_cohort_signature(cohort, metadata)
        signatures.append(signature)
        if not model_id:
            model_id = cohort["model_id"]
            quantization = cohort["quantization"]

        run_json = path if path.name == "run.json" else path / "run.json"
        strata.append(
            {
                "suite": cohort["suite"],
                "run_sha256": hashlib.sha256(run_json.read_bytes()).hexdigest(),
                "item_count": cohort["overall"]["item_count"],
                "strict_correct": cohort["overall"]["strict_correct"],
                "valid": cohort["overall"]["valid"],
                "runtime_errors": cohort["overall"]["runtime_errors"],
                "product_sha": metadata["repositories"]["product"]["sha"],
                "evaluator_sha": metadata["repositories"]["evaluator"]["sha"],
                "config_sha256": metadata["integrity"].get("config_sha256"),
                "selection_fingerprint": metadata.get("selection_fingerprint"),
            }
        )
        all_cases.extend(cohort["cases"])

    reference = signatures[0]
    if any(signature != reference for signature in signatures[1:]):
        raise ValueError(
            "Cross-cohort census requires identical model, quantization, provider, "
            "context, provider settings, and production prompt hashes."
        )

    case_refs = [case["case_ref"] for case in all_cases]
    if len(case_refs) != len(set(case_refs)):
        raise ValueError("Case identities overlap across census runs.")

    bucket_cases: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for case in all_cases:
        bucket_cases[str(case["bucket"])].append(case)

    buckets = {
        bucket: _summarize_safe_cases(cases) for bucket, cases in sorted(bucket_cases.items())
    }
    tools = _summarize_tools(all_cases)
    overall = _summarize_safe_cases(all_cases)

    return {
        "schema_version": 1,
        "answer_blind": True,
        "content_fields_emitted": False,
        "report_kind": "harness_outcome_census",
        "census_name": normalized_name,
        "model_id": model_id,
        "quantization": quantization,
        "run_count": len(strata),
        "product_sha_count": len({stratum["product_sha"] for stratum in strata}),
        "overall": overall,
        "buckets": buckets,
        "cluster_signals": {
            bucket: {
                "item_count": summary["item_count"],
                "strict_failures": summary["strict_failures"],
                "valid_failures": summary["valid_failures"],
                "invalid_or_runtime": summary["invalid_or_runtime"],
                "numeric_three_failure_cluster": summary["strict_failures"] >= 3,
                "all_valid_three_failure_cluster": (
                    summary["strict_failures"] >= 3
                    and summary["valid"] == summary["item_count"]
                    and summary["runtime_errors"] == 0
                ),
            }
            for bucket, summary in buckets.items()
        },
        "tools": tools,
        "strata": sorted(strata, key=lambda item: (item["suite"], item["run_sha256"])),
        "cases": sorted(all_cases, key=lambda item: item["case_ref"]),
    }


def write_answer_blind_census(
    run_paths: Iterable[Path],
    json_path: Path,
    *,
    census_name: str,
) -> dict[str, Path]:
    report = build_answer_blind_census(run_paths, census_name=census_name)
    json_path.parent.mkdir(parents=True, exist_ok=True)
    json_path.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    markdown_path = json_path.with_suffix(".md")
    markdown_path.write_text(render_answer_blind_census(report), encoding="utf-8")
    return {"json": json_path, "markdown": markdown_path}


def render_answer_blind_census(report: dict[str, Any]) -> str:
    overall = report["overall"]
    lines = [
        "# Answer-Blind Harness Outcome Census",
        "",
        "This cross-cohort report contains allowlisted telemetry only. It emits no",
        "case identifiers, prompts, expected or parsed answers, model responses, tool",
        "arguments/results, scorer predicates, repository paths, commands, or URLs.",
        "",
        f"Census: `{report['census_name']}`  ",
        f"Model: `{report['model_id']}` (`{report['quantization']}`)  ",
        f"Runs: {report['run_count']} across {report['product_sha_count']} product SHAs  ",
        f"Observed outcomes: {overall['item_count']}  ",
        f"Strict: {overall['strict_correct']}/{overall['item_count']}  ",
        f"Valid: {overall['valid']}/{overall['item_count']}  ",
        f"Runtime errors: {overall['runtime_errors']}  ",
        f"Model calls: {overall['model_calls']}  ",
        f"Tokens: {_display(overall['total_tokens'])}",
        "",
        "| Bucket | Items | Strict | Valid | Valid failures | Runtime | Calls | Tools |",
        "|---|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for bucket, summary in report["buckets"].items():
        lines.append(
            f"| `{bucket}` | {summary['item_count']} | {summary['strict_correct']} | "
            f"{summary['valid']} | {summary['valid_failures']} | "
            f"{summary['runtime_errors']} | {summary['model_calls']} | "
            f"{summary['tool_calls']} |"
        )

    lines.extend(["", "Numeric cluster signals:"])
    signals = [
        (bucket, signal)
        for bucket, signal in report["cluster_signals"].items()
        if signal["numeric_three_failure_cluster"]
    ]
    if signals:
        for bucket, signal in signals:
            all_valid = "yes" if signal["all_valid_three_failure_cluster"] else "no"
            lines.append(
                f"- `{bucket}`: {signal['strict_failures']} strict failures, "
                f"{signal['valid_failures']} valid failures, all-valid gate: {all_valid}"
            )
    else:
        lines.append("- none")

    lines.extend(["", "Provenance strata:"])
    for stratum in report["strata"]:
        lines.append(
            f"- `{stratum['suite']}`: {stratum['strict_correct']}/"
            f"{stratum['item_count']} strict, {stratum['valid']}/"
            f"{stratum['item_count']} valid, product `{stratum['product_sha'][:12]}`"
        )
    return "\n".join(lines).rstrip() + "\n"


def _require_clean_repositories(metadata: dict[str, Any], path: Path) -> None:
    repositories = metadata.get("repositories") or {}
    for name in ("evaluator", "product"):
        repository = repositories.get(name)
        if not isinstance(repository, dict) or not repository.get("sha"):
            raise ValueError(f"Run {path} is missing {name} repository provenance.")
        if repository.get("dirty") is not False:
            raise ValueError(f"Run {path} does not prove a clean {name} worktree.")


def _cross_cohort_signature(cohort: dict[str, Any], metadata: dict[str, Any]) -> tuple[Any, ...]:
    integrity = metadata.get("integrity") or {}
    return (
        cohort["model_id"],
        cohort["quantization"],
        metadata.get("provider_name"),
        metadata.get("max_context_tokens"),
        integrity.get("provider_settings_sha256"),
        integrity.get("raw_system_prompt_sha256"),
    )


def _summarize_safe_cases(cases: list[dict[str, Any]]) -> dict[str, Any]:
    latencies = _present_ints(case.get("latency_ms") for case in cases)
    first_tokens = _present_ints(case.get("first_token_ms") for case in cases)
    prompt_builds = _present_ints(case.get("prompt_build_ms") for case in cases)
    peak_vram = _present_ints(case.get("peak_vram_mb") for case in cases)
    case_totals = [_case_total_tokens(case) for case in cases]
    present_totals = [value for value in case_totals if value is not None]
    strict_correct = sum(case.get("passed") is True for case in cases)
    valid = sum(case.get("valid") is True for case in cases)
    runtime_errors = sum(case.get("runtime_error") is True for case in cases)
    return {
        "item_count": len(cases),
        "strict_correct": strict_correct,
        "strict_failures": len(cases) - strict_correct,
        "valid": valid,
        "valid_failures": sum(
            case.get("valid") is True and case.get("passed") is not True for case in cases
        ),
        "invalid_or_runtime": sum(
            case.get("valid") is not True or case.get("runtime_error") is True for case in cases
        ),
        "unknown_validity": sum(case.get("valid") is None for case in cases),
        "runtime_errors": runtime_errors,
        "parse_errors": sum(case.get("parse_error") is True for case in cases),
        "model_calls": sum(_non_negative_int(case.get("model_calls")) for case in cases),
        "retry_items": sum(_non_negative_int(case.get("retry_count")) > 0 for case in cases),
        "tool_calls": sum(len(case.get("tools") or []) for case in cases),
        "successful_tool_calls": sum(
            tool.get("success") is True for case in cases for tool in (case.get("tools") or [])
        ),
        "errored_tool_calls": sum(
            tool.get("errored") is True for case in cases for tool in (case.get("tools") or [])
        ),
        "tokens_in": _sum_optional(case.get("tokens_in") for case in cases),
        "tokens_out": _sum_optional(case.get("tokens_out") for case in cases),
        "total_tokens": sum(present_totals) if present_totals else None,
        "latency_p50_ms": _percentile(latencies, 0.50),
        "latency_p95_ms": _percentile(latencies, 0.95),
        "first_token_p50_ms": _percentile(first_tokens, 0.50),
        "first_token_p95_ms": _percentile(first_tokens, 0.95),
        "prompt_build_p50_ms": _percentile(prompt_builds, 0.50),
        "prompt_build_p95_ms": _percentile(prompt_builds, 0.95),
        "peak_vram_mb": max(peak_vram) if peak_vram else None,
    }


def _summarize_tools(cases: list[dict[str, Any]]) -> dict[str, dict[str, int]]:
    counts: dict[str, Counter[str]] = defaultdict(Counter)
    for case in cases:
        for tool in case.get("tools") or []:
            name = str(tool.get("name") or "unknown")
            counts[name]["calls"] += 1
            counts[name]["successful"] += tool.get("success") is True
            counts[name]["errored"] += tool.get("errored") is True
    return {name: dict(sorted(summary.items())) for name, summary in sorted(counts.items())}


def _case_total_tokens(case: dict[str, Any]) -> int | None:
    total = case.get("total_tokens")
    if isinstance(total, int) and not isinstance(total, bool) and total >= 0:
        return total
    tokens_in = case.get("tokens_in")
    tokens_out = case.get("tokens_out")
    if all(
        isinstance(value, int) and not isinstance(value, bool) and value >= 0
        for value in (tokens_in, tokens_out)
    ):
        return tokens_in + tokens_out
    return None


def _present_ints(values: Iterable[Any]) -> list[int]:
    return [
        value
        for value in values
        if isinstance(value, int) and not isinstance(value, bool) and value >= 0
    ]


def _non_negative_int(value: Any) -> int:
    return value if isinstance(value, int) and not isinstance(value, bool) and value >= 0 else 0


def _sum_optional(values: Iterable[Any]) -> int | None:
    present = _present_ints(values)
    return sum(present) if present else None


def _percentile(values: list[int], percentile: float) -> int | None:
    if not values:
        return None
    ordered = sorted(values)
    if percentile == 0.50:
        return int(round(median(ordered)))
    index = max(0, math.ceil(percentile * len(ordered)) - 1)
    return ordered[index]


def _display(value: Any) -> str:
    return "n/a" if value is None else str(value)
