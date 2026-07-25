from __future__ import annotations

import json
import re
import shutil
from pathlib import Path
from typing import Any

import yaml

from benchrun.config import ReferenceBenchmarkConfig
from benchrun.models import CaseResult, RunRecord, write_json
from benchrun.util import run_process, timestamped_run_dir, utc_now


_PREFERRED_SCORE_KEYS = (
    "ifeval_average",
    "resolved",
    "acc,none",
    "acc_norm,none",
    "acc",
    "acc_norm",
    "exact_match,custom-extract",
    "exact_match,strict-match",
    "exact_match,none",
    "exact_match",
    "em",
    "f1",
)


def run_reference_benchmark(
    *,
    name: str,
    config: ReferenceBenchmarkConfig,
    label: str,
    runs_dir: Path,
) -> Path:
    run_dir = timestamped_run_dir(runs_dir, label)
    raw_dir = run_dir / "raw"
    raw_dir.mkdir(parents=True, exist_ok=True)

    output_path = None
    if config.output_path:
        output_path = config.output_path if config.output_path.is_absolute() else config.cwd / config.output_path
    if output_path and config.clean_output_path:
        _remove_output_path(output_path)

    started = utc_now()
    code, stdout, stderr = run_process(config.command, config.cwd, config.env)
    ended = utc_now()

    if output_path:
        _recover_official_swebench_summary(config, stdout, output_path)

    (raw_dir / "stdout.txt").write_text(stdout, encoding="utf-8")
    (raw_dir / "stderr.txt").write_text(stderr, encoding="utf-8")

    copied_output = None

    if output_path and output_path.exists():
        copied_output = run_dir / "reference-output" / config.output_path.name
        copied_output.parent.mkdir(parents=True, exist_ok=True)
        if output_path.is_dir():
            shutil.copytree(output_path, copied_output)
        else:
            shutil.copy2(output_path, copied_output)

    if code != 0:
        cases = [_error_case(name, stderr or stdout, copied_output)]
    else:
        cases = _extract_reference_cases(
            name=name,
            copied_output=copied_output,
            stdout=stdout,
        )

    record = RunRecord(
        label=label,
        target=name,
        adapter="reference",
        command=[" ".join(config.command)],
        exit_code=code,
        started_at=started,
        ended_at=ended,
        stdout_path=str(raw_dir / "stdout.txt"),
        stderr_path=str(raw_dir / "stderr.txt"),
        cases=cases,
        metadata={
            "reference_name": name,
            "model_endpoint": config.model_endpoint,
            "model_name": config.model_name,
            "output_path": str(copied_output) if copied_output else None,
            "benchmark_family": config.benchmark_family,
            "official_task": config.official_task,
            "dataset": config.dataset,
            "expected_samples": config.expected_samples,
            "score_kind": config.score_kind,
            "leaderboard_comparable": config.leaderboard_comparable,
            "methodology": config.methodology,
            "notes": config.notes,
            "source_url": config.source_url,
        },
    )
    write_json(run_dir / "run.json", record)
    return run_dir


def _remove_output_path(path: Path) -> None:
    if not path.exists():
        return
    if path.is_dir():
        shutil.rmtree(path)
    else:
        path.unlink()


def _recover_official_swebench_summary(
    config: ReferenceBenchmarkConfig,
    stdout: str,
    output_path: Path,
) -> None:
    task = str(config.official_task or "")
    if "swebench.harness.run_evaluation" not in task:
        return
    match = re.search(r"Report written to\s+(.+?\.json)\s*$", stdout, flags=re.MULTILINE)
    if not match:
        return
    source = Path(match.group(1).strip())
    if not source.is_absolute():
        source = config.cwd / source
    if not source.exists():
        return
    destination = output_path / "summary.json" if output_path.suffix == "" else output_path
    destination.parent.mkdir(parents=True, exist_ok=True)
    if source.resolve() != destination.resolve():
        shutil.copy2(source, destination)


def _error_case(name: str, output: str, copied_output: Path | None) -> CaseResult:
    lines = [line.strip() for line in output.splitlines() if line.strip()]
    tail = lines[-8:] if lines else ["Reference benchmark command failed."]
    return CaseResult(
        suite=name,
        test_id="command",
        bucket="reference",
        status="error",
        passed=False,
        overall_score=0,
        threshold=None,
        profile="reference",
        metric_scores={},
        score_path=str(copied_output) if copied_output else None,
        problems=tail,
        failure_labels=["reference command failed"],
    )


