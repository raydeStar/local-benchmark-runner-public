from __future__ import annotations

import json
import math
import re
from collections import Counter, defaultdict
from dataclasses import dataclass
from pathlib import Path
from statistics import median
from typing import Any, Iterable


MODES = ("raw", "same_prompt_direct", "harness_full")
_REPEAT_PATTERN = re.compile(r"(?:^|-)r(?P<repeat>[1-9][0-9]*)(?:-|$)")


@dataclass(frozen=True)
class _BlindCase:
    key: str
    bucket: str
    passed: bool
    valid: bool | None
    parsed_answer: str | None
    runtime_error: bool
    model_calls: int
    retry_count: int
    latency_ms: int | None
    total_tokens: int | None
    response_shape: str


@dataclass(frozen=True)
class _BlindRun:
    label: str
    model_id: str
    quantization: str
    suite: str
    mode: str
    repeat: int
    cases: dict[str, _BlindCase]


def build_answer_blind_attribution(run_paths: Iterable[Path]) -> dict[str, Any]:
    """Aggregate correctness telemetry without returning task content or answers."""

    runs = [_load_blind_run(path) for path in run_paths]
    if not runs:
        raise ValueError("At least one run is required.")

    grouped: dict[tuple[str, str, str], list[_BlindRun]] = defaultdict(list)
    for run in runs:
        grouped[(run.model_id, run.quantization, run.suite)].append(run)

    cohorts = [
        _build_cohort(model_id, quantization, suite, cohort_runs)
        for (model_id, quantization, suite), cohort_runs in sorted(grouped.items())
    ]
    return {
        "schema_version": 1,
        "answer_blind": True,
        "content_fields_emitted": False,
        "run_count": len(runs),
        "cohorts": cohorts,
        "cross_cohort_ceiling_checks": _cross_cohort_ceiling_checks(grouped),
    }


def write_answer_blind_attribution(
    run_paths: Iterable[Path],
    json_path: Path,
) -> dict[str, Path]:
    report = build_answer_blind_attribution(run_paths)
    json_path.parent.mkdir(parents=True, exist_ok=True)
    json_path.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    markdown_path = json_path.with_suffix(".md")
    markdown_path.write_text(render_answer_blind_attribution(report), encoding="utf-8")
    return {"json": json_path, "markdown": markdown_path}


