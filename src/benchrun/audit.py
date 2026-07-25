from __future__ import annotations

import json
import math
import random
import re
from datetime import datetime
from pathlib import Path
from statistics import median
from typing import Any

from benchrun.diagnostics import inspect_result_rows, render_inspection
from benchrun.models import CaseResult, RunRecord, read_run_record


AUDIT_VERSION = "benchrun-audit-v1"
PUBLIC_BENCHMARK_NAMES = ("aime", "gpqa", "swe-bench", "swebench", "mmlu", "mmmu")
HARNESS_MODE_ORDER = {
    "same_prompt_direct": -1,
    "harness_full": 0,
    "harness_planner_only": 1,
    "harness_verifier_only": 2,
    "harness_retry_only": 3,
    "harness_tool_validated": 4,
    "harness_no_tools": 5,
}


def write_audit_package(run_paths: list[Path], out_dir: Path) -> dict[str, Path]:
    records = [(path, read_run_record(path)) for path in run_paths]
    rows = [row for run_path, record in records for row in _rows_for_record(run_path, record)]
    summaries = _summary_rows(rows)
    comparisons = _comparison_rows(summaries, rows)
    rollups = _rollup_summary_rows(rows)
    rollup_comparisons = _rollup_comparison_rows(rollups, rows)
    red_flags = _red_flags(rows, summaries)
    ablation_coverage = _ablation_coverage_rows(summaries, comparisons, rows)
    lift_attribution = _lift_attribution_rows(comparisons)
    claim_safety = _claim_safety(rows, summaries, comparisons, red_flags, ablation_coverage, lift_attribution)

    out_dir.mkdir(parents=True, exist_ok=True)
    results_path = out_dir / "results.jsonl"
    with results_path.open("w", encoding="utf-8") as handle:
        for row in rows:
            handle.write(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n")

    summary = {
        "audit_version": AUDIT_VERSION,
        "generated_at": datetime.utcnow().isoformat(timespec="seconds") + "Z",
        "runs": [_run_meta(path, record) for path, record in records],
        "summary": summaries,
        "comparisons": comparisons,
        "rollups": rollups,
        "rollup_comparisons": rollup_comparisons,
        "ablation_coverage": ablation_coverage,
        "lift_attribution": lift_attribution,
        "red_flags": red_flags,
        "claim_safety": claim_safety,
    }
    summary_path = out_dir / "summary.json"
    summary_path.write_text(json.dumps(summary, indent=2), encoding="utf-8")
    report_path = out_dir / "report.md"
    report_path.write_text(_render_report(summary), encoding="utf-8")
    html_path = out_dir / "report.html"
    html_path.write_text(_render_html_report(summary, rows), encoding="utf-8")
    failures_path = out_dir / "failures.md"
    failures_path.write_text(_render_failures(rows), encoding="utf-8")
    extreme_scores_path = out_dir / "extreme_scores.md"
    extreme_scores_path.write_text(_render_extreme_scores(rows), encoding="utf-8")
    red_flags_path = out_dir / "red_flags.md"
    red_flags_path.write_text(_render_red_flags(red_flags), encoding="utf-8")
    return {
        "results": results_path,
        "summary": summary_path,
        "report": report_path,
        "html": html_path,
        "failures": failures_path,
        "extreme_scores": extreme_scores_path,
        "red_flags": red_flags_path,
    }


def _run_meta(path: Path, record: RunRecord) -> dict[str, Any]:
    return {
        "path": str(path),
        "run_id": path.name,
        "label": record.label,
        "target": record.target,
        "adapter": record.adapter,
        "mode": _mode_for(record.adapter),
        "model_id": record.metadata.get("model") or record.metadata.get("model_name"),
        "case_count": len(record.cases),
        "exit_code": record.exit_code,
    }


def _rows_for_record(run_path: Path, record: RunRecord) -> list[dict[str, Any]]:
    reference_rows = _rows_from_reference_samples(run_path, record)
    if reference_rows:
        return reference_rows
    return [
        _row_from_case(run_path=run_path, record=record, case=case)
        for case in record.cases
    ]


def _row_from_case(*, run_path: Path, record: RunRecord, case: CaseResult) -> dict[str, Any]:
    direct_artifact = _direct_artifact(case)
    artifact_dir = _artifact_dir(record, case)
    input_payload = _input_payload(artifact_dir)
    steps = _steps(artifact_dir, case)
    usage = _usage_from_direct(direct_artifact)
    mode = _mode_for(record.adapter)
    provider = _provider(record, input_payload)
    model_id = _model_id(record, input_payload)
    output = case.raw_model_output or _direct_text(direct_artifact) or case.final_response
    is_skipped = case.status == "skipped"
    skip_reason = case.runtime_error if is_skipped else None
    runtime_error = None if is_skipped else (
        case.runtime_error or _runtime_error(case) or _transport_runtime_error(output)
    )
    parse_error = case.parse_error or _parse_error(case)
    is_valid = _is_valid(case, output, parse_error, runtime_error)
    score = case.overall_score if is_valid and runtime_error is None else None
    is_correct = bool(case.passed) if score is not None else False
    expected = case.expected_answer or _expected_from_input(input_payload) or _expected_from_problems(case.problems)
    harness_trace = case.harness_trace or _harness_trace(mode, case, steps)
    harness_judge_passed = _harness_judge_passed(harness_trace)
    harness_judge_status = _harness_judge_status(harness_trace)
    harness_judge_score = _harness_judge_score(case.metric_scores, harness_trace)
    scoring_disagreement = _scoring_disagreement(
        mode=mode,
        harness_judge_passed=harness_judge_passed,
        deterministic_correct=is_correct,
    )

    return {
        "audit_version": AUDIT_VERSION,
        "run_id": run_path.name,
        "timestamp": record.started_at.isoformat(),
        "run_label": record.label,
        "target": record.target,
        "adapter": record.adapter,
        "source_suite": case.suite,
        "suite_id": _suite_id(record, case),
        "item_id": case.test_id,
        "model_provider": provider,
        "model_id": model_id,
        "mode": mode,
        "prompt": case.prompt or _prompt_from_direct(direct_artifact) or _prompt_from_input(input_payload),
        "expected_answer": expected,
        "raw_model_output": output,
        "parsed_answer": case.parsed_answer or output,
        "score": score,
        "is_correct": is_correct,
        "is_valid": is_valid,
        "is_skipped": is_skipped,
        "skip_reason": skip_reason,
        "parse_error": parse_error,
        "runtime_error": runtime_error,
        "latency_ms": case.latency_ms,
        "first_token_ms": case.first_token_ms,
        "prompt_build_ms": case.prompt_build_ms,
        "model_calls": case.model_calls,
        "peak_vram_mb": case.peak_vram_mb,
        "input_tokens": case.tokens_in if case.tokens_in is not None else _int_or_none(usage.get("prompt_tokens")),
        "output_tokens": case.tokens_out if case.tokens_out is not None else _int_or_none(usage.get("completion_tokens")),
        "total_tokens": case.total_tokens if case.total_tokens is not None else _int_or_none(usage.get("total_tokens")),
        "estimated_cost": _estimated_cost(case, provider),
        "temperature": case.temperature if case.temperature is not None else _temperature_from_input(input_payload),
        "seed": case.seed,
        "max_tokens": case.max_tokens if case.max_tokens is not None else _max_tokens_from_input(input_payload),
        "harness_trace": harness_trace,
        "harness_judge_passed": harness_judge_passed,
        "harness_judge_status": harness_judge_status,
        "harness_judge_score": harness_judge_score,
        "scoring_disagreement": scoring_disagreement,
        "retry_count": case.retry_count if case.retry_count is not None else max((case.attempts or 1) - 1, 0),
        "tool_calls": case.tool_calls or _tool_calls_from_steps(steps) or _tool_calls_from_direct(direct_artifact),
        "scorer_version": case.scorer_version or _scorer_version(record, case),
        "status": case.status,
        "threshold": case.threshold,
        "problems": case.problems,
        "failure_labels": case.failure_labels,
        "data_kind": _data_kind(record, case),
        "artifact_path": case.artifact_path,
        "final_path": case.final_path,
        "score_path": case.score_path,
        "steps_path": case.steps_path,
    }


def _rows_from_reference_samples(run_path: Path, record: RunRecord) -> list[dict[str, Any]]:
    if record.adapter != "reference":
        return []
    sample_paths = sorted(run_path.rglob("samples_*.jsonl"))
    if not sample_paths:
        return []
    rows = []
    for sample_path in sample_paths:
        for sample in _iter_jsonl(sample_path):
            score, parse_error = _sample_score(sample)
            output = _sample_output(sample)
            is_valid = parse_error is None and bool(output)
            stored_score = score if is_valid else None
            rows.append(
                {
                    "audit_version": AUDIT_VERSION,
                    "run_id": run_path.name,
                    "timestamp": record.started_at.isoformat(),
                    "run_label": record.label,
                    "target": record.target,
                    "adapter": record.adapter,
                    "source_suite": _sample_task_name(sample_path),
                    "suite_id": str(record.metadata.get("benchmark_family") or _sample_task_name(sample_path)),
                    "item_id": str(sample.get("doc_id") if sample.get("doc_id") is not None else len(rows)),
                    "model_provider": _provider(record, {}),
                    "model_id": _model_id(record, {}),
                    "mode": "raw_reference",
                    "prompt": _sample_prompt(sample),
                    "expected_answer": _sample_expected(sample),
                    "raw_model_output": output,
                    "parsed_answer": output,
                    "score": stored_score,
                    "is_correct": bool(stored_score is not None and stored_score >= 1),
                    "is_valid": is_valid,
                    "is_skipped": False,
                    "skip_reason": None,
                    "parse_error": parse_error,
                    "runtime_error": None,
                    "latency_ms": None,
                    "input_tokens": None,
                    "output_tokens": None,
                    "total_tokens": None,
                    "estimated_cost": _estimated_cost(CaseResult(suite="reference", test_id="sample", passed=False), _provider(record, {})),
                    "temperature": _sample_temperature(sample),
                    "seed": None,
                    "max_tokens": _sample_max_tokens(sample),
                    "harness_trace": None,
                    "harness_judge_passed": None,
                    "harness_judge_status": None,
                    "harness_judge_score": None,
                    "scoring_disagreement": False,
                    "retry_count": 0,
                    "tool_calls": [],
                    "scorer_version": str(record.metadata.get("score_kind") or _sample_metric_name(sample) or "lm-eval-sample"),
                    "status": "score" if is_valid else "invalid",
                    "threshold": None,
                    "problems": [] if is_valid else [parse_error or "invalid sample output"],
                    "failure_labels": [] if stored_score and stored_score >= 1 else ["reference sample miss"],
                    "data_kind": _data_kind(record, CaseResult(suite="reference", test_id="sample", passed=False)),
                    "artifact_path": str(sample_path),
                    "final_path": None,
                    "score_path": None,
                    "steps_path": None,
                }
            )
    return _dedupe_reference_sample_rows(rows)


def _dedupe_reference_sample_rows(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    grouped: dict[tuple[str, str], list[dict[str, Any]]] = {}
    for row in rows:
        grouped.setdefault((str(row["suite_id"]), str(row["item_id"])), []).append(row)
    deduped = []
    for group in grouped.values():
        chosen = sorted(
            group,
            key=lambda row: (
                0 if not row.get("is_valid") else 1,
                0 if row.get("score") is not None else 1,
            ),
        )[0]
        chosen = dict(chosen)
        chosen["sample_variant_count"] = len(group)
        deduped.append(chosen)
    return sorted(deduped, key=lambda row: (str(row["suite_id"]), str(row["item_id"])))


def _iter_jsonl(path: Path):
    for line in path.read_text(encoding="utf-8-sig").splitlines():
        if not line.strip():
            continue
        try:
            payload = json.loads(line)
        except json.JSONDecodeError:
            continue
        if isinstance(payload, dict):
            yield payload


def _sample_task_name(path: Path) -> str:
    name = path.stem
    if name.startswith("samples_"):
        name = name[len("samples_") :]
    return re.sub(r"_\d{4}[-_].*$", "", name)


def _sample_prompt(sample: dict[str, Any]) -> str | None:
    arguments = sample.get("arguments")
    if isinstance(arguments, dict):
        first = arguments.get("gen_args_0")
        if isinstance(first, dict) and isinstance(first.get("arg_0"), str):
            return first["arg_0"]
    doc = sample.get("doc")
    if isinstance(doc, dict):
        return str(doc.get("problem") or doc.get("question") or doc.get("Question") or "").strip() or None
    return None


def _sample_expected(sample: dict[str, Any]) -> str | None:
    if sample.get("target") is not None:
        return str(sample["target"])
    doc = sample.get("doc")
    if isinstance(doc, dict):
        for key in ("answer", "Correct Answer", "correct_answer"):
            if doc.get(key) is not None:
                return str(doc[key])
    return None


def _sample_output(sample: dict[str, Any]) -> str | None:
    filtered = sample.get("filtered_resps")
    if isinstance(filtered, list) and filtered:
        return _stringify_sample_value(filtered[0])
    responses = sample.get("resps")
    if isinstance(responses, list) and responses:
        return _stringify_sample_value(responses[0])
    return None


def _stringify_sample_value(value: Any) -> str:
    if isinstance(value, str):
        return value.strip()
    if isinstance(value, list):
        return json.dumps(value, ensure_ascii=False)
    return str(value)


def _sample_score(sample: dict[str, Any]) -> tuple[float | None, str | None]:
    output = _sample_output(sample)
    if output == "[invalid]":
        return None, "lm-eval strict-match returned [invalid]."
    metric = _sample_metric_name(sample)
    if metric and sample.get(metric) is not None:
        return float(sample[metric]), None
    for key, value in sample.items():
        if key.startswith(("exact_match", "acc")) and isinstance(value, (int, float)):
            return float(value), None
    return None, None


def _sample_metric_name(sample: dict[str, Any]) -> str | None:
    metrics = sample.get("metrics")
    if isinstance(metrics, list):
        for metric in metrics:
            if isinstance(metric, str) and sample.get(metric) is not None:
                return metric
    for key in ("exact_match", "acc", "acc_norm"):
        if sample.get(key) is not None:
            return key
    return None


def _sample_temperature(sample: dict[str, Any]) -> float | None:
    arguments = sample.get("arguments")
    if not isinstance(arguments, dict):
        return None
    first = arguments.get("gen_args_0")
    if not isinstance(first, dict):
        return None
    arg_1 = first.get("arg_1")
    if isinstance(arg_1, dict) and arg_1.get("temperature") is not None:
        return float(arg_1["temperature"])
    return None


def _sample_max_tokens(sample: dict[str, Any]) -> int | None:
    arguments = sample.get("arguments")
    if not isinstance(arguments, dict):
        return None
    first = arguments.get("gen_args_0")
    if not isinstance(first, dict):
        return None
    arg_1 = first.get("arg_1")
    if isinstance(arg_1, dict) and arg_1.get("max_gen_toks") is not None:
        return int(arg_1["max_gen_toks"])
    return None


def _direct_artifact(case: CaseResult) -> dict[str, Any]:
    if not case.artifact_path:
        return {}
    path = Path(case.artifact_path) / f"{case.test_id}.json"
    if not path.exists():
        return {}
    try:
        return json.loads(path.read_text(encoding="utf-8-sig"))
    except Exception:
        return {}


def _artifact_dir(record: RunRecord, case: CaseResult) -> Path | None:
    candidates = []
    if case.artifact_path:
        candidates.append(Path(case.artifact_path))
    if record.copied_artifact_path:
        copied = Path(record.copied_artifact_path)
        candidates.extend(path for path in copied.rglob("iter-*") if path.parent.name == case.test_id)
    for path in candidates:
        if path.exists():
            return path
    return None


def _input_payload(artifact_dir: Path | None) -> dict[str, Any]:
    if artifact_dir is None:
        return {}
    path = artifact_dir / "input.json"
    if not path.exists():
        return {}
    try:
        return json.loads(path.read_text(encoding="utf-8-sig"))
    except Exception:
        return {}


def _steps(artifact_dir: Path | None, case: CaseResult) -> list[dict[str, Any]]:
    path = Path(case.steps_path) if case.steps_path else (artifact_dir / "steps.jsonl" if artifact_dir else None)
    if path is None or not path.exists():
        return []
    steps = []
    for line in path.read_text(encoding="utf-8-sig").splitlines():
        if not line.strip():
            continue
        try:
            payload = json.loads(line)
        except json.JSONDecodeError:
            continue
        if isinstance(payload, dict):
            steps.append(payload)
    return steps


def _usage_from_direct(artifact: dict[str, Any]) -> dict[str, Any]:
    response = artifact.get("response") if isinstance(artifact.get("response"), dict) else {}
    usage = response.get("usage") if isinstance(response.get("usage"), dict) else {}
    return usage


def _direct_text(artifact: dict[str, Any]) -> str | None:
    text = artifact.get("text")
    return str(text) if text is not None else None


def _prompt_from_direct(artifact: dict[str, Any]) -> str | None:
    prompt = artifact.get("prompt")
    return str(prompt) if prompt is not None else None


def _prompt_from_input(payload: dict[str, Any]) -> str | None:
    test = payload.get("test") if isinstance(payload.get("test"), dict) else {}
    prompt = test.get("user_message")
    return str(prompt) if prompt is not None else None


def _expected_from_input(payload: dict[str, Any]) -> str | None:
    test = payload.get("test") if isinstance(payload.get("test"), dict) else {}
    metadata = test.get("metadata") if isinstance(test.get("metadata"), dict) else {}
    if metadata.get("expected_answer") is not None:
        return str(metadata["expected_answer"])
    expectations = test.get("expectations") if isinstance(test.get("expectations"), dict) else {}
    keywords = expectations.get("required_keywords")
    if isinstance(keywords, list) and keywords:
        return "required keywords: " + ", ".join(str(keyword) for keyword in keywords)
    return None


def _expected_from_problems(problems: list[str]) -> str | None:
    for problem in problems:
        match = re.search(r"Expected exactly ('|\")(.+?)\1", problem)
        if match:
            return match.group(2)
    return None


def _runtime_error(case: CaseResult) -> str | None:
    if case.status != "error":
        return None
    return "\n".join(case.problems) or case.final_response or "runtime error"


def _transport_runtime_error(output: str | None) -> str | None:
    if not output:
        return None
    normalized = " ".join(str(output).split()).lower()
    if "no connection could be made because the target machine actively refused it" in normalized:
        return str(output).strip()
    if "connection refused" in normalized:
        return str(output).strip()
    if "actively refused" in normalized and re.search(r"\b127\.0\.0\.1:\d+\b", normalized):
        return str(output).strip()
    return None


def _parse_error(case: CaseResult) -> str | None:
    for problem in case.problems:
        if problem.startswith("Expected valid JSON:"):
            return problem
    if case.status == "invalid":
        return "\n".join(case.problems) or "invalid output"
    return None


def _is_valid(case: CaseResult, output: str | None, parse_error: str | None, runtime_error: str | None) -> bool:
    if case.is_valid is not None:
        return bool(case.is_valid) and runtime_error is None
    if runtime_error is not None or parse_error is not None:
        return False
    if case.overall_score is not None:
        return True
    if output is None or output.strip() == "":
        return False
    return True


def _harness_judge_passed(harness_trace: dict[str, Any] | None) -> bool | None:
    if not isinstance(harness_trace, dict):
        return None
    value = harness_trace.get("sir_passed")
    if isinstance(value, bool):
        return value
    if isinstance(value, str):
        lowered = value.strip().lower()
        if lowered in {"true", "pass", "passed", "yes"}:
            return True
        if lowered in {"false", "fail", "failed", "no"}:
            return False
    return None


def _harness_judge_status(harness_trace: dict[str, Any] | None) -> str | None:
    if not isinstance(harness_trace, dict):
        return None
    value = harness_trace.get("sir_status")
    return str(value) if value is not None else None


def _harness_judge_score(metric_scores: dict[str, float], harness_trace: dict[str, Any] | None) -> float | None:
    for value in (
        metric_scores.get("sir_harness_score"),
        metric_scores.get("sir_overall_score"),
        harness_trace.get("sir_harness_score") if isinstance(harness_trace, dict) else None,
        harness_trace.get("sir_score") if isinstance(harness_trace, dict) else None,
    ):
        if value is None:
            continue
        try:
            return float(value)
        except (TypeError, ValueError):
            continue
    return None


def _scoring_disagreement(
    *,
    mode: str,
    harness_judge_passed: bool | None,
    deterministic_correct: bool,
) -> bool:
    if not str(mode).startswith("harness") or harness_judge_passed is None:
        return False
    return bool(harness_judge_passed) != bool(deterministic_correct)


def _suite_id(record: RunRecord, case: CaseResult) -> str:
    family = record.metadata.get("benchmark_family")
    if family:
        return str(family)
    return case.bucket or case.suite


def _mode_for(adapter: str) -> str:
    if adapter == "direct-lmstudio":
        return "raw"
    if adapter == "eval-raw":
        return "raw"
    if adapter == "eval-same-prompt-direct":
        return "same_prompt_direct"
    if adapter.startswith("eval-harness-"):
        return adapter[len("eval-") :].replace("-", "_")
    if adapter in {"sir-thaddeus", "sir-thaddeus-benchmark"}:
        return "harness_full"
    if adapter == "reference":
        return "raw_reference"
    return adapter


def _provider(record: RunRecord, input_payload: dict[str, Any]) -> str:
    provider_meta = record.metadata.get("provider")
    if isinstance(provider_meta, dict) and provider_meta.get("provider_name"):
        return str(provider_meta["provider_name"])
    endpoint = str(record.metadata.get("base_url") or record.metadata.get("model_endpoint") or "")
    if endpoint.startswith("hf://"):
        return "huggingface"
    if endpoint.startswith("http://") or endpoint.startswith("https://"):
        return "local" if "127.0.0.1" in endpoint or "localhost" in endpoint else "external"
    model_params = input_payload.get("model_params") if isinstance(input_payload.get("model_params"), dict) else {}
    base_url = str(model_params.get("base_url") or "")
    if "127.0.0.1" in base_url or "localhost" in base_url:
        return "local"
    if record.adapter == "reference":
        return "external-command"
    return "local" if record.adapter in {"direct-lmstudio", "sir-thaddeus", "sir-thaddeus-benchmark"} else "unknown"


def _model_id(record: RunRecord, input_payload: dict[str, Any]) -> str | None:
    model_params = input_payload.get("model_params") if isinstance(input_payload.get("model_params"), dict) else {}
    value = (
        record.metadata.get("model")
        or record.metadata.get("model_name")
        or model_params.get("model")
    )
    return str(value) if value is not None else None


def _temperature_from_input(payload: dict[str, Any]) -> float | None:
    model_params = payload.get("model_params") if isinstance(payload.get("model_params"), dict) else {}
    value = model_params.get("temperature")
    return float(value) if value is not None else None


def _max_tokens_from_input(payload: dict[str, Any]) -> int | None:
    model_params = payload.get("model_params") if isinstance(payload.get("model_params"), dict) else {}
    value = model_params.get("max_tokens")
    return int(value) if value is not None else None


def _harness_trace(mode: str, case: CaseResult, steps: list[dict[str, Any]]) -> dict[str, Any] | None:
    if not mode.startswith("harness"):
        return None
    return {
        "steps_path": case.steps_path,
        "step_count": len(steps),
        "tool_call_count": sum(1 for step in steps if step.get("step_type") == "tool_call"),
        "final_response_seen": any(step.get("step_type") == "final_response" for step in steps),
    }


def _tool_calls_from_steps(steps: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return [
        {
            "tool_name": step.get("tool_name"),
            "arguments": step.get("arguments"),
            "call_id": step.get("call_id"),
        }
        for step in steps
        if step.get("step_type") == "tool_call"
    ]


def _tool_calls_from_direct(artifact: dict[str, Any]) -> list[dict[str, Any]]:
    response = artifact.get("response") if isinstance(artifact.get("response"), dict) else {}
    choices = response.get("choices") or []
    if not choices:
        return []
    message = choices[0].get("message") or {}
    tool_calls = message.get("tool_calls") or []
    return [call for call in tool_calls if isinstance(call, dict)]


def _estimated_cost(case: CaseResult, provider: str) -> float | None:
    if case.estimated_cost is not None:
        return case.estimated_cost
    if provider in {"local", "mock", "external-command"}:
        return 0.0
    return None


def _scorer_version(record: RunRecord, case: CaseResult) -> str | None:
    if record.adapter == "direct-lmstudio":
        return "direct-lmstudio-v1-legacy"
    if record.adapter in {"sir-thaddeus", "sir-thaddeus-benchmark"}:
        return f"sir-thaddeus-{case.profile or 'harness'}"
    if record.adapter == "reference":
        return str(record.metadata.get("score_kind") or "reference-extractor")
    return None


def _data_kind(record: RunRecord, case: CaseResult) -> str:
    if record.metadata.get("data_kind"):
        return str(record.metadata["data_kind"])
    family = str(record.metadata.get("benchmark_family") or record.target or case.suite).lower()
    if record.adapter == "reference" and record.metadata.get("leaderboard_comparable"):
        return "real_benchmark"
    if record.adapter == "sir-thaddeus-benchmark":
        return "real_benchmark_harness_sample"
    if "smoke" in family or "smoke" in case.suite.lower():
        return "sanity_fixture"
    if any(name in family for name in PUBLIC_BENCHMARK_NAMES):
        return "proxy_or_partial_reference"
    return "proxy"


def _summary_rows(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    groups: dict[tuple[str, str, str, str], list[dict[str, Any]]] = {}
    for row in rows:
        key = (
            str(row["suite_id"]),
            str(row["mode"]),
            str(row.get("model_provider") or "unknown"),
            str(row.get("model_id") or "unknown"),
        )
        groups.setdefault(key, []).append(row)

    summaries = []
    for (suite_id, mode, provider, model_id), group in sorted(groups.items()):
        summaries.append(_aggregate_summary(group, suite_id, mode, provider, model_id))
    return summaries


def _rollup_summary_rows(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    groups: dict[tuple[str, str, str, str], list[dict[str, Any]]] = {}
    for row in rows:
        key = (
            str(row.get("target") or "unknown"),
            str(row["mode"]),
            str(row.get("model_provider") or "unknown"),
            str(row.get("model_id") or "unknown"),
        )
        groups.setdefault(key, []).append(row)

    rollups = []
    for (target, mode, provider, model_id), group in sorted(groups.items()):
        rollup = _aggregate_summary(group, target, mode, provider, model_id)
        rollup["target"] = target
        rollup["suite_count"] = len({str(row.get("suite_id") or "unknown") for row in group})
        rollup["item_count"] = len({str(row.get("item_id") or "unknown") for row in group})
        rollups.append(rollup)
    return rollups


def _aggregate_summary(
    group: list[dict[str, Any]],
    suite_id: str,
    mode: str,
    provider: str,
    model_id: str,
) -> dict[str, Any]:
    stored_scores = [float(row["score"]) for row in group if row.get("score") is not None]
    scores = [
        score
        for row in group
        if (score := _effective_score(row)) is not None
    ]
    valid_rows = [row for row in group if row.get("is_valid") and row.get("runtime_error") is None]
    error_rows = [row for row in group if row.get("runtime_error")]
    parse_rows = [row for row in group if row.get("parse_error")]
    skipped_rows = [row for row in group if row.get("is_skipped")]
    invalid_rows = [
        row
        for row in group
        if not row.get("is_valid") and not row.get("runtime_error") and not row.get("is_skipped")
    ]
    disagreement_rows = [row for row in group if row.get("scoring_disagreement")]
    latencies = [row["latency_ms"] for row in group if row.get("latency_ms") is not None]
    first_tokens = [row["first_token_ms"] for row in group if row.get("first_token_ms") is not None]
    prompt_builds = [row["prompt_build_ms"] for row in group if row.get("prompt_build_ms") is not None]
    model_calls = [row["model_calls"] for row in group if row.get("model_calls") is not None]
    peak_vram = [row["peak_vram_mb"] for row in group if row.get("peak_vram_mb") is not None]
    token_totals = [row["total_tokens"] for row in group if row.get("total_tokens") is not None]
    retries = [row["retry_count"] for row in group if row.get("retry_count") is not None]
    costs = [row["estimated_cost"] for row in group if row.get("estimated_cost") is not None]
    score = sum(scores) / len(scores) if scores else None
    ci_low, ci_high = _confidence_interval(score, len(scores))
    return {
        "suite_id": suite_id,
        "mode": mode,
        "model_provider": provider,
        "model_id": model_id if model_id != "unknown" else None,
        "score": score,
        "n": len(group),
        "scored_n": len(stored_scores),
        "valid_n": len(valid_rows),
        "invalid_rate": len(invalid_rows) / len(group) if group else 0.0,
        "error_rate": len(error_rows) / len(group) if group else 0.0,
        "skipped_n": len(skipped_rows),
        "skipped_rate": len(skipped_rows) / len(group) if group else 0.0,
        "parse_failure_rate": len(parse_rows) / len(group) if group else 0.0,
        "scoring_disagreement_count": len(disagreement_rows),
        "scoring_disagreement_rate": len(disagreement_rows) / len(group) if group else 0.0,
        "ci_low": ci_low,
        "ci_high": ci_high,
        "median_latency_ms": median(latencies) if latencies else None,
        "p95_latency_ms": _percentile(latencies, 0.95),
        "median_first_token_ms": median(first_tokens) if first_tokens else None,
        "p95_first_token_ms": _percentile(first_tokens, 0.95),
        "median_prompt_build_ms": median(prompt_builds) if prompt_builds else None,
        "total_model_calls": sum(model_calls) if model_calls else None,
        "average_model_calls": sum(model_calls) / len(model_calls) if model_calls else None,
        "peak_vram_mb": max(peak_vram) if peak_vram else None,
        "average_tokens": sum(token_totals) / len(token_totals) if token_totals else None,
        "estimated_cost": sum(costs) if costs else None,
        "retry_count": sum(retries) if retries else 0,
        "data_kind": _dominant(row.get("data_kind") for row in group),
    }


def _comparison_rows(summaries: list[dict[str, Any]], rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    by_suite_model: dict[tuple[str, str, str], list[dict[str, Any]]] = {}
    for row in summaries:
        key = (
            str(row["suite_id"]),
            str(row.get("model_provider") or "unknown"),
            str(row.get("model_id") or "unknown"),
        )
        by_suite_model.setdefault(key, []).append(row)
    comparisons = []
    for (suite_id, provider, model_id), group in sorted(by_suite_model.items()):
        raw = _best_summary(group, {"raw", "raw_reference"})
        if raw is None:
            continue
        harness_rows = sorted(
            [row for row in group if _is_harness_mode(str(row.get("mode") or ""))],
            key=lambda row: _harness_mode_sort_key(str(row.get("mode") or "")),
        )
        for harness in harness_rows:
            comparisons.append(_comparison_row(suite_id, provider, model_id, raw, harness, rows))
    return comparisons


def _rollup_comparison_rows(rollups: list[dict[str, Any]], rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    by_target_model: dict[tuple[str, str, str], list[dict[str, Any]]] = {}
    for row in rollups:
        key = (
            str(row["target"]),
            str(row.get("model_provider") or "unknown"),
            str(row.get("model_id") or "unknown"),
        )
        by_target_model.setdefault(key, []).append(row)
    comparisons = []
    for (target, provider, model_id), group in sorted(by_target_model.items()):
        raw = _best_summary(group, {"raw", "raw_reference"})
        if raw is None:
            continue
        harness_rows = sorted(
            [row for row in group if _is_harness_mode(str(row.get("mode") or ""))],
            key=lambda row: _harness_mode_sort_key(str(row.get("mode") or "")),
        )
        for harness in harness_rows:
            comparisons.append(_rollup_comparison_row(target, provider, model_id, raw, harness, rows))
    return comparisons


def _comparison_row(
    suite_id: str,
    provider: str,
    model_id: str,
    raw: dict[str, Any],
    harness: dict[str, Any],
    rows: list[dict[str, Any]],
) -> dict[str, Any]:
    raw_score = raw.get("score")
    harness_score = harness.get("score")
    delta = (
        float(harness_score) - float(raw_score)
        if raw_score is not None and harness_score is not None
        else None
    )
    relative_lift = (
        delta / float(raw_score)
        if delta is not None and raw_score is not None and float(raw_score) > 0
        else None
    )
    paired_deltas = _paired_score_deltas(
        rows,
        suite_id=suite_id,
        provider=provider,
        model_id=model_id,
        raw_mode=str(raw["mode"]),
        harness_mode=str(harness["mode"]),
    )
    delta_ci = _bootstrap_mean_interval(paired_deltas)
    return {
        "suite_id": suite_id,
        "model_provider": provider if provider != "unknown" else None,
        "model_id": model_id if model_id != "unknown" else None,
        "harness_mode": harness["mode"],
        "raw_score": raw_score,
        "harness_score": harness_score,
        "delta": delta,
        "paired_n": len(paired_deltas),
        "delta_ci": [delta_ci[0], delta_ci[1]],
        "delta_ci_method": "paired_bootstrap_mean" if paired_deltas else None,
        "relative_lift": relative_lift,
        "raw_n": raw["n"],
        "harness_n": harness["n"],
        "raw_valid_n": raw["valid_n"],
        "harness_valid_n": harness["valid_n"],
        "raw_invalid_rate": raw["invalid_rate"],
        "harness_invalid_rate": harness["invalid_rate"],
        "raw_error_rate": raw["error_rate"],
        "harness_error_rate": harness["error_rate"],
        "raw_skipped_rate": raw.get("skipped_rate", 0.0),
        "harness_skipped_rate": harness.get("skipped_rate", 0.0),
        "raw_parse_failure_rate": raw["parse_failure_rate"],
        "harness_parse_failure_rate": harness["parse_failure_rate"],
        "harness_scoring_disagreement_rate": harness.get("scoring_disagreement_rate", 0.0),
        "raw_ci": [raw["ci_low"], raw["ci_high"]],
        "harness_ci": [harness["ci_low"], harness["ci_high"]],
        "raw_median_latency_ms": raw["median_latency_ms"],
        "harness_median_latency_ms": harness["median_latency_ms"],
        "raw_p95_latency_ms": raw["p95_latency_ms"],
        "harness_p95_latency_ms": harness["p95_latency_ms"],
        "raw_total_model_calls": raw["total_model_calls"],
        "harness_total_model_calls": harness["total_model_calls"],
        "raw_peak_vram_mb": raw["peak_vram_mb"],
        "harness_peak_vram_mb": harness["peak_vram_mb"],
        "raw_average_tokens": raw["average_tokens"],
        "harness_average_tokens": harness["average_tokens"],
        "raw_estimated_cost": raw["estimated_cost"],
        "harness_estimated_cost": harness["estimated_cost"],
    }


def _rollup_comparison_row(
    target: str,
    provider: str,
    model_id: str,
    raw: dict[str, Any],
    harness: dict[str, Any],
    rows: list[dict[str, Any]],
) -> dict[str, Any]:
    raw_score = raw.get("score")
    harness_score = harness.get("score")
    delta = (
        float(harness_score) - float(raw_score)
        if raw_score is not None and harness_score is not None
        else None
    )
    relative_lift = (
        delta / float(raw_score)
        if delta is not None and raw_score is not None and float(raw_score) > 0
        else None
    )
    paired_deltas = _paired_score_deltas_by_target(
        rows,
        target=target,
        provider=provider,
        model_id=model_id,
        raw_mode=str(raw["mode"]),
        harness_mode=str(harness["mode"]),
    )
    delta_ci = _bootstrap_mean_interval(paired_deltas)
    return {
        "target": target,
        "model_provider": provider if provider != "unknown" else None,
        "model_id": model_id if model_id != "unknown" else None,
        "harness_mode": harness["mode"],
        "raw_score": raw_score,
        "harness_score": harness_score,
        "delta": delta,
        "paired_n": len(paired_deltas),
        "delta_ci": [delta_ci[0], delta_ci[1]],
        "delta_ci_method": "paired_bootstrap_mean" if paired_deltas else None,
        "relative_lift": relative_lift,
        "raw_n": raw["n"],
        "harness_n": harness["n"],
        "raw_valid_n": raw["valid_n"],
        "harness_valid_n": harness["valid_n"],
        "raw_invalid_rate": raw["invalid_rate"],
        "harness_invalid_rate": harness["invalid_rate"],
        "raw_error_rate": raw["error_rate"],
        "harness_error_rate": harness["error_rate"],
        "raw_skipped_rate": raw.get("skipped_rate", 0.0),
        "harness_skipped_rate": harness.get("skipped_rate", 0.0),
        "raw_parse_failure_rate": raw["parse_failure_rate"],
        "harness_parse_failure_rate": harness["parse_failure_rate"],
        "harness_scoring_disagreement_rate": harness.get("scoring_disagreement_rate", 0.0),
        "raw_ci": [raw["ci_low"], raw["ci_high"]],
        "harness_ci": [harness["ci_low"], harness["ci_high"]],
        "raw_median_latency_ms": raw["median_latency_ms"],
        "harness_median_latency_ms": harness["median_latency_ms"],
        "raw_p95_latency_ms": raw["p95_latency_ms"],
        "harness_p95_latency_ms": harness["p95_latency_ms"],
        "raw_total_model_calls": raw["total_model_calls"],
        "harness_total_model_calls": harness["total_model_calls"],
        "raw_peak_vram_mb": raw["peak_vram_mb"],
        "harness_peak_vram_mb": harness["peak_vram_mb"],
        "raw_average_tokens": raw["average_tokens"],
        "harness_average_tokens": harness["average_tokens"],
        "raw_estimated_cost": raw["estimated_cost"],
        "harness_estimated_cost": harness["estimated_cost"],
        "suite_count": harness.get("suite_count"),
        "item_count": harness.get("item_count"),
    }


def _paired_score_deltas(
    rows: list[dict[str, Any]],
    *,
    suite_id: str,
    provider: str,
    model_id: str,
    raw_mode: str,
    harness_mode: str,
) -> list[float]:
    raw_scores = _score_by_item(
        rows,
        suite_id=suite_id,
        provider=provider,
        model_id=model_id,
        mode=raw_mode,
    )
    harness_scores = _score_by_item(
        rows,
        suite_id=suite_id,
        provider=provider,
        model_id=model_id,
        mode=harness_mode,
    )
    return [
        harness_scores[item_id] - raw_scores[item_id]
        for item_id in sorted(set(raw_scores) & set(harness_scores))
    ]


def _paired_score_deltas_by_target(
    rows: list[dict[str, Any]],
    *,
    target: str,
    provider: str,
    model_id: str,
    raw_mode: str,
    harness_mode: str,
) -> list[float]:
    raw_scores = _score_by_target_item(
        rows,
        target=target,
        provider=provider,
        model_id=model_id,
        mode=raw_mode,
    )
    harness_scores = _score_by_target_item(
        rows,
        target=target,
        provider=provider,
        model_id=model_id,
        mode=harness_mode,
    )
    return [
        harness_scores[item_id] - raw_scores[item_id]
        for item_id in sorted(set(raw_scores) & set(harness_scores))
    ]


def _score_by_item(
    rows: list[dict[str, Any]],
    *,
    suite_id: str,
    provider: str,
    model_id: str,
    mode: str,
) -> dict[str, float]:
    scores: dict[str, list[float]] = {}
    for row in rows:
        if str(row.get("suite_id")) != suite_id:
            continue
        if str(row.get("model_provider") or "unknown") != provider:
            continue
        if str(row.get("model_id") or "unknown") != model_id:
            continue
        if str(row.get("mode")) != mode:
            continue
        score = _effective_score(row)
        if score is None:
            continue
        scores.setdefault(str(row.get("item_id")), []).append(score)
    return {
        item_id: sum(values) / len(values)
        for item_id, values in scores.items()
        if values
    }


def _score_by_target_item(
    rows: list[dict[str, Any]],
    *,
    target: str,
    provider: str,
    model_id: str,
    mode: str,
) -> dict[str, float]:
    scores: dict[str, list[float]] = {}
    for row in rows:
        if str(row.get("target")) != target:
            continue
        if str(row.get("model_provider") or "unknown") != provider:
            continue
        if str(row.get("model_id") or "unknown") != model_id:
            continue
        if str(row.get("mode")) != mode:
            continue
        score = _effective_score(row)
        if score is None:
            continue
        scores.setdefault(str(row.get("item_id")), []).append(score)
    return {
        item_id: sum(values) / len(values)
        for item_id, values in scores.items()
        if values
    }


def _is_harness_mode(mode: str) -> bool:
    return mode == "same_prompt_direct" or mode.startswith("harness")


def _percentile(values: list[float | int], fraction: float) -> float | int | None:
    if not values:
        return None
    ordered = sorted(values)
    index = max(0, math.ceil(fraction * len(ordered)) - 1)
    return ordered[index]


def _effective_score(row: dict[str, Any]) -> float | None:
    if row.get("is_skipped"):
        return None
    if row.get("score") is not None:
        return float(row["score"])
    return 0.0


def _harness_mode_sort_key(mode: str) -> tuple[int, str]:
    return (HARNESS_MODE_ORDER.get(mode, 99), mode)


def _ablation_coverage_rows(
    summaries: list[dict[str, Any]],
    comparisons: list[dict[str, Any]],
    rows: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    comparison_by_key = {
        (
            str(row.get("suite_id")),
            str(row.get("model_provider") or "unknown"),
            str(row.get("model_id") or "unknown"),
            str(row.get("harness_mode")),
        ): row
        for row in comparisons
    }
    result_rows = []
    for summary in summaries:
        mode = str(summary.get("mode") or "")
        if not _is_harness_mode(mode):
            continue
        provider = str(summary.get("model_provider") or "unknown")
        model_id = str(summary.get("model_id") or "unknown")
        key = (str(summary["suite_id"]), provider, model_id, mode)
        comparison = comparison_by_key.get(key)
        skipped_n = int(summary.get("skipped_n") or 0)
        scored_n = int(summary.get("scored_n") or 0)
        n = int(summary.get("n") or 0)
        result_rows.append(
            {
                "suite_id": summary["suite_id"],
                "model_provider": None if provider == "unknown" else provider,
                "model_id": None if model_id == "unknown" else model_id,
                "harness_mode": mode,
                "status": _ablation_status(n, scored_n, skipped_n),
                "comparison_status": _ablation_comparison_status(comparison),
                "n": n,
                "scored_n": scored_n,
                "valid_n": int(summary.get("valid_n") or 0),
                "skipped_n": skipped_n,
                "paired_n": int(comparison.get("paired_n") or 0) if comparison else 0,
                "delta": comparison.get("delta") if comparison else None,
                "skip_reason": _dominant_skip_reason(rows, key),
            }
        )
    return sorted(
        result_rows,
        key=lambda row: (
            str(row["suite_id"]),
            str(row.get("model_provider") or "unknown"),
            str(row.get("model_id") or "unknown"),
            _harness_mode_sort_key(str(row["harness_mode"])),
        ),
    )


def _ablation_status(n: int, scored_n: int, skipped_n: int) -> str:
    if n <= 0:
        return "missing"
    if skipped_n == n:
        return "skipped"
    if scored_n == n:
        return "scored"
    if scored_n > 0:
        return "partial"
    return "unscored"


def _ablation_comparison_status(comparison: dict[str, Any] | None) -> str:
    if comparison is None:
        return "no_raw_match"
    if comparison.get("delta") is None:
        return "no_delta"
    if int(comparison.get("paired_n") or 0) <= 0:
        return "no_paired_scores"
    return "paired"


def _lift_attribution_rows(comparisons: list[dict[str, Any]]) -> list[dict[str, Any]]:
    full_by_key = {
        _comparison_key(row): row
        for row in comparisons
        if row.get("harness_mode") == "harness_full"
    }
    ablations_by_key: dict[tuple[str, str, str], list[dict[str, Any]]] = {}
    for row in comparisons:
        if row.get("harness_mode") == "harness_full":
            continue
        ablations_by_key.setdefault(_comparison_key(row), []).append(row)

    attribution = []
    for key, full in sorted(full_by_key.items(), key=lambda item: item[0]):
        ablations = sorted(
            ablations_by_key.get(key, []),
            key=lambda row: _harness_mode_sort_key(str(row.get("harness_mode") or "")),
        )
        no_tools = next((row for row in ablations if row.get("harness_mode") == "harness_no_tools"), None)
        best_ablation = no_tools or (ablations[0] if ablations else None)
        full_score = _float_or_none(full.get("harness_score"))
        ablation_score = _float_or_none(best_ablation.get("harness_score")) if best_ablation else None
        tool_increment = (
            None
            if full_score is None or ablation_score is None
            else round(full_score - ablation_score, 6)
        )
        full_delta = _float_or_none(full.get("delta"))
        ablation_delta = _float_or_none(best_ablation.get("delta")) if best_ablation else None
        lift_explained_by_ablation = (
            None
            if full_delta is None or not full_delta or ablation_delta is None
            else round(ablation_delta / full_delta, 3)
        )
        ceiling = bool(full_score is not None and full_score >= 0.999)
        attribution.append(
            {
                "suite_id": full.get("suite_id"),
                "model_provider": full.get("model_provider"),
                "model_id": full.get("model_id"),
                "comparison_mode": best_ablation.get("harness_mode") if best_ablation else None,
                "raw_score": full.get("raw_score"),
                "full_harness_score": full_score,
                "ablation_score": ablation_score,
                "full_delta": full_delta,
                "ablation_delta": ablation_delta,
                "tool_or_component_increment": tool_increment,
                "lift_explained_by_ablation": lift_explained_by_ablation,
                "ceiling": ceiling,
                "interpretation": _lift_interpretation(
                    full_score=full_score,
                    ablation_score=ablation_score,
                    tool_increment=tool_increment,
                    ceiling=ceiling,
                    mode=str(best_ablation.get("harness_mode") or "") if best_ablation else None,
                ),
            }
        )
    return attribution


def _comparison_key(row: dict[str, Any]) -> tuple[str, str, str]:
    return (
        str(row.get("suite_id") or ""),
        str(row.get("model_provider") or "unknown"),
        str(row.get("model_id") or "unknown"),
    )


def _float_or_none(value: Any) -> float | None:
    if value is None:
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _lift_interpretation(
    *,
    full_score: float | None,
    ablation_score: float | None,
    tool_increment: float | None,
    ceiling: bool,
    mode: str | None,
) -> str:
    if ablation_score is None or tool_increment is None:
        return "No paired ablation scored for this suite."
    if abs(tool_increment) <= 0.025:
        base = (
            f"Full harness and {mode or 'the ablation'} are effectively tied; "
            "the measured lift is not attributable to that component."
        )
    elif tool_increment > 0:
        base = (
            f"Full harness adds {tool_increment:+.3f} over {mode or 'the ablation'}; "
            "this component appears to contribute measurable lift."
        )
    else:
        base = (
            f"Full harness trails {mode or 'the ablation'} by {tool_increment:+.3f}; "
            "inspect for component overhead or scoring noise."
        )
    if ceiling and full_score is not None:
        return base + " The full score is at ceiling, so use a harder holdout before claiming more improvement."
    return base


def _dominant_skip_reason(rows: list[dict[str, Any]], key: tuple[str, str, str, str]) -> str | None:
    suite_id, provider, model_id, mode = key
    reasons: dict[str, int] = {}
    for row in rows:
        if str(row.get("suite_id")) != suite_id:
            continue
        if str(row.get("model_provider") or "unknown") != provider:
            continue
        if str(row.get("model_id") or "unknown") != model_id:
            continue
        if str(row.get("mode")) != mode:
            continue
        reason = row.get("skip_reason")
        if reason:
            reasons[str(reason)] = reasons.get(str(reason), 0) + 1
    if not reasons:
        return None
    return sorted(reasons.items(), key=lambda item: (-item[1], item[0]))[0][0]


def _red_flags(rows: list[dict[str, Any]], summaries: list[dict[str, Any]]) -> list[dict[str, Any]]:
    flags: list[dict[str, Any]] = []
    for row in summaries:
        prefix = {
            "suite_id": row["suite_id"],
            "mode": row["mode"],
            "model_provider": row.get("model_provider"),
            "model_id": row.get("model_id"),
        }
        if row["n"] < 20:
            flags.append({**prefix, "severity": "warn", "message": "N < 20; treat as pilot evidence."})
        if row["mode"] in {"raw", "raw_reference"} and row.get("score") == 0:
            flags.append({**prefix, "severity": "warn", "message": "Raw score is exactly 0.000; inspect wrong vs invalid vs error rows."})
        if str(row["mode"]).startswith("harness") and row.get("score") == 1:
            flags.append({**prefix, "severity": "warn", "message": "Harness score is exactly 1.000; possible ceiling or too-easy suite."})
        if row["invalid_rate"] > 0.05:
            flags.append({**prefix, "severity": "warn", "message": f"Invalid output rate is {_pct(row['invalid_rate'])}."})
        if row["error_rate"] > 0:
            flags.append({**prefix, "severity": "error", "message": f"Runtime error rate is {_pct(row['error_rate'])}."})
        if row.get("skipped_rate", 0.0) > 0:
            flags.append({**prefix, "severity": "warn", "message": f"Skipped/missing rate is {_pct(row['skipped_rate'])}."})
        if row["parse_failure_rate"] > 0.05:
            flags.append({**prefix, "severity": "warn", "message": f"Parse failure rate is {_pct(row['parse_failure_rate'])}."})
        if str(row["mode"]).startswith("harness") and row.get("scoring_disagreement_rate", 0.0) > 0:
            flags.append({**prefix, "severity": "warn", "message": f"Sir judge/deterministic scorer disagreement is {_pct(row['scoring_disagreement_rate'])}."})
        if row["median_latency_ms"] is None:
            flags.append({**prefix, "severity": "warn", "message": "Latency is missing."})
        if row["average_tokens"] is None:
            flags.append({**prefix, "severity": "info", "message": "Token usage is missing."})
        if row["estimated_cost"] is None:
            flags.append({**prefix, "severity": "info", "message": "Estimated cost is missing."})
        if row["model_id"] is None:
            flags.append({**prefix, "severity": "warn", "message": "Provider/model ID is missing."})
        if _looks_public(row["suite_id"]) and row.get("data_kind") not in {"real_benchmark", "real_benchmark_harness_sample", "proxy_or_partial_reference"}:
            flags.append({**prefix, "severity": "warn", "message": "Suite name resembles a public benchmark but is not marked as real benchmark data."})

    for row in rows:
        if not row.get("scorer_version"):
            flags.append(
                {
                    "suite_id": row["suite_id"],
                    "mode": row["mode"],
                    "model_provider": row.get("model_provider"),
                    "model_id": row.get("model_id"),
                    "item_id": row["item_id"],
                    "severity": "warn",
                    "message": "Scorer version is missing.",
                }
            )

    flags.extend(_prompt_parity_flags(rows))
    return flags


def _prompt_parity_flags(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    by_item: dict[tuple[str, str, str, str], list[dict[str, Any]]] = {}
    for row in rows:
        by_item.setdefault(
            (
                str(row["suite_id"]),
                str(row["item_id"]),
                str(row.get("model_provider") or "unknown"),
                str(row.get("model_id") or "unknown"),
            ),
            [],
        ).append(row)
    flags = []
    for (suite_id, item_id, provider, model_id), group in by_item.items():
        prompts = {row["mode"]: _normalize_prompt(row.get("prompt")) for row in group if row.get("prompt")}
        raw_prompt = prompts.get("raw") or prompts.get("raw_reference")
        if raw_prompt is None:
            continue
        for mode, prompt in sorted(prompts.items()):
            if not _is_harness_mode(mode):
                continue
            if raw_prompt == prompt:
                continue
            flags.append(
                {
                    "suite_id": suite_id,
                    "item_id": item_id,
                    "mode": mode,
                    "model_provider": provider if provider != "unknown" else None,
                    "model_id": model_id if model_id != "unknown" else None,
                    "severity": "warn",
                    "message": "Raw and harness prompts differ for the same item.",
                }
            )
    return flags


def _claim_safety(
    rows: list[dict[str, Any]],
    summaries: list[dict[str, Any]],
    comparisons: list[dict[str, Any]],
    red_flags: list[dict[str, Any]],
    ablation_coverage: list[dict[str, Any]],
    lift_attribution: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    data_kinds = sorted({str(row.get("data_kind") or "unknown") for row in rows})
    prompt_flag_count = sum(1 for flag in red_flags if "prompts differ" in str(flag.get("message", "")))
    small_n_groups = sum(1 for row in summaries if row.get("n", 0) < 20)
    missing_identity_count = sum(1 for row in summaries if not row.get("model_id"))
    missing_scorer_count = sum(1 for flag in red_flags if "Scorer version is missing" in str(flag.get("message", "")))
    invalid_count = sum(1 for row in rows if not row.get("is_valid") and not row.get("runtime_error") and not row.get("is_skipped"))
    runtime_error_count = sum(1 for row in rows if row.get("runtime_error"))
    skipped_count = sum(1 for row in rows if row.get("is_skipped"))
    failure_count = len(_failure_rows(rows))
    suite_count = len({str(row.get("suite_id")) for row in rows})
    proxy_like = any(kind != "real_benchmark" for kind in data_kinds)
    scored_ablation_modes = sorted(
        {
            str(row["harness_mode"])
            for row in ablation_coverage
            if row.get("status") in {"scored", "partial"} and row.get("paired_n", 0) > 0
        },
        key=_harness_mode_sort_key,
    )
    skipped_ablation_rows = sum(1 for row in ablation_coverage if row.get("status") == "skipped")
    paired_ablation_rows = sum(1 for row in ablation_coverage if row.get("comparison_status") == "paired")
    tied_attribution_rows = [
        row for row in lift_attribution
        if _float_or_none(row.get("tool_or_component_increment")) is not None
        and abs(float(row.get("tool_or_component_increment") or 0.0)) <= 0.025
    ]
    ceiling_attribution_rows = [row for row in lift_attribution if row.get("ceiling")]

    return [
        {
            "id": "benchmark_scope",
            "status": "warn" if proxy_like else "pass",
            "message": (
                "Do not present proxy, partial-reference, or harness-sample rows as official leaderboard scores."
                if proxy_like
                else "All rows are marked as real benchmark data."
            ),
            "evidence": f"Data kinds: {', '.join(data_kinds) if data_kinds else 'none'}.",
        },
        {
            "id": "sample_size",
            "status": "warn" if small_n_groups else "pass",
            "message": "Rows with N < 20 are pilot evidence, even when the score is high.",
            "evidence": f"{len(rows)} item result(s) across {suite_count} suite(s); {small_n_groups} summary group(s) have N < 20.",
        },
        {
            "id": "raw_harness_parity",
            "status": "warn" if prompt_flag_count else "pass",
            "message": "Raw and harness rows are checked for prompt parity when suite, item, provider, and model match.",
            "evidence": f"{prompt_flag_count} prompt parity warning(s); {len(comparisons)} provider/model-matched comparison row(s).",
        },
        {
            "id": "ablation_coverage",
            "status": "pass" if len(scored_ablation_modes) >= 2 else ("warn" if ablation_coverage else "info"),
            "message": "Ablation modes should produce paired scored evidence before they are used to explain where harness lift comes from.",
            "evidence": (
                f"paired_ablation_rows={paired_ablation_rows}, "
                f"scored_modes={', '.join(scored_ablation_modes) if scored_ablation_modes else 'none'}, "
                f"skipped_mode_groups={skipped_ablation_rows}."
            ),
        },
        {
            "id": "lift_attribution",
            "status": "warn" if tied_attribution_rows or ceiling_attribution_rows else ("pass" if lift_attribution else "info"),
            "message": (
                "Full-harness lift should be attributed only when ablations separate component effects."
                if lift_attribution
                else "No paired lift-attribution rows were generated."
            ),
            "evidence": (
                f"tied_full_vs_ablation={len(tied_attribution_rows)}, "
                f"ceiling_rows={len(ceiling_attribution_rows)}, "
                f"attribution_rows={len(lift_attribution)}."
            ),
        },
        {
            "id": "error_separation",
            "status": "pass",
            "message": "Wrong answers, invalid outputs, skipped/missing rows, and runtime errors are reported separately.",
            "evidence": f"invalid={invalid_count}, skipped={skipped_count}, runtime_errors={runtime_error_count}.",
        },
        {
            "id": "provider_auth",
            "status": "pass",
            "message": "Provider access is opt-in; missing provider configuration is represented as skipped rows instead of interactive auth setup.",
            "evidence": f"{skipped_count} skipped/missing provider row(s).",
        },
        {
            "id": "artifact_identity",
            "status": "warn" if missing_identity_count or missing_scorer_count else "pass",
            "message": "Provider/model IDs, scorer versions, raw outputs, and run IDs should be present before making claims.",
            "evidence": f"missing_model_groups={missing_identity_count}, missing_scorer_rows={missing_scorer_count}.",
        },
        {
            "id": "prompt_tuning",
            "status": "info",
            "message": "The audit does not prove absence of benchmark-specific prompt tuning; verify config and prompt history before public claims.",
            "evidence": "Use the captured prompts, config, and run artifacts for review.",
        },
        {
            "id": "failure_visibility",
            "status": "pass",
            "message": "Failures and diagnostic rows are emitted in failures.md and the HTML failure browser.",
            "evidence": f"{failure_count} diagnostic row(s) selected for inspection.",
        },
    ]


def _render_report(summary: dict[str, Any]) -> str:
    lines = [
        "# Benchmark Audit Report",
        "",
        "## Claim Safety",
        "",
        *_render_claim_safety(summary.get("claim_safety") or []),
        "",
        "## Overall Same-Item Rollups",
        "",
        "| Target | Provider | Model | Harness mode | Harness score | Raw score | Delta | Delta CI | Paired N | N raw/harness | Valid raw/harness | Invalid raw/harness | Error raw/harness | Skipped raw/harness | Suite count | Item count |",
        "|---|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    if summary.get("rollup_comparisons"):
        for row in summary["rollup_comparisons"]:
            lines.append(
                "| "
                + " | ".join(
                    [
                        _md(row["target"]),
                        _md(str(row.get("model_provider") or "unknown")),
                        _md(str(row.get("model_id") or "unknown")),
                        _md(str(row.get("harness_mode") or "harness_full")),
                        _fmt(row["harness_score"]),
                        _fmt(row["raw_score"]),
                        _signed(row["delta"]),
                        _ci(row.get("delta_ci") or []),
                        str(row.get("paired_n", 0)),
                        f"{row['raw_n']}/{row['harness_n']}",
                        f"{row['raw_valid_n']}/{row['harness_valid_n']}",
                        f"{_pct(row['raw_invalid_rate'])}/{_pct(row['harness_invalid_rate'])}",
                        f"{_pct(row['raw_error_rate'])}/{_pct(row['harness_error_rate'])}",
                        f"{_pct(row.get('raw_skipped_rate'))}/{_pct(row.get('harness_skipped_rate'))}",
                        str(row.get("suite_count") or "n/a"),
                        str(row.get("item_count") or "n/a"),
                    ]
                )
                + " |"
            )
    else:
        lines.append("| n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | 0 | n/a | n/a | n/a | n/a | n/a | n/a | n/a |")

    lines.extend(
        [
            "",
        "## Harness vs Raw Comparison",
        "",
        "| Suite | Provider | Model | Harness mode | Harness score | Raw score | Delta | Delta CI | Paired N | Relative lift | N raw/harness | Valid raw/harness | Invalid raw/harness | Error raw/harness | Skipped raw/harness | Parse raw/harness | Judge disagreement | CI raw | CI harness | P50 latency raw/harness | P95 latency raw/harness | Calls raw/harness | Peak VRAM raw/harness | Avg tokens raw/harness | Est. cost raw/harness |",
        "|---|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
        ]
    )
    if summary["comparisons"]:
        for row in summary["comparisons"]:
            lines.append(
                "| "
                + " | ".join(
                    [
                        _md(row["suite_id"]),
                        _md(str(row.get("model_provider") or "unknown")),
                        _md(str(row.get("model_id") or "unknown")),
                        _md(str(row.get("harness_mode") or "harness_full")),
                        _fmt(row["harness_score"]),
                        _fmt(row["raw_score"]),
                        _signed(row["delta"]),
                        _ci(row.get("delta_ci") or []),
                        str(row.get("paired_n", 0)),
                        _pct_or_na(row["relative_lift"]),
                        f"{row['raw_n']}/{row['harness_n']}",
                        f"{row['raw_valid_n']}/{row['harness_valid_n']}",
                        f"{_pct(row['raw_invalid_rate'])}/{_pct(row['harness_invalid_rate'])}",
                        f"{_pct(row['raw_error_rate'])}/{_pct(row['harness_error_rate'])}",
                        f"{_pct(row.get('raw_skipped_rate'))}/{_pct(row.get('harness_skipped_rate'))}",
                        f"{_pct(row['raw_parse_failure_rate'])}/{_pct(row['harness_parse_failure_rate'])}",
                        _pct(row.get("harness_scoring_disagreement_rate")),
                        _ci(row["raw_ci"]),
                        _ci(row["harness_ci"]),
                        f"{_ms(row['raw_median_latency_ms'])}/{_ms(row['harness_median_latency_ms'])}",
                        f"{_ms(row['raw_p95_latency_ms'])}/{_ms(row['harness_p95_latency_ms'])}",
                        f"{_num(row['raw_total_model_calls'])}/{_num(row['harness_total_model_calls'])}",
                        f"{_num(row['raw_peak_vram_mb'])}/{_num(row['harness_peak_vram_mb'])}",
                        f"{_num(row['raw_average_tokens'])}/{_num(row['harness_average_tokens'])}",
                        f"{_cost(row['raw_estimated_cost'])}/{_cost(row['harness_estimated_cost'])}",
                    ]
                )
                + " |"
            )
    else:
        lines.append("| n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a |")

    lines.extend(
        [
            "",
            "## Ablation Coverage",
            "",
            "| Suite | Provider | Model | Harness mode | Status | Comparison | N | Scored N | Valid N | Skipped N | Paired N | Delta | Skip reason |",
            "|---|---|---|---|---|---|---:|---:|---:|---:|---:|---:|---|",
        ]
    )
    if summary.get("ablation_coverage"):
        for row in summary["ablation_coverage"]:
            lines.append(
                "| "
                + " | ".join(
                    [
                        _md(row["suite_id"]),
                        _md(str(row.get("model_provider") or "unknown")),
                        _md(str(row.get("model_id") or "unknown")),
                        _md(str(row.get("harness_mode") or "harness_full")),
                        _md(str(row.get("status") or "unknown")),
                        _md(str(row.get("comparison_status") or "unknown")),
                        str(row.get("n", 0)),
                        str(row.get("scored_n", 0)),
                        str(row.get("valid_n", 0)),
                        str(row.get("skipped_n", 0)),
                        str(row.get("paired_n", 0)),
                        _signed(row.get("delta")),
                        _md(str(row.get("skip_reason") or "n/a")),
                    ]
                )
                + " |"
            )
    else:
        lines.append("| n/a | n/a | n/a | n/a | n/a | n/a | 0 | 0 | 0 | 0 | 0 | n/a | n/a |")

    lines.extend(
        [
            "",
            "## Per-Mode Diagnostics",
            "",
            "| Suite | Provider | Model | Mode | Score | N | Valid N | Invalid % | Error % | Skipped % | Parse failure % | Judge disagreement | CI | P50 latency | P95 latency | Calls | Peak VRAM MB | Avg tokens | Est. cost | Retries | Data kind |",
            "|---|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|",
        ]
    )
    for row in summary["summary"]:
        lines.append(
            "| "
            + " | ".join(
                [
                    _md(row["suite_id"]),
                    _md(str(row.get("model_provider") or "unknown")),
                    _md(str(row.get("model_id") or "unknown")),
                    _md(row["mode"]),
                    _fmt(row["score"]),
                    str(row["n"]),
                    str(row["valid_n"]),
                    _pct(row["invalid_rate"]),
                    _pct(row["error_rate"]),
                    _pct(row.get("skipped_rate")),
                    _pct(row["parse_failure_rate"]),
                    _pct(row.get("scoring_disagreement_rate")),
                    _ci([row["ci_low"], row["ci_high"]]),
                    _ms(row["median_latency_ms"]),
                    _ms(row["p95_latency_ms"]),
                    _num(row["total_model_calls"]),
                    _num(row["peak_vram_mb"]),
                    _num(row["average_tokens"]),
                    _cost(row["estimated_cost"]),
                    str(row["retry_count"]),
                    _md(str(row.get("data_kind") or "unknown")),
                ]
            )
            + " |"
        )

    lines.extend(["", "## Red Flags", ""])
    if summary["red_flags"]:
        for flag in summary["red_flags"][:50]:
            lines.append(_render_flag_line(flag))
    else:
        lines.append("- No red flags.")
    lines.append("")
    return "\n".join(lines)


def _render_claim_safety(rows: list[dict[str, Any]]) -> list[str]:
    if not rows:
        return ["- No claim-safety rows were generated."]
    return [
        f"- **{_md(str(row.get('status') or 'info'))}** `{_md(str(row.get('id') or 'claim'))}`: "
        f"{_md(str(row.get('message') or ''))} Evidence: {_md(str(row.get('evidence') or 'n/a'))}"
        for row in rows
    ]


def _render_failures(rows: list[dict[str, Any]]) -> str:
    failures = [
        row
        for row in rows
        if row.get("runtime_error")
        or row.get("is_skipped")
        or not row.get("is_valid")
        or row.get("score") == 0
        or not row.get("is_correct")
    ]
    lines = ["# Failure And Diagnostic Examples", ""]
    if not failures:
        lines.append("No failures found.")
        return "\n".join(lines) + "\n"
    for row in failures[:80]:
        lines.extend(
            [
                f"## {row['suite_id']} / {row['item_id']} / {row['mode']}",
                "",
                f"- Score: {_fmt(row.get('score'))}",
                f"- Valid: {row.get('is_valid')}",
                f"- Skipped: {row.get('is_skipped')}",
                f"- Skip reason: {_md(str(row.get('skip_reason') or 'n/a'))}",
                f"- Sir judge: {_sir_judge_line(row)}",
                f"- Judge disagreement: {bool(row.get('scoring_disagreement'))}",
                f"- Expected: {_md(str(row.get('expected_answer') or 'n/a'))}",
                f"- Parsed: {_md(str(row.get('parsed_answer') or 'n/a'))}",
                f"- Parse error: {_md(str(row.get('parse_error') or 'n/a'))}",
                f"- Runtime error: {_md(str(row.get('runtime_error') or 'n/a'))}",
                f"- Problems: {_md('; '.join(row.get('problems') or []) or 'n/a')}",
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


def _render_extreme_scores(rows: list[dict[str, Any]]) -> str:
    sections = [
        (
            "Raw score = 0.000",
            ["raw_score=0"],
            "Valid raw answers that scored zero. Invalid, skipped, and runtime-error rows are reported separately.",
        ),
        (
            "Harness score = 1.000",
            ["harness_score=1"],
            "Harness rows that saturated the scorer. These are useful wins, but also possible ceiling signals.",
        ),
        (
            "Invalid outputs",
            ["invalid_output"],
            "Rows where the model output failed the expected format or validity contract and was not scored as an ordinary wrong answer.",
        ),
        (
            "Parse failures",
            ["parse_error"],
            "Rows where answer extraction failed. These must stay separate from valid wrong answers.",
        ),
        (
            "Runtime errors",
            ["runtime_error"],
            "Provider or runner failures. These are excluded from correctness unless explicitly configured otherwise.",
        ),
        (
            "Skipped or missing provider rows",
            ["skipped"],
            "Rows skipped because a provider, dataset, key, or local service was unavailable.",
        ),
        (
            "Sir judge disagreements",
            ["scoring_disagreement"],
            "Harness rows where Sir Thaddeus judge metadata disagrees with the deterministic benchmark scorer.",
        ),
    ]
    lines = [
        "# Extreme Score Inspection",
        "",
        "Automatically generated from `results.jsonl` so raw-zero, saturated, invalid, error, skipped, and judge-disagreement rows can be inspected without rerunning a separate command.",
        "",
    ]
    for title, where, description in sections:
        selected = inspect_result_rows(rows, where=where, limit=80)
        lines.extend(
            [
                f"## {title}",
                "",
                description,
                "",
                f"Matched rows: {len(selected)}",
                "",
            ]
        )
        lines.append(render_inspection(selected, title=None).rstrip())
        lines.append("")
    return "\n".join(lines).rstrip() + "\n"


def _render_red_flags(flags: list[dict[str, Any]]) -> str:
    lines = ["# Red Flags", ""]
    if not flags:
        lines.append("No red flags.")
        return "\n".join(lines) + "\n"
    for flag in flags:
        lines.append(_render_flag_line(flag))
    return "\n".join(lines) + "\n"


def _render_html_report(summary: dict[str, Any], rows: list[dict[str, Any]]) -> str:
    failures = _failure_rows(rows)
    warning_count = sum(1 for flag in summary["red_flags"] if flag.get("severity") == "warn")
    error_count = sum(1 for flag in summary["red_flags"] if flag.get("severity") == "error")
    info_count = sum(1 for flag in summary["red_flags"] if flag.get("severity") == "info")
    primary_rollup = _primary_rollup(summary.get("rollup_comparisons") or [])
    comparisons = summary.get("comparisons") or []
    full_harness_comparisons = _full_harness_rows(comparisons)
    ablation_comparisons = _ablation_rows(comparisons)
    return f"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <title>Benchmark Audit Report</title>
  <style>
    :root {{
      --ink: #172033;
      --muted: #66758a;
      --line: #d9e2ec;
      --panel: #ffffff;
      --bg: #f6f8fb;
      --blue: #1766a6;
      --green: #1f7a3f;
      --orange: #ad6200;
      --red: #b42318;
      --shadow: 0 18px 45px rgba(23, 32, 51, .08);
    }}
    * {{ box-sizing: border-box; }}
    body {{
      margin: 0;
      background: var(--bg);
      color: var(--ink);
      font-family: Segoe UI, Arial, sans-serif;
      line-height: 1.45;
    }}
    main {{ max-width: 1220px; margin: 0 auto; padding: 30px 24px 56px; }}
    header {{
      border-bottom: 1px solid var(--line);
      padding: 8px 0 24px;
    }}
    .hero-grid {{
      display: grid;
      grid-template-columns: minmax(0, 1fr) 340px;
      gap: 24px;
      align-items: end;
    }}
    .eyebrow {{ color: var(--blue); font-size: 12px; font-weight: 780; text-transform: uppercase; }}
    h1 {{ margin: 0 0 10px; font-size: 42px; line-height: 1.06; max-width: 850px; }}
    h2 {{ margin: 0 0 12px; font-size: 22px; }}
    h3 {{ margin: 0; font-size: 15px; }}
    .subtle {{ color: var(--muted); margin: 0; }}
    .hero-copy .subtle {{ font-size: 17px; max-width: 860px; }}
    .verdict-card {{
      background: var(--panel);
      border: 1px solid var(--line);
      border-radius: 8px;
      padding: 18px 20px;
      box-shadow: var(--shadow);
    }}
    .verdict-label {{ color: var(--muted); font-size: 12px; font-weight: 760; text-transform: uppercase; }}
    .verdict-main {{
      font-size: 46px;
      line-height: 1;
      font-weight: 780;
      margin: 8px 0 13px;
      font-variant-numeric: tabular-nums;
    }}
    .verdict-main.improved {{ color: var(--green); }}
    .verdict-main.regressed {{ color: var(--red); }}
    .verdict-main.flat {{ color: var(--blue); }}
    .verdict-main.info {{ color: var(--muted); }}
    .score-split {{
      display: grid;
      grid-template-columns: 1fr 1fr;
      gap: 10px;
      border-top: 1px solid var(--line);
      padding-top: 13px;
    }}
    .score-split b {{ display: block; font-size: 23px; font-variant-numeric: tabular-nums; }}
    .score-split span {{ color: var(--muted); font-size: 12px; }}
    .finding-grid {{
      display: grid;
      grid-template-columns: repeat(4, minmax(0, 1fr));
      gap: 12px;
      margin: 18px 0 8px;
    }}
    .finding {{
      background: var(--panel);
      border: 1px solid var(--line);
      border-radius: 8px;
      padding: 14px 16px;
      min-height: 124px;
    }}
    .finding strong {{ display: block; margin-bottom: 6px; }}
    .finding .big {{ font-size: 27px; font-weight: 760; font-variant-numeric: tabular-nums; margin: 3px 0; }}
    .big.improved {{ color: var(--green); }}
    .big.regressed {{ color: var(--red); }}
    .big.flat {{ color: var(--blue); }}
    .big.info {{ color: var(--muted); }}
    .landing-note {{
      background: #fff7e6;
      border-left: 4px solid var(--orange);
      color: #5f3f00;
      padding: 12px 14px;
      margin-top: 16px;
    }}
    .mini-chart {{
      display: grid;
      gap: 10px;
      margin-top: 12px;
    }}
    .suite-row {{
      display: grid;
      grid-template-columns: 230px minmax(0, 1fr) 86px;
      gap: 12px;
      align-items: center;
      background: var(--panel);
      border: 1px solid var(--line);
      border-radius: 8px;
      padding: 11px 13px;
    }}
    .suite-title {{ font-weight: 720; overflow-wrap: anywhere; }}
    .suite-mode {{ color: var(--muted); font-size: 12px; margin-top: 2px; }}
    .bars {{ display: grid; gap: 5px; }}
    .bar-track {{ height: 9px; background: #edf2f7; border-radius: 2px; overflow: hidden; }}
    .bar-fill {{ height: 100%; border-radius: 2px; }}
    .bar-fill.raw {{ background: var(--orange); }}
    .bar-fill.harness {{ background: var(--blue); }}
    .bar-labels {{ display: flex; justify-content: space-between; color: var(--muted); font-size: 12px; }}
    .delta-cell {{ font-weight: 760; font-variant-numeric: tabular-nums; text-align: right; }}
    .delta-cell.improved {{ color: var(--green); }}
    .delta-cell.regressed {{ color: var(--red); }}
    .delta-cell.flat {{ color: var(--blue); }}
    .attribution-grid {{
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(280px, 1fr));
      gap: 12px;
      margin-top: 12px;
    }}
    .attribution-card {{
      background: var(--panel);
      border: 1px solid var(--line);
      border-radius: 8px;
      padding: 14px 16px;
    }}
    .attribution-top {{
      display: flex;
      align-items: flex-start;
      justify-content: space-between;
      gap: 12px;
      margin-bottom: 10px;
    }}
    .attribution-metrics {{
      display: grid;
      grid-template-columns: repeat(3, minmax(0, 1fr));
      gap: 8px;
      margin-bottom: 10px;
    }}
    .attribution-metrics span {{
      display: block;
      color: var(--muted);
      font-size: 11px;
      font-weight: 700;
      text-transform: uppercase;
    }}
    .attribution-metrics b {{
      display: block;
      font-size: 18px;
      font-variant-numeric: tabular-nums;
    }}
    .kpi-grid {{
      display: grid;
      grid-template-columns: repeat(4, minmax(0, 1fr));
      gap: 12px;
      margin: 18px 0 8px;
    }}
    .kpi {{
      background: var(--panel);
      border: 1px solid var(--line);
      border-radius: 8px;
      padding: 14px 16px;
    }}
    .label {{ color: var(--muted); font-size: 12px; font-weight: 700; text-transform: uppercase; }}
    .value {{ font-size: 28px; font-weight: 760; margin-top: 4px; }}
    .section {{ border-top: 1px solid var(--line); margin-top: 24px; padding-top: 24px; }}
    .section.compact {{ margin-top: 18px; }}
    .section-head {{
      display: flex;
      align-items: flex-start;
      justify-content: space-between;
      gap: 16px;
      margin-bottom: 12px;
    }}
    .audit-panel {{
      margin-top: 24px;
      background: var(--panel);
      border: 1px solid var(--line);
      border-radius: 8px;
      padding: 0 18px 18px;
    }}
    .audit-panel > summary {{
      cursor: pointer;
      font-weight: 760;
      padding: 16px 0;
    }}
    .audit-panel .section:first-of-type {{
      margin-top: 0;
    }}
    .audit-panel .section {{
      padding-top: 18px;
      margin-top: 18px;
    }}
    table {{
      width: 100%;
      border-collapse: collapse;
      background: var(--panel);
      border: 1px solid var(--line);
      font-size: 13px;
    }}
    th, td {{ border-bottom: 1px solid var(--line); padding: 9px 10px; text-align: left; vertical-align: top; }}
    th {{ background: #eaf0f6; color: #334155; font-weight: 720; }}
    tbody tr:last-child td {{ border-bottom: 0; }}
    .num {{ text-align: right; font-variant-numeric: tabular-nums; }}
    .pill {{
      display: inline-block;
      border-radius: 999px;
      padding: 2px 8px;
      font-size: 12px;
      font-weight: 700;
      background: #e8eef6;
      color: #405168;
    }}
    .pill.warn {{ background: #fff1d6; color: var(--orange); }}
    .pill.error {{ background: #ffe8e5; color: var(--red); }}
    .pill.pass {{ background: #e8f6ec; color: var(--green); }}
    .pill.scored {{ background: #e8f6ec; color: var(--green); }}
    .pill.partial {{ background: #fff1d6; color: var(--orange); }}
    .pill.skipped, .pill.unscored {{ background: #fff1d6; color: var(--orange); }}
    .pill.info {{ background: #e8eef6; color: #405168; }}
    .pill.fail {{ background: #ffe8e5; color: var(--red); }}
    .claim-grid {{
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(260px, 1fr));
      gap: 12px;
    }}
    .claim {{
      background: var(--panel);
      border: 1px solid var(--line);
      border-radius: 8px;
      padding: 12px 14px;
    }}
    .claim strong {{ display: block; margin: 8px 0 4px; }}
    .claim .evidence {{ color: var(--muted); font-size: 12px; }}
    details.failure {{
      background: var(--panel);
      border: 1px solid var(--line);
      border-radius: 8px;
      margin-bottom: 10px;
      padding: 0 14px 12px;
    }}
    details.failure summary {{
      cursor: pointer;
      padding: 13px 0;
      font-weight: 720;
    }}
    .meta {{
      display: grid;
      grid-template-columns: repeat(4, minmax(0, 1fr));
      gap: 8px;
      margin-bottom: 12px;
      color: var(--muted);
      font-size: 13px;
    }}
    pre {{
      white-space: pre-wrap;
      overflow-wrap: anywhere;
      background: #0f172a;
      color: #e5eef8;
      padding: 12px;
      border-radius: 6px;
      font-size: 12px;
    }}
    @media (max-width: 860px) {{
      main {{ padding: 20px 14px 38px; }}
      h1 {{ font-size: 30px; }}
      .hero-grid, .finding-grid, .kpi-grid, .meta {{ grid-template-columns: 1fr; }}
      .suite-row {{ grid-template-columns: 1fr; }}
      .delta-cell {{ text-align: left; }}
      table {{ font-size: 12px; }}
      th, td {{ padding: 7px; }}
    }}
  </style>
</head>
<body>
<main>
  <header>
    <div class="hero-grid">
      <div class="hero-copy">
        <div class="eyebrow">Meaningful local benchmark</div>
        <h1>{_html(_hero_headline(primary_rollup))}</h1>
        <p class="subtle">{_html(_hero_subtitle(primary_rollup, summary))}</p>
      </div>
      {_html_verdict_card(primary_rollup)}
    </div>
    {_html_finding_grid(primary_rollup, summary, rows, failures, warning_count, error_count, info_count)}
    <div class="landing-note">{_html(_landing_note(primary_rollup))}</div>
  </header>
  <section class="section">
    <div class="section-head">
      <div>
        <h2>Raw Vs Full Harness</h2>
        <p class="subtle">The headline chart compares each suite before and after the full Sir Thaddeus harness. Ablations are separated below so the main before/after story stays readable.</p>
      </div>
    </div>
    {_html_suite_delta_chart(full_harness_comparisons)}
  </section>
  <section class="section">
    <div class="section-head">
      <div>
        <h2>Claim Safety</h2>
        <p class="subtle">Generated {_html(summary.get("generated_at"))}. Proxy rows, skipped runs, invalid outputs, runtime errors, and judge disagreements are reported separately.</p>
      </div>
    </div>
    {_html_claim_safety(summary.get("claim_safety") or [])}
  </section>
  {_html_lift_attribution_section(summary.get("lift_attribution") or [])}
  {_html_ablation_chart_section(ablation_comparisons)}
  <details class="audit-panel">
    <summary>Full audit tables</summary>
    <section class="section compact">
      <h2>Overall Same-Item Rollups</h2>
      {_html_rollup_comparison_table(summary.get("rollup_comparisons") or [])}
    </section>
    <section class="section compact">
      <h2>Harness Vs Raw</h2>
      {_html_comparison_table(summary["comparisons"])}
    </section>
    <section class="section compact">
      <h2>Ablation Coverage</h2>
      {_html_ablation_coverage_table(summary.get("ablation_coverage") or [])}
    </section>
    <section class="section compact">
      <h2>Per-Mode Diagnostics</h2>
      {_html_summary_table(summary["summary"])}
    </section>
    <section class="section compact">
      <h2>Red Flags</h2>
      {_html_red_flags(summary["red_flags"])}
    </section>
  </details>
  <section class="section">
    <h2>Failure Browser</h2>
    {_html_failure_browser(failures)}
  </section>
</main>
</body>
</html>
"""


def _primary_rollup(rows: list[dict[str, Any]]) -> dict[str, Any] | None:
    if not rows:
        return None
    harness_full = [row for row in rows if row.get("harness_mode") == "harness_full"]
    candidates = harness_full or rows
    return sorted(
        candidates,
        key=lambda row: (
            -(row.get("paired_n") or 0),
            str(row.get("target") or ""),
            str(row.get("harness_mode") or ""),
        ),
    )[0]


def _hero_headline(row: dict[str, Any] | None) -> str:
    if not row:
        return "Benchmark Audit Report"
    delta = row.get("delta")
    target = str(row.get("target") or "benchmark").replace("_", " ")
    if delta is None:
        return f"{target.title()} needs a comparable raw-versus-harness rollup"
    if delta < -0.025:
        return f"{target.title()} exposes a harness regression"
    if delta > 0.025:
        return f"{target.title()} shows measurable harness lift"
    return f"{target.title()} is roughly flat against raw"


def _hero_subtitle(row: dict[str, Any] | None, summary: dict[str, Any]) -> str:
    if not row:
        return "No target-level same-item rollup is available yet, so the report stays in audit mode."
    return (
        f"Same model, same item set: raw score {_fmt(row.get('raw_score'))}, "
        f"{row.get('harness_mode') or 'harness'} score {_fmt(row.get('harness_score'))}, "
        f"delta {_signed(row.get('delta'))} over {row.get('paired_n', 0)} paired items. "
        f"The full audit keeps {len(summary.get('red_flags') or [])} red flag(s) visible."
    )


def _html_verdict_card(row: dict[str, Any] | None) -> str:
    if not row:
        return (
            '<aside class="verdict-card">'
            '<div class="verdict-label">Current verdict</div>'
            '<div class="verdict-main info">n/a</div>'
            '<p class="subtle">Run raw and harness modes on the same target to populate this card.</p>'
            "</aside>"
        )
    css = _delta_class(row.get("delta"))
    return (
        '<aside class="verdict-card">'
        '<div class="verdict-label">Same-item delta</div>'
        f'<div class="verdict-main {css}">{_signed(row.get("delta"))}</div>'
        '<div class="score-split">'
        f'<span><b>{_fmt(row.get("raw_score"))}</b>Raw model</span>'
        f'<span><b>{_fmt(row.get("harness_score"))}</b>{_html(row.get("harness_mode") or "harness")}</span>'
        "</div>"
        "</aside>"
    )


def _html_finding_grid(
    primary: dict[str, Any] | None,
    summary: dict[str, Any],
    rows: list[dict[str, Any]],
    failures: list[dict[str, Any]],
    warning_count: int,
    error_count: int,
    info_count: int,
) -> str:
    comparisons = summary.get("comparisons") or []
    full_harness = _full_harness_rows(comparisons)
    scorecard_rows = full_harness or comparisons
    worst = _worst_delta(scorecard_rows)
    best = _best_delta(scorecard_rows)
    paired = primary.get("paired_n", 0) if primary else 0
    item_count = primary.get("item_count", 0) if primary else len({row.get("item_id") for row in rows})
    return (
        '<div class="finding-grid" aria-label="Audit highlights">'
        '<article class="finding">'
        "<strong>Evidence size</strong>"
        f'<div class="big">{paired}/{item_count}</div>'
        '<div class="subtle">paired items in the target-level comparison</div>'
        "</article>"
        '<article class="finding">'
        "<strong>Weakest full-harness delta</strong>"
        f'<div class="big {_delta_class(worst.get("delta") if worst else None)}">{_signed(worst.get("delta") if worst else None)}</div>'
        f'<div class="subtle">{_html(_suite_label(worst))}</div>'
        "</article>"
        '<article class="finding">'
        "<strong>Best full-harness delta</strong>"
        f'<div class="big {_delta_class(best.get("delta") if best else None)}">{_signed(best.get("delta") if best else None)}</div>'
        f'<div class="subtle">{_html(_suite_label(best))}</div>'
        "</article>"
        '<article class="finding">'
        "<strong>Audit load</strong>"
        f'<div class="big">{error_count} errors</div>'
        f'<div class="subtle">{warning_count} warnings, {info_count} info notes, {len(failures)} diagnostic rows</div>'
        "</article>"
        "</div>"
    )


def _landing_note(row: dict[str, Any] | None) -> str:
    if not row:
        return "No public claim is supported until a same-item raw-versus-harness rollup exists."
    delta = row.get("delta")
    if delta is not None and delta < -0.025:
        return (
            "Use this page as an improvement target, not a win card: the current meaningful proxy shows the harness "
            "hurting the small model overall, especially where invalid outputs or judge/scorer disagreement appear."
        )
    return (
        "This is a proxy benchmark page. It can support local engineering decisions, but official benchmark claims "
        "still require real datasets, full sample counts, and official scorers."
    )


def _html_suite_delta_chart(rows: list[dict[str, Any]]) -> str:
    if not rows:
        return '<p class="subtle">No same-item suite comparisons are available.</p>'
    ordered = sorted(
        rows,
        key=lambda row: (
            0 if row.get("harness_mode") == "harness_full" else 1,
            row.get("delta") if row.get("delta") is not None else 999,
            str(row.get("suite_id") or ""),
        ),
    )
    body = "".join(_html_suite_delta_row(row) for row in ordered)
    return f'<div class="mini-chart">{body}</div>'


def _html_ablation_chart_section(rows: list[dict[str, Any]]) -> str:
    if not rows:
        return ""
    return (
        '<section class="section">'
        '<div class="section-head"><div>'
        "<h2>Ablation Checks</h2>"
        '<p class="subtle">These are supporting controls, not the headline before/after result. They help show whether the lift comes from tool validation, retries, planning, or another harness component.</p>'
        "</div></div>"
        f"{_html_suite_delta_chart(rows)}"
        "</section>"
    )


def _html_lift_attribution_section(rows: list[dict[str, Any]]) -> str:
    if not rows:
        return ""
    body = "".join(_html_lift_attribution_card(row) for row in rows)
    return (
        '<section class="section">'
        '<div class="section-head"><div>'
        "<h2>Lift Attribution</h2>"
        '<p class="subtle">This separates score lift from evidence about which harness component caused it. If full harness and no-tools are tied, the result is real, but it is not evidence of tool-use lift.</p>'
        "</div></div>"
        f'<div class="attribution-grid">{body}</div>'
        "</section>"
    )


def _html_lift_attribution_card(row: dict[str, Any]) -> str:
    increment = row.get("tool_or_component_increment")
    ceiling = bool(row.get("ceiling"))
    mode = row.get("comparison_mode") or "ablation"
    pill_class = "warn" if ceiling or (increment is not None and abs(float(increment)) <= 0.025) else "pass"
    pill_text = "ceiling / tied" if ceiling and increment is not None and abs(float(increment)) <= 0.025 else (
        "ceiling" if ceiling else ("tied" if increment is not None and abs(float(increment)) <= 0.025 else "separated")
    )
    return (
        '<div class="attribution-card">'
        '<div class="attribution-top">'
        "<div>"
        f'<h3>{_html(row.get("suite_id") or "unknown")}</h3>'
        f'<p class="subtle">{_html(mode)}</p>'
        "</div>"
        f'<span class="pill {pill_class}">{_html(pill_text)}</span>'
        "</div>"
        '<div class="attribution-metrics">'
        f'<div><span>Raw</span><b>{_fmt(row.get("raw_score"))}</b></div>'
        f'<div><span>Full</span><b>{_fmt(row.get("full_harness_score"))}</b></div>'
        f'<div><span>Increment</span><b>{_signed(increment)}</b></div>'
        "</div>"
        f'<p class="subtle">{_html(row.get("interpretation") or "")}</p>'
        "</div>"
    )


def _full_harness_rows(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return [row for row in rows if row.get("harness_mode") == "harness_full"]


def _ablation_rows(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return [row for row in rows if row.get("harness_mode") != "harness_full"]


def _html_suite_delta_row(row: dict[str, Any]) -> str:
    raw_score = row.get("raw_score")
    harness_score = row.get("harness_score")
    delta = row.get("delta")
    return (
        '<div class="suite-row">'
        "<div>"
        f'<div class="suite-title">{_html(row.get("suite_id") or "unknown")}</div>'
        f'<div class="suite-mode">{_html(row.get("harness_mode") or "harness")} - paired n={row.get("paired_n", 0)}</div>'
        "</div>"
        '<div class="bars">'
        f'<div class="bar-labels"><span>Raw {_fmt(raw_score)}</span><span>Harness {_fmt(harness_score)}</span></div>'
        f'{_html_bar(raw_score, "raw")}'
        f'{_html_bar(harness_score, "harness")}'
        "</div>"
        f'<div class="delta-cell {_delta_class(delta)}">{_signed(delta)}</div>'
        "</div>"
    )


def _html_bar(value: float | None, css: str) -> str:
    width = int(max(0.0, min(1.0, float(value or 0))) * 100)
    return f'<div class="bar-track"><div class="bar-fill {css}" style="width: {width}%"></div></div>'


def _worst_delta(rows: list[dict[str, Any]]) -> dict[str, Any] | None:
    scored = [row for row in rows if row.get("delta") is not None]
    return min(scored, key=lambda row: row["delta"]) if scored else None


def _best_delta(rows: list[dict[str, Any]]) -> dict[str, Any] | None:
    scored = [row for row in rows if row.get("delta") is not None]
    return max(scored, key=lambda row: row["delta"]) if scored else None


def _suite_label(row: dict[str, Any] | None) -> str:
    if not row:
        return "n/a"
    return f"{row.get('suite_id') or 'unknown'} / {row.get('harness_mode') or 'harness'}"


def _delta_class(value: float | None) -> str:
    if value is None:
        return "info"
    if value > 0.025:
        return "improved"
    if value < -0.025:
        return "regressed"
    return "flat"


def _html_claim_safety(rows: list[dict[str, Any]]) -> str:
    if not rows:
        return '<p class="subtle">No claim-safety rows were generated.</p>'
    body = "".join(
        '<article class="claim">'
        f'<span class="pill {_html(row.get("status") or "info")}">{_html(row.get("status") or "info")}</span>'
        f"<strong>{_html(row.get('id') or 'claim')}</strong>"
        f"<div>{_html(row.get('message') or '')}</div>"
        f'<div class="evidence">{_html(row.get("evidence") or "n/a")}</div>'
        "</article>"
        for row in rows
    )
    return f'<div class="claim-grid">{body}</div>'


def _html_comparison_table(rows: list[dict[str, Any]]) -> str:
    if not rows:
        return '<p class="subtle">No provider/model-matched raw and harness comparison rows.</p>'
    body = "".join(
        "<tr>"
        f"<td>{_html(row['suite_id'])}</td>"
        f"<td>{_html(row.get('model_provider') or 'unknown')}</td>"
        f"<td>{_html(row.get('model_id') or 'unknown')}</td>"
        f"<td>{_html(row.get('harness_mode') or 'harness_full')}</td>"
        f"<td class=\"num\">{_fmt(row.get('harness_score'))}</td>"
        f"<td class=\"num\">{_fmt(row.get('raw_score'))}</td>"
        f"<td class=\"num\">{_signed(row.get('delta'))}</td>"
        f"<td class=\"num\">{_ci(row.get('delta_ci') or [])}</td>"
        f"<td class=\"num\">{row.get('paired_n', 0)}</td>"
        f"<td class=\"num\">{_pct_or_na(row.get('relative_lift'))}</td>"
        f"<td class=\"num\">{row['raw_n']}/{row['harness_n']}</td>"
        f"<td class=\"num\">{_pct(row.get('raw_invalid_rate'))}/{_pct(row.get('harness_invalid_rate'))}</td>"
        f"<td class=\"num\">{_pct(row.get('raw_error_rate'))}/{_pct(row.get('harness_error_rate'))}</td>"
        f"<td class=\"num\">{_pct(row.get('raw_skipped_rate'))}/{_pct(row.get('harness_skipped_rate'))}</td>"
        f"<td class=\"num\">{_pct(row.get('harness_scoring_disagreement_rate'))}</td>"
        "</tr>"
        for row in rows
    )
    return (
        "<table><thead><tr><th>Suite</th><th>Provider</th><th>Model</th><th>Harness mode</th><th>Harness</th>"
        "<th>Raw</th><th>Delta</th><th>Delta CI</th><th>Paired N</th><th>Lift</th><th>N raw/harness</th><th>Invalid</th>"
        "<th>Error</th><th>Skipped</th><th>Judge disagreement</th></tr></thead><tbody>"
        + body
        + "</tbody></table>"
    )


def _html_rollup_comparison_table(rows: list[dict[str, Any]]) -> str:
    if not rows:
        return '<p class="subtle">No target-level raw and harness rollup comparisons.</p>'
    body = "".join(
        "<tr>"
        f"<td>{_html(row['target'])}</td>"
        f"<td>{_html(row.get('model_provider') or 'unknown')}</td>"
        f"<td>{_html(row.get('model_id') or 'unknown')}</td>"
        f"<td>{_html(row.get('harness_mode') or 'harness_full')}</td>"
        f"<td class=\"num\">{_fmt(row.get('harness_score'))}</td>"
        f"<td class=\"num\">{_fmt(row.get('raw_score'))}</td>"
        f"<td class=\"num\">{_signed(row.get('delta'))}</td>"
        f"<td class=\"num\">{_ci(row.get('delta_ci') or [])}</td>"
        f"<td class=\"num\">{row.get('paired_n', 0)}</td>"
        f"<td class=\"num\">{row['raw_n']}/{row['harness_n']}</td>"
        f"<td class=\"num\">{row.get('suite_count') or 'n/a'}</td>"
        f"<td class=\"num\">{row.get('item_count') or 'n/a'}</td>"
        f"<td class=\"num\">{_pct(row.get('harness_scoring_disagreement_rate'))}</td>"
        "</tr>"
        for row in rows
    )
    return (
        "<table><thead><tr><th>Target</th><th>Provider</th><th>Model</th><th>Harness mode</th><th>Harness</th>"
        "<th>Raw</th><th>Delta</th><th>Delta CI</th><th>Paired N</th><th>N raw/harness</th><th>Suites</th><th>Items</th><th>Judge disagreement</th></tr></thead><tbody>"
        + body
        + "</tbody></table>"
    )


def _html_ablation_coverage_table(rows: list[dict[str, Any]]) -> str:
    if not rows:
        return '<p class="subtle">No harness ablation rows were captured.</p>'
    body = "".join(
        "<tr>"
        f"<td>{_html(row['suite_id'])}</td>"
        f"<td>{_html(row.get('model_provider') or 'unknown')}</td>"
        f"<td>{_html(row.get('model_id') or 'unknown')}</td>"
        f"<td>{_html(row.get('harness_mode') or 'harness_full')}</td>"
        f"<td><span class=\"pill {_html(row.get('status') or 'info')}\">{_html(row.get('status') or 'unknown')}</span></td>"
        f"<td>{_html(row.get('comparison_status') or 'unknown')}</td>"
        f"<td class=\"num\">{row.get('n', 0)}</td>"
        f"<td class=\"num\">{row.get('scored_n', 0)}</td>"
        f"<td class=\"num\">{row.get('skipped_n', 0)}</td>"
        f"<td class=\"num\">{row.get('paired_n', 0)}</td>"
        f"<td class=\"num\">{_signed(row.get('delta'))}</td>"
        f"<td>{_html(row.get('skip_reason') or 'n/a')}</td>"
        "</tr>"
        for row in rows
    )
    return (
        "<table><thead><tr><th>Suite</th><th>Provider</th><th>Model</th><th>Harness mode</th>"
        "<th>Status</th><th>Comparison</th><th>N</th><th>Scored</th><th>Skipped</th><th>Paired N</th><th>Delta</th><th>Skip reason</th></tr></thead><tbody>"
        + body
        + "</tbody></table>"
    )


def _html_summary_table(rows: list[dict[str, Any]]) -> str:
    body = "".join(
        "<tr>"
        f"<td>{_html(row['suite_id'])}</td>"
        f"<td>{_html(row.get('model_provider') or 'unknown')}</td>"
        f"<td>{_html(row.get('model_id') or 'unknown')}</td>"
        f"<td>{_html(row['mode'])}</td>"
        f"<td class=\"num\">{_fmt(row.get('score'))}</td>"
        f"<td class=\"num\">{row['n']}</td>"
        f"<td class=\"num\">{row['valid_n']}</td>"
        f"<td class=\"num\">{_pct(row.get('invalid_rate'))}</td>"
        f"<td class=\"num\">{_pct(row.get('error_rate'))}</td>"
        f"<td class=\"num\">{_pct(row.get('skipped_rate'))}</td>"
        f"<td class=\"num\">{_pct(row.get('parse_failure_rate'))}</td>"
        f"<td class=\"num\">{_pct(row.get('scoring_disagreement_rate'))}</td>"
        f"<td>{_html(row.get('data_kind') or 'unknown')}</td>"
        "</tr>"
        for row in rows
    )
    return (
        "<table><thead><tr><th>Suite</th><th>Provider</th><th>Model</th><th>Mode</th>"
        "<th>Score</th><th>N</th><th>Valid</th><th>Invalid</th><th>Error</th>"
        "<th>Skipped</th><th>Parse</th><th>Judge disagreement</th><th>Data</th></tr></thead><tbody>"
        + body
        + "</tbody></table>"
    )


def _html_red_flags(flags: list[dict[str, Any]]) -> str:
    if not flags:
        return '<p class="subtle">No red flags.</p>'
    body = "".join(
        "<tr>"
        f"<td><span class=\"pill {_html(flag['severity'])}\">{_html(flag['severity'])}</span></td>"
        f"<td>{_html(flag['suite_id'])}</td>"
        f"<td>{_html(flag.get('model_provider') or 'unknown')}</td>"
        f"<td>{_html(flag.get('model_id') or 'unknown')}</td>"
        f"<td>{_html(flag.get('mode') or 'n/a')}</td>"
        f"<td>{_html(flag.get('item_id') or '')}</td>"
        f"<td>{_html(flag['message'])}</td>"
        "</tr>"
        for flag in flags[:100]
    )
    return (
        "<table><thead><tr><th>Severity</th><th>Suite</th><th>Provider</th><th>Model</th>"
        "<th>Mode</th><th>Item</th><th>Message</th></tr></thead><tbody>"
        + body
        + "</tbody></table>"
    )


def _html_failure_browser(rows: list[dict[str, Any]]) -> str:
    if not rows:
        return '<p class="subtle">No failure rows.</p>'
    return "".join(_html_failure(row) for row in rows[:120])


def _html_failure(row: dict[str, Any]) -> str:
    title = f"{row['suite_id']} / {row['item_id']} / {row['mode']}"
    status_class = "pass" if row.get("is_correct") else "fail"
    return (
        '<details class="failure">'
        f"<summary><span class=\"pill {status_class}\">{_html(row.get('status') or 'row')}</span> {_html(title)}</summary>"
        '<div class="meta">'
        f"<div><strong>Provider</strong><br>{_html(row.get('model_provider') or 'unknown')}</div>"
        f"<div><strong>Model</strong><br>{_html(row.get('model_id') or 'unknown')}</div>"
        f"<div><strong>Score</strong><br>{_fmt(row.get('score'))}</div>"
        f"<div><strong>Valid / skipped</strong><br>{row.get('is_valid')} / {row.get('is_skipped')}</div>"
        f"<div><strong>Expected</strong><br>{_html(row.get('expected_answer') or 'n/a')}</div>"
        f"<div><strong>Parsed</strong><br>{_html(row.get('parsed_answer') or 'n/a')}</div>"
        f"<div><strong>Parse error</strong><br>{_html(row.get('parse_error') or 'n/a')}</div>"
        f"<div><strong>Runtime/skip</strong><br>{_html(row.get('runtime_error') or row.get('skip_reason') or 'n/a')}</div>"
        "</div>"
        "<h3>Prompt</h3>"
        f"<pre>{_html(_clip(row.get('prompt'), 2200))}</pre>"
        "<h3>Raw output</h3>"
        f"<pre>{_html(_clip(row.get('raw_model_output'), 2200))}</pre>"
        "<h3>Problems</h3>"
        f"<pre>{_html('; '.join(row.get('problems') or []) or 'n/a')}</pre>"
        "</details>"
    )


def _failure_rows(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return [
        row
        for row in rows
        if row.get("runtime_error")
        or row.get("is_skipped")
        or not row.get("is_valid")
        or row.get("score") == 0
        or not row.get("is_correct")
    ]


def _render_flag_line(flag: dict[str, Any]) -> str:
    item = f" `{flag['item_id']}`" if flag.get("item_id") else ""
    provider = f" `{flag['model_provider']}`" if flag.get("model_provider") else ""
    model = f" `{flag['model_id']}`" if flag.get("model_id") else ""
    return f"- **{flag['severity']}** `{flag['suite_id']}` `{flag['mode']}`{provider}{model}{item}: {flag['message']}"


def _sir_judge_line(row: dict[str, Any]) -> str:
    if not str(row.get("mode") or "").startswith("harness"):
        return "n/a"
    passed = row.get("harness_judge_passed")
    status = row.get("harness_judge_status") or "n/a"
    score = _fmt(row.get("harness_judge_score"))
    return f"status={status}, passed={passed}, score={score}"


def _best_summary(rows: list[dict[str, Any]], modes: set[str]) -> dict[str, Any] | None:
    candidates = [row for row in rows if row["mode"] in modes and row.get("score") is not None]
    if not candidates:
        candidates = [row for row in rows if row["mode"] in modes]
    if not candidates:
        return None
    return sorted(candidates, key=lambda row: (-(row.get("valid_n") or 0), -(row.get("score") or 0)))[0]


def _confidence_interval(score: float | None, n: int) -> tuple[float | None, float | None]:
    if score is None or n <= 0:
        return None, None
    margin = 1.96 * math.sqrt(max(score * (1 - score), 0) / n)
    return max(0.0, score - margin), min(1.0, score + margin)


def _bootstrap_mean_interval(values: list[float]) -> tuple[float | None, float | None]:
    if not values:
        return None, None
    if len(values) == 1:
        return values[0], values[0]
    rng = random.Random(1729 + len(values))
    sample_count = 2000
    n = len(values)
    means = []
    for _ in range(sample_count):
        means.append(sum(values[rng.randrange(n)] for _ in range(n)) / n)
    means.sort()
    return means[int(0.025 * (sample_count - 1))], means[int(0.975 * (sample_count - 1))]


def _dominant(values) -> str | None:
    counts: dict[str, int] = {}
    for value in values:
        if not value:
            continue
        counts[str(value)] = counts.get(str(value), 0) + 1
    if not counts:
        return None
    return sorted(counts.items(), key=lambda item: (-item[1], item[0]))[0][0]


def _looks_public(suite_id: str) -> bool:
    lower = suite_id.lower()
    return any(name in lower for name in PUBLIC_BENCHMARK_NAMES)


def _normalize_prompt(value: str | None) -> str:
    return " ".join((value or "").split()).lower()


def _int_or_none(value) -> int | None:
    if value is None:
        return None
    return int(value)


def _fmt(value: float | None) -> str:
    return "n/a" if value is None else f"{value:.3f}"


def _signed(value: float | None) -> str:
    return "n/a" if value is None else f"{value:+.3f}"


def _pct(value: float | None) -> str:
    return "n/a" if value is None else f"{value * 100:.1f}%"


def _pct_or_na(value: float | None) -> str:
    return _pct(value)


def _ci(values: list[float | None]) -> str:
    if len(values) != 2 or values[0] is None or values[1] is None:
        return "n/a"
    return f"{values[0]:.3f} to {values[1]:.3f}"


def _ms(value: float | None) -> str:
    return "n/a" if value is None else f"{value / 1000:.1f}s"


def _num(value: float | None) -> str:
    return "n/a" if value is None else f"{value:.1f}"


def _cost(value: float | None) -> str:
    return "n/a" if value is None else f"${value:.4f}"


def _md(value: str) -> str:
    return value.replace("|", "\\|")


def _html(value: Any) -> str:
    return (
        str(value if value is not None else "")
        .replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
        .replace('"', "&quot;")
    )


def _clip(value: str | None, limit: int = 1800) -> str:
    if not value:
        return ""
    text = str(value)
    return text if len(text) <= limit else text[: limit - 3] + "..."