def _extract_reference_cases(*, name: str, copied_output: Path | None, stdout: str) -> list[CaseResult]:
    official_swebench_cases = _extract_official_swebench_cases(name, copied_output)
    if official_swebench_cases:
        return official_swebench_cases

    swebench_cases = _extract_swebench_cases(name, copied_output)
    if swebench_cases:
        return swebench_cases

    payload = _load_reference_payload(copied_output, stdout)
    if payload is None:
        return []

    result_map = payload.get("results") if isinstance(payload.get("results"), dict) else None
    if result_map is None:
        result_map = {name: payload}

    cases: list[CaseResult] = []
    for task_name, metrics in sorted(result_map.items()):
        if not isinstance(metrics, dict):
            continue
        metric_scores = _numeric_metrics(metrics)
        metric_scores.update(_derived_metrics(str(task_name), metric_scores))
        score = _primary_score(metric_scores)
        if score is None:
            continue
        cases.append(
            CaseResult(
                suite=name,
                test_id=str(task_name),
                bucket="reference",
                status="score",
                passed=True,
                overall_score=score,
                threshold=None,
                profile="reference",
                metric_scores=metric_scores,
                score_path=str(copied_output) if copied_output else None,
            )
        )
    return cases


def _extract_official_swebench_cases(name: str, copied_output: Path | None) -> list[CaseResult]:
    summary_path, summary = _load_official_swebench_summary(copied_output)
    if summary is None or summary_path is None:
        return []

    instance_ids = _ordered_unique(
        summary.get(key, [])
        for key in (
            "submitted_ids",
            "completed_ids",
            "resolved_ids",
            "unresolved_ids",
            "empty_patch_ids",
            "error_ids",
        )
    )
    total = _as_float(summary.get("total_instances"))
    submitted = _as_float(summary.get("submitted_instances"))
    completed = _as_float(summary.get("completed_instances"))
    if not instance_ids:
        resolved = _as_float(summary.get("resolved_instances")) or 0.0
        denominator = submitted or completed or total or 0.0
        score = resolved / denominator if denominator else 0.0
        return [
            CaseResult(
                suite=name,
                test_id="summary",
                bucket="swebench",
                status="score",
                passed=score == 1.0 and denominator > 0,
                overall_score=score,
                threshold=None,
                profile="reference",
                metric_scores={
                    "resolved": score,
                    "sample_len": denominator,
                    "resolved_instances": resolved,
                    "submitted_instances": submitted or 0.0,
                    "completed_instances": completed or 0.0,
                    "total_instances": total or denominator,
                },
                score_path=str(summary_path),
            )
        ]

    reports = _load_official_swebench_instance_reports(summary_path.parent)
    resolved_ids = set(_string_list(summary.get("resolved_ids")))
    unresolved_ids = set(_string_list(summary.get("unresolved_ids")))
    empty_patch_ids = set(_string_list(summary.get("empty_patch_ids")))
    error_ids = set(_string_list(summary.get("error_ids")))
    incomplete_ids = set(_string_list(summary.get("incomplete_ids")))

    cases = []
    for instance_id in instance_ids:
        report = reports.get(instance_id, {})
        status = _official_swebench_status(
            instance_id,
            resolved_ids=resolved_ids,
            unresolved_ids=unresolved_ids,
            empty_patch_ids=empty_patch_ids,
            error_ids=error_ids,
            incomplete_ids=incomplete_ids,
        )
        passed = status == "resolved"
        metric_scores = {
            "resolved": 1.0 if passed else 0.0,
            "sample_len": 1.0,
            "submitted_instances": submitted or float(len(instance_ids)),
            "completed_instances": completed or 0.0,
            "total_instances": total or 0.0,
        }
        metric_scores.update(_official_swebench_report_metrics(report))
        problems, labels = _official_swebench_problems(status, report)
        cases.append(
            CaseResult(
                suite=name,
                test_id=instance_id,
                bucket="swebench",
                status=status,
                passed=passed,
                overall_score=1.0 if passed else 0.0,
                threshold=None,
                profile="reference",
                metric_scores=metric_scores,
                score_path=str(summary_path),
                problems=problems,
                failure_labels=labels,
            )
        )
    return cases


def _load_official_swebench_summary(copied_output: Path | None) -> tuple[Path | None, dict[str, Any] | None]:
    if copied_output is None:
        return None, None
    candidates = [copied_output] if copied_output.is_file() else sorted(copied_output.glob("*.json"))
    for candidate in candidates:
        try:
            payload = json.loads(candidate.read_text(encoding="utf-8-sig"))
        except (OSError, json.JSONDecodeError):
            continue
        if isinstance(payload, dict) and {"total_instances", "resolved_instances", "unresolved_instances"} <= set(
            payload
        ):
            return candidate, payload
    return None, None