def render_answer_blind_attribution(report: dict[str, Any]) -> str:
    lines = [
        "# Answer-Blind Failure Attribution",
        "",
        "This report contains aggregate telemetry only. It emits no item identifiers,",
        "prompts, expected answers, parsed answer values, or model response text.",
        "",
        f"Runs: {report['run_count']}",
        "",
    ]
    for cohort in report["cohorts"]:
        lines.extend(
            [
                f"## {cohort['model_id']} ({cohort['quantization']})",
                "",
                f"Suite: `{cohort['suite']}`  ",
                f"Items: {cohort['item_count']}  ",
                f"Repeats: {cohort['repeat_count']}",
                "",
                "| Mode | Strict by repeat | Valid by repeat | Calls | "
                "Multi-call items | P50/P95 ms |",
                "|---|---:|---:|---:|---:|---:|",
            ]
        )
        for mode in MODES:
            row = cohort["modes"][mode]
            strict = _repeat_values(row["strict_correct_by_repeat"])
            valid = _repeat_values(row["valid_by_repeat"])
            latency = f"{_display(row['latency_p50_ms'])}/{_display(row['latency_p95_ms'])}"
            lines.append(
                f"| `{mode}` | {strict} | {valid} | {row['model_calls']} | "
                f"{row['multi_call_items']} | {latency} |"
            )

        lines.extend(["", "Invalid response shapes:"])
        for mode in MODES:
            shapes = cohort["modes"][mode]["invalid_response_shapes"]
            lines.append(f"- `{mode}`: `{json.dumps(shapes, sort_keys=True)}`")

        lines.extend(
            [
                "",
                "### Failure signals",
                "",
                "| Signal | Item-repeat observations | Reproducible items |",
                "|---|---:|---:|",
            ]
        )
        for name, values in cohort["signals"].items():
            lines.append(
                f"| `{name}` | {values['observations']} | {values['reproducible_items']} |"
            )

        lines.extend(
            [
                "",
                "### Aggregate patterns",
                "",
                "Correctness bits are ordered `raw`, `same_prompt_direct`, `harness_full`.",
                "No answer values or item identities are included.",
                "",
                f"- Correctness: `{json.dumps(cohort['correctness_patterns'], sort_keys=True)}`",
                f"- Validity: `{json.dumps(cohort['validity_patterns'], sort_keys=True)}`",
                f"- Answer agreement: `{json.dumps(cohort['answer_agreement'], sort_keys=True)}`",
                "",
                "### Aggregate buckets",
                "",
                "| Bucket | Items | Strict raw/direct/harness | Valid raw/direct/harness | "
                "Orchestration loss | Shared strict failure | Harness contract failure |",
                "|---|---:|---:|---:|---:|---:|---:|",
            ]
        )
        for bucket, summary in cohort["buckets"].items():
            strict = summary["strict_correct_by_mode"]
            valid = summary["valid_by_mode"]
            signals = summary["signals"]
            def signal_count(name: str, signals: dict = signals) -> int:
                return signals.get(name, {}).get("observations", 0)

            lines.append(
                f"| `{bucket}` | {summary['item_count']} | "
                f"{strict['raw']}/{strict['same_prompt_direct']}/{strict['harness_full']} | "
                f"{valid['raw']}/{valid['same_prompt_direct']}/{valid['harness_full']} | "
                f"{signal_count('orchestration_loss')} | "
                f"{signal_count('shared_strict_failure')} | "
                f"{signal_count('harness_contract_failure')} |"
            )
        lines.append("")
    if report["cross_cohort_ceiling_checks"]:
        lines.extend(
            [
                "## Cross-cohort ceiling checks",
                "",
                "The strongest unchanged harness cohort is the reference. Counts remain",
                "aggregate and reveal no item identity or answer value.",
                "",
            ]
        )
        for check in report["cross_cohort_ceiling_checks"]:
            lines.extend(
                [
                    f"### {check['suite']}",
                    "",
                    f"Reference: `{check['reference_model_id']}` "
                    f"(`{check['reference_quantization']}`)",
                    "",
                    "| Model | Shared strict failures | Strict also shared by reference | "
                    "Strict reference correct | Shared-answer failures |",
                    "|---|---:|---:|---:|---:|",
                ]
            )
            for row in check["rows"]:
                lines.append(
                    f"| `{row['model_id']}` | {row['reproducible_shared_strict_failures']} | "
                    f"{row['strict_also_shared_by_reference']} | "
                    f"{row['strict_reference_reproducibly_correct']} | "
                    f"{row['reproducible_shared_answer_failures']} |"
                )
            lines.append("")
    return "\n".join(lines).rstrip() + "\n"


def _load_blind_run(path: Path) -> _BlindRun:
    run_json = path if path.name == "run.json" else path / "run.json"
    payload = json.loads(run_json.read_text(encoding="utf-8-sig"))
    metadata = payload.get("metadata") or {}
    provider = metadata.get("provider") or {}
    mode = str(metadata.get("mode") or "")
    if mode not in MODES:
        raise ValueError(f"Unsupported attribution mode '{mode}' in {run_json}.")

    label = str(payload.get("label") or "")
    repeat = metadata.get("repeat_index")
    if repeat is None:
        match = _REPEAT_PATTERN.search(label)
        if match is None:
            raise ValueError(f"Run label '{label}' does not contain a repeat marker such as r1.")
        repeat = int(match.group("repeat"))

    model_id = str(provider.get("model_id") or metadata.get("model") or "")
    quantization = str(provider.get("quantization") or "unknown")
    suite = str(metadata.get("suite_name") or payload.get("target") or "")
    if not model_id or not suite:
        raise ValueError(f"Run {run_json} is missing model or suite metadata.")

    cases: dict[str, _BlindCase] = {}
    for case in payload.get("cases") or []:
        key = f"{case.get('suite')}/{case.get('test_id')}"
        if key in cases:
            raise ValueError(f"Duplicate case key in {run_json}.")
        cases[key] = _BlindCase(
            key=key,
            bucket=str(case.get("bucket") or case.get("suite") or "unbucketed"),
            passed=case.get("passed") is True,
            valid=case.get("is_valid") if isinstance(case.get("is_valid"), bool) else None,
            parsed_answer=_normalize_answer(case.get("parsed_answer")),
            runtime_error=bool(case.get("runtime_error")),
            model_calls=_non_negative_int(case.get("model_calls")),
            retry_count=_non_negative_int(case.get("retry_count")),
            latency_ms=_optional_non_negative_int(case.get("latency_ms")),
            total_tokens=_optional_non_negative_int(case.get("total_tokens")),
            response_shape=_classify_response_shape(
                case.get("raw_model_output") or case.get("final_response")
            ),
        )
    if not cases:
        raise ValueError(f"Run {run_json} contains no cases.")

    return _BlindRun(
        label=label,
        model_id=model_id,
        quantization=quantization,
        suite=suite,
        mode=mode,
        repeat=int(repeat),
        cases=cases,
    )