def _load_official_swebench_instance_reports(base: Path) -> dict[str, dict[str, Any]]:
    reports: dict[str, dict[str, Any]] = {}
    for report_path in sorted(base.rglob("report.json")):
        try:
            payload = json.loads(report_path.read_text(encoding="utf-8-sig"))
        except (OSError, json.JSONDecodeError):
            continue
        if not isinstance(payload, dict):
            continue
        for instance_id, report in payload.items():
            if isinstance(report, dict):
                reports[str(instance_id)] = report
    return reports


def _official_swebench_status(
    instance_id: str,
    *,
    resolved_ids: set[str],
    unresolved_ids: set[str],
    empty_patch_ids: set[str],
    error_ids: set[str],
    incomplete_ids: set[str],
) -> str:
    if instance_id in resolved_ids:
        return "resolved"
    if instance_id in error_ids:
        return "error"
    if instance_id in empty_patch_ids:
        return "empty_patch"
    if instance_id in incomplete_ids:
        return "incomplete"
    if instance_id in unresolved_ids:
        return "unresolved"
    return "submitted"


def _official_swebench_report_metrics(report: dict[str, Any]) -> dict[str, float]:
    if not report:
        return {}
    metrics = {
        "patch_exists": _bool_metric(report.get("patch_exists")),
        "patch_successfully_applied": _bool_metric(report.get("patch_successfully_applied")),
    }
    tests_status = report.get("tests_status") if isinstance(report.get("tests_status"), dict) else {}
    for group, status in tests_status.items():
        if not isinstance(status, dict):
            continue
        prefix = str(group).lower()
        metrics[f"{prefix}_success"] = float(len(status.get("success") or []))
        metrics[f"{prefix}_failure"] = float(len(status.get("failure") or []))
    return {key: value for key, value in metrics.items() if value is not None}


def _official_swebench_problems(status: str, report: dict[str, Any]) -> tuple[list[str], list[str]]:
    labels = [] if status == "resolved" else [f"swebench {status}"]
    problems = [] if status == "resolved" else [f"SWE-bench status: {status}."]
    if not report:
        return problems, labels
    if report.get("patch_successfully_applied") is False:
        problems.append("Patch did not apply.")
        labels.append("patch apply failed")
    tests_status = report.get("tests_status") if isinstance(report.get("tests_status"), dict) else {}
    fail_to_pass = tests_status.get("FAIL_TO_PASS") if isinstance(tests_status.get("FAIL_TO_PASS"), dict) else {}
    pass_to_pass = tests_status.get("PASS_TO_PASS") if isinstance(tests_status.get("PASS_TO_PASS"), dict) else {}
    ftp_failures = fail_to_pass.get("failure") or []
    ptp_failures = pass_to_pass.get("failure") or []
    if ftp_failures:
        problems.append(f"FAIL_TO_PASS failed: {len(ftp_failures)} test(s).")
        labels.append("fail-to-pass failed")
    if ptp_failures:
        problems.append(f"PASS_TO_PASS regressed: {len(ptp_failures)} test(s).")
        labels.append("pass-to-pass regression")
    return problems, labels


def _extract_swebench_cases(name: str, copied_output: Path | None) -> list[CaseResult]:
    if copied_output is None or not copied_output.is_dir():
        return []
    preds_path = copied_output / "preds.json"
    if not preds_path.exists():
        return []
    try:
        preds = json.loads(preds_path.read_text(encoding="utf-8-sig"))
    except (OSError, json.JSONDecodeError):
        return []
    if not isinstance(preds, dict):
        return []

    statuses = _load_swebench_exit_statuses(copied_output)
    cases = []
    for instance_id, prediction in sorted(preds.items()):
        if not isinstance(prediction, dict):
            prediction = {}
        trajectory = copied_output / instance_id / f"{instance_id}.traj.json"
        trajectory_info = _load_swebench_trajectory(trajectory)
        exit_status = statuses.get(instance_id) or trajectory_info.get("exit_status")
        patch = str(prediction.get("model_patch") or trajectory_info.get("submission") or "")
        normalized_status = exit_status.lower() if isinstance(exit_status, str) else None
        if normalized_status and normalized_status != "submitted":
            status = "error"
            score = 0.0
            labels = [f"swebench {exit_status}"]
            problems = [f"mini-SWE-agent exit status: {exit_status}"]
        else:
            status = "generated"
            score = None
            labels = []
            problems = ["Patch generated; run sb-cli or SWE-bench harness to score resolved/not resolved."]
        if not patch:
            problems.append("No model patch was produced.")
        cases.append(
            CaseResult(
                suite=name,
                test_id=instance_id,
                bucket="swebench",
                status=status,
                passed=False,
                overall_score=score,
                threshold=None,
                profile="reference",
                attempts=trajectory_info.get("api_calls"),
                score_path=str(preds_path),
                steps_path=str(trajectory) if trajectory.exists() else None,
                final_response=patch or None,
                problems=problems,
                failure_labels=labels,
            )
        )
    return cases