def _build_cohort(
    model_id: str,
    quantization: str,
    suite: str,
    runs: list[_BlindRun],
) -> dict[str, Any]:
    matrix: dict[int, dict[str, _BlindRun]] = defaultdict(dict)
    for run in runs:
        if run.mode in matrix[run.repeat]:
            raise ValueError(f"Duplicate {run.mode} run for {model_id} repeat {run.repeat}.")
        matrix[run.repeat][run.mode] = run

    repeats = sorted(matrix)
    for repeat, modes in matrix.items():
        missing = [mode for mode in MODES if mode not in modes]
        if missing:
            raise ValueError(f"Missing modes for {model_id} repeat {repeat}: {', '.join(missing)}.")

    reference_keys = set(matrix[repeats[0]][MODES[0]].cases)
    for repeat, modes in matrix.items():
        for mode, run in modes.items():
            if set(run.cases) != reference_keys:
                raise ValueError(f"Item set mismatch for {model_id} repeat {repeat} mode {mode}.")
            for key in reference_keys:
                expected_bucket = matrix[repeats[0]][MODES[0]].cases[key].bucket
                if run.cases[key].bucket != expected_bucket:
                    raise ValueError(
                        f"Bucket mismatch for {model_id} repeat {repeat} mode {mode}."
                    )

    correctness_patterns: Counter[str] = Counter()
    validity_patterns: Counter[str] = Counter()
    answer_agreement: Counter[str] = Counter()
    signal_items: dict[str, set[tuple[int, str]]] = defaultdict(set)

    for repeat in repeats:
        modes = matrix[repeat]
        for key in sorted(reference_keys):
            cases = [modes[mode].cases[key] for mode in MODES]
            correctness = "".join("1" if case.passed else "0" for case in cases)
            validity = "".join("1" if case.valid is True else "0" for case in cases)
            correctness_patterns[correctness] += 1
            validity_patterns[validity] += 1
            answer_agreement[_answer_agreement(cases)] += 1
            for signal in _signals(cases):
                signal_items[signal].add((repeat, key))

    all_signal_names = (
        "orchestration_loss",
        "prompt_burden",
        "prompt_gain_over_raw",
        "prompt_loss_vs_raw",
        "harness_gain_vs_same_prompt",
        "harness_loss_vs_same_prompt",
        "same_prompt_gain_not_retained",
        "harness_gain_over_both",
        "harness_gain_over_raw",
        "same_prompt_gain_retained",
        "shared_strict_failure",
        "shared_valid_failure",
        "shared_answer_failure",
        "harness_contract_failure",
        "any_runtime_error",
    )
    signals = {
        name: {
            "observations": len(signal_items[name]),
            "reproducible_items": _reproducible_count(signal_items[name], repeats),
        }
        for name in all_signal_names
    }

    return {
        "model_id": model_id,
        "quantization": quantization,
        "suite": suite,
        "item_count": len(reference_keys),
        "repeat_count": len(repeats),
        "modes": {
            mode: _mode_summary(mode, repeats, matrix, reference_keys)
            for mode in MODES
        },
        "correctness_patterns": dict(sorted(correctness_patterns.items())),
        "validity_patterns": dict(sorted(validity_patterns.items())),
        "answer_agreement": dict(sorted(answer_agreement.items())),
        "signals": signals,
        "buckets": _bucket_summaries(repeats, matrix, reference_keys),
    }


def _bucket_summaries(
    repeats: list[int],
    matrix: dict[int, dict[str, _BlindRun]],
    reference_keys: set[str],
) -> dict[str, Any]:
    reference = matrix[repeats[0]][MODES[0]].cases
    bucket_names = sorted({reference[key].bucket for key in reference_keys})
    summaries: dict[str, Any] = {}
    for bucket in bucket_names:
        keys = {key for key in reference_keys if reference[key].bucket == bucket}
        correctness_patterns: Counter[str] = Counter()
        validity_patterns: Counter[str] = Counter()
        signal_items: dict[str, set[tuple[int, str]]] = defaultdict(set)
        for repeat in repeats:
            modes = matrix[repeat]
            for key in sorted(keys):
                cases = [modes[mode].cases[key] for mode in MODES]
                correctness_patterns["".join("1" if case.passed else "0" for case in cases)] += 1
                validity_patterns["".join("1" if case.valid is True else "0" for case in cases)] += 1
                for signal in _signals(cases):
                    signal_items[signal].add((repeat, key))
        summaries[bucket] = {
            "item_count": len(keys),
            "strict_correct_by_mode": {
                mode: sum(
                    matrix[repeat][mode].cases[key].passed
                    for repeat in repeats
                    for key in keys
                )
                for mode in MODES
            },
            "valid_by_mode": {
                mode: sum(
                    matrix[repeat][mode].cases[key].valid is True
                    for repeat in repeats
                    for key in keys
                )
                for mode in MODES
            },
            "correctness_patterns": dict(sorted(correctness_patterns.items())),
            "validity_patterns": dict(sorted(validity_patterns.items())),
            "signals": {
                name: {
                    "observations": len(items),
                    "reproducible_items": _reproducible_count(items, repeats),
                }
                for name, items in sorted(signal_items.items())
            },
        }
    return summaries


def _cross_cohort_ceiling_checks(
    grouped: dict[tuple[str, str, str], list[_BlindRun]],
) -> list[dict[str, Any]]:
    by_suite: dict[str, list[tuple[str, str, list[_BlindRun]]]] = defaultdict(list)
    for (model_id, quantization, suite), runs in grouped.items():
        by_suite[suite].append((model_id, quantization, runs))

    checks = []
    for suite, cohorts in sorted(by_suite.items()):
        if len(cohorts) < 2:
            continue
        reference = max(
            cohorts,
            key=lambda cohort: _total_mode_correct(cohort[2], "harness_full"),
        )
        reference_model, reference_quantization, reference_runs = reference
        reference_shared_strict = _reproducible_signal_keys(
            reference_runs, "shared_strict_failure"
        )
        reference_shared = _reproducible_signal_keys(reference_runs, "shared_answer_failure")
        reference_correct = _reproducible_mode_result_keys(
            reference_runs,
            "harness_full",
            passed=True,
        )
        rows = []
        for model_id, quantization, cohort_runs in sorted(cohorts):
            shared_strict = _reproducible_signal_keys(cohort_runs, "shared_strict_failure")
            shared = _reproducible_signal_keys(cohort_runs, "shared_answer_failure")
            rows.append(
                {
                    "model_id": model_id,
                    "quantization": quantization,
                    "reproducible_shared_strict_failures": len(shared_strict),
                    "strict_also_shared_by_reference": len(
                        shared_strict & reference_shared_strict
                    ),
                    "strict_reference_reproducibly_correct": len(
                        shared_strict & reference_correct
                    ),
                    "reproducible_shared_answer_failures": len(shared),
                    "also_shared_by_reference": len(shared & reference_shared),
                    "reference_reproducibly_correct": len(shared & reference_correct),
                    "reference_unresolved": len(shared - reference_shared - reference_correct),
                }
            )
        checks.append(
            {
                "suite": suite,
                "reference_model_id": reference_model,
                "reference_quantization": reference_quantization,
                "rows": rows,
            }
        )
    return checks