def _load_swebench_trajectory(path: Path) -> dict[str, Any]:
    if not path.exists():
        return {}
    try:
        payload = json.loads(path.read_text(encoding="utf-8-sig"))
    except (OSError, json.JSONDecodeError):
        return {}
    info = payload.get("info") if isinstance(payload.get("info"), dict) else {}
    model_stats = info.get("model_stats") if isinstance(info.get("model_stats"), dict) else {}
    api_calls = model_stats.get("api_calls")
    return {
        "exit_status": info.get("exit_status"),
        "submission": info.get("submission"),
        "api_calls": int(api_calls) if isinstance(api_calls, int | float) else None,
    }


def _load_swebench_exit_statuses(copied_output: Path) -> dict[str, str]:
    status_files = sorted(copied_output.glob("exit_statuses_*.yaml"))
    if not status_files:
        return {}
    try:
        payload = yaml.safe_load(status_files[-1].read_text(encoding="utf-8-sig")) or {}
    except OSError:
        return {}
    grouped = payload.get("instances_by_exit_status")
    if not isinstance(grouped, dict):
        return {}
    statuses: dict[str, str] = {}
    for status, instances in grouped.items():
        if not isinstance(instances, list):
            continue
        for instance_id in instances:
            statuses[str(instance_id)] = str(status)
    return statuses


def _ordered_unique(groups) -> list[str]:
    seen = set()
    ordered = []
    for group in groups:
        for item in _string_list(group):
            if item in seen:
                continue
            seen.add(item)
            ordered.append(item)
    return ordered


def _string_list(value: Any) -> list[str]:
    if not isinstance(value, list):
        return []
    return [str(item) for item in value]


def _as_float(value: Any) -> float | None:
    return float(value) if isinstance(value, int | float) else None


def _bool_metric(value: Any) -> float | None:
    if isinstance(value, bool):
        return 1.0 if value else 0.0
    return None


def _load_reference_payload(copied_output: Path | None, stdout: str) -> dict[str, Any] | None:
    if copied_output:
        candidates = [copied_output] if copied_output.is_file() else sorted(copied_output.rglob("*.json"))
        fallback = None
        for candidate in candidates:
            try:
                payload = json.loads(candidate.read_text(encoding="utf-8-sig"))
            except (OSError, json.JSONDecodeError):
                continue
            if isinstance(payload, dict) and _payload_has_scores(payload):
                return payload
            if fallback is None and isinstance(payload, dict):
                fallback = payload
        if fallback is not None:
            return fallback

    stripped = stdout.strip()
    if stripped.startswith("{") and stripped.endswith("}"):
        try:
            payload = json.loads(stripped)
        except json.JSONDecodeError:
            return None
        return payload if isinstance(payload, dict) else None
    return None


def _payload_has_scores(payload: dict[str, Any]) -> bool:
    result_map = payload.get("results") if isinstance(payload.get("results"), dict) else {None: payload}
    return any(isinstance(metrics, dict) and _primary_score(_numeric_metrics(metrics)) is not None for metrics in result_map.values())


def _numeric_metrics(metrics: dict[str, Any]) -> dict[str, float]:
    return {
        key: float(value)
        for key, value in metrics.items()
        if isinstance(value, int | float) and not key.endswith("_stderr") and "_stderr," not in key
    }


def _derived_metrics(task_name: str, metric_scores: dict[str, float]) -> dict[str, float]:
    if "ifeval" not in task_name.lower():
        return {}
    accuracy_values = [
        value
        for key, value in metric_scores.items()
        if ("strict" in key.lower() or "loose" in key.lower())
        and ("acc" in key.lower() or "accuracy" in key.lower())
    ]
    if not accuracy_values:
        return {}
    return {"ifeval_average": sum(accuracy_values) / len(accuracy_values)}


def _primary_score(metric_scores: dict[str, float]) -> float | None:
    for key in _PREFERRED_SCORE_KEYS:
        if key in metric_scores:
            return metric_scores[key]
    if not metric_scores:
        return None
    return metric_scores[sorted(metric_scores)[0]]