def _total_mode_correct(runs: list[_BlindRun], mode: str) -> int:
    return sum(case.passed for run in runs if run.mode == mode for case in run.cases.values())


def _reproducible_signal_keys(runs: list[_BlindRun], signal: str) -> set[str]:
    mode_matrix = _run_matrix(runs)
    repeats = sorted(mode_matrix)
    if not repeats:
        return set()
    keys = set(mode_matrix[repeats[0]][MODES[0]].cases)
    matching = set()
    for key in keys:
        if all(
            signal
            in _signals([mode_matrix[repeat][mode].cases[key] for mode in MODES])
            for repeat in repeats
        ):
            matching.add(key)
    return matching


def _reproducible_mode_result_keys(
    runs: list[_BlindRun],
    mode: str,
    *,
    passed: bool,
) -> set[str]:
    mode_matrix = _run_matrix(runs)
    repeats = sorted(mode_matrix)
    if not repeats:
        return set()
    keys = set(mode_matrix[repeats[0]][mode].cases)
    return {
        key
        for key in keys
        if all(mode_matrix[repeat][mode].cases[key].passed is passed for repeat in repeats)
    }


def _run_matrix(runs: list[_BlindRun]) -> dict[int, dict[str, _BlindRun]]:
    matrix: dict[int, dict[str, _BlindRun]] = defaultdict(dict)
    for run in runs:
        matrix[run.repeat][run.mode] = run
    return matrix


def _mode_summary(
    mode: str,
    repeats: list[int],
    matrix: dict[int, dict[str, _BlindRun]],
    keys: set[str],
) -> dict[str, Any]:
    cases = [matrix[repeat][mode].cases[key] for repeat in repeats for key in sorted(keys)]
    latencies = [case.latency_ms for case in cases if case.latency_ms is not None]
    tokens = [case.total_tokens for case in cases if case.total_tokens is not None]
    return {
        "strict_correct_by_repeat": {
            str(repeat): sum(matrix[repeat][mode].cases[key].passed for key in keys)
            for repeat in repeats
        },
        "valid_by_repeat": {
            str(repeat): sum(matrix[repeat][mode].cases[key].valid is True for key in keys)
            for repeat in repeats
        },
        "unknown_validity_items": sum(case.valid is None for case in cases),
        "model_calls": sum(case.model_calls for case in cases),
        "multi_call_items": sum(case.model_calls > 1 for case in cases),
        "retry_items": sum(case.retry_count > 0 for case in cases),
        "total_tokens": sum(tokens) if tokens else None,
        "latency_p50_ms": _percentile(latencies, 0.50),
        "latency_p95_ms": _percentile(latencies, 0.95),
        "response_shapes": dict(sorted(Counter(case.response_shape for case in cases).items())),
        "invalid_response_shapes": dict(
            sorted(
                Counter(
                    case.response_shape
                    for case in cases
                    if case.valid is not True
                ).items()
            )
        ),
        "repeat_stability": _repeat_stability(mode, repeats, matrix, keys),
    }


def _repeat_stability(
    mode: str,
    repeats: list[int],
    matrix: dict[int, dict[str, _BlindRun]],
    keys: set[str],
) -> dict[str, int]:
    if len(repeats) < 2:
        return {
            "correctness_stable_items": 0,
            "validity_stable_items": 0,
            "answer_stable_items": 0,
            "answer_unavailable_items": len(keys),
        }

    correctness_stable = 0
    validity_stable = 0
    answer_stable = 0
    answer_unavailable = 0
    for key in keys:
        cases = [matrix[repeat][mode].cases[key] for repeat in repeats]
        correctness_stable += len({case.passed for case in cases}) == 1
        validity_stable += len({case.valid for case in cases}) == 1
        answers = [case.parsed_answer for case in cases]
        if any(answer is None for answer in answers):
            answer_unavailable += 1
        elif len(set(answers)) == 1:
            answer_stable += 1
    return {
        "correctness_stable_items": correctness_stable,
        "validity_stable_items": validity_stable,
        "answer_stable_items": answer_stable,
        "answer_unavailable_items": answer_unavailable,
    }


def _signals(cases: list[_BlindCase]) -> set[str]:
    raw, same, harness = cases
    signals: set[str] = set()
    if raw.passed and same.passed and not harness.passed:
        signals.add("orchestration_loss")
    if raw.passed and not same.passed and not harness.passed:
        signals.add("prompt_burden")
    if not raw.passed and same.passed:
        signals.add("prompt_gain_over_raw")
    if raw.passed and not same.passed:
        signals.add("prompt_loss_vs_raw")
    if not same.passed and harness.passed:
        signals.add("harness_gain_vs_same_prompt")
    if same.passed and not harness.passed:
        signals.add("harness_loss_vs_same_prompt")
    if not raw.passed and same.passed and not harness.passed:
        signals.add("same_prompt_gain_not_retained")
    if not raw.passed and not same.passed and harness.passed:
        signals.add("harness_gain_over_both")
    if not raw.passed and harness.passed:
        signals.add("harness_gain_over_raw")
    if not raw.passed and same.passed and harness.passed:
        signals.add("same_prompt_gain_retained")
    if not any(case.passed for case in cases):
        signals.add("shared_strict_failure")
        if all(case.valid is True for case in cases):
            signals.add("shared_valid_failure")
            answers = [case.parsed_answer for case in cases]
            if all(answer is not None for answer in answers) and len(set(answers)) == 1:
                signals.add("shared_answer_failure")
    if harness.valid is not True:
        signals.add("harness_contract_failure")
    if any(case.runtime_error for case in cases):
        signals.add("any_runtime_error")
    return signals


def _answer_agreement(cases: list[_BlindCase]) -> str:
    answers = [case.parsed_answer for case in cases]
    if any(answer is None for answer in answers):
        return "unavailable"
    raw, same, harness = answers
    if raw == same == harness:
        return "all_same"
    if raw == same:
        return "raw_same_only"
    if same == harness:
        return "same_harness_only"
    if raw == harness:
        return "raw_harness_only"
    return "all_different"


def _reproducible_count(observations: set[tuple[int, str]], repeats: list[int]) -> int:
    by_key: dict[str, set[int]] = defaultdict(set)
    for repeat, key in observations:
        by_key[key].add(repeat)
    expected = set(repeats)
    return sum(observed == expected for observed in by_key.values())


def _normalize_answer(value: Any) -> str | None:
    if not isinstance(value, str):
        return None
    normalized = value.strip().casefold()
    return normalized or None


def _classify_response_shape(value: Any) -> str:
    if not isinstance(value, str) or not value.strip():
        return "empty"
    text = value.strip()
    if re.fullmatch(r"\(?[A-Ja-j]\)?[.)]?", text):
        return "single_letter_only"
    labeled = re.search(
        r"(?im)^\s*final\s+answer\s*:\s*(?P<answer>\S(?:.*\S)?)\s*$",
        text,
    )
    if labeled:
        answer = labeled.group("answer").strip()
        if re.fullmatch(r"\(?[A-Ja-j]\)?[.)]?", answer):
            return "labeled_single_letter"
        return "labeled_nonletter"
    if re.search(r"(?i)\b(?:answer|choice)\s*(?:is|:)?\s*\(?[A-J]\)?\b", text):
        return "inline_letter"
    return "unlabeled_or_ambiguous"


def _non_negative_int(value: Any) -> int:
    parsed = _optional_non_negative_int(value)
    return parsed if parsed is not None else 0


def _optional_non_negative_int(value: Any) -> int | None:
    if isinstance(value, bool):
        return None
    if isinstance(value, int) and value >= 0:
        return value
    return None


def _percentile(values: list[int], percentile: float) -> int | None:
    if not values:
        return None
    ordered = sorted(values)
    if percentile == 0.50:
        return int(round(median(ordered)))
    index = max(0, math.ceil(percentile * len(ordered)) - 1)
    return ordered[index]


def _repeat_values(values: dict[str, int]) -> str:
    return " / ".join(str(values[key]) for key in sorted(values, key=int))


def _display(value: Any) -> str:
    return "n/a" if value is None else str(value)
