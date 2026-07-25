from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from benchrun.failure_labels import classify_failure_labels
from benchrun.models import CaseResult


def parse_sir_artifacts(root: Path, buckets: dict[str, str] | None = None) -> list[CaseResult]:
    summaries = sorted(root.rglob("summary.json"))
    cases: list[CaseResult] = []
    seen_keys: set[str] = set()

    for summary in summaries:
        for case in _parse_summary(summary, buckets or {}):
            if case.key not in seen_keys:
                cases.append(case)
                seen_keys.add(case.key)

    score_files = sorted(root.rglob("score.json"))
    for path in score_files:
        case = _parse_score_file(path, buckets or {})
        if case.key not in seen_keys:
            cases.append(case)
            seen_keys.add(case.key)
    return sorted(cases, key=lambda case: case.key)


def _parse_summary(path: Path, buckets: dict[str, str]) -> list[CaseResult]:
    payload = _read_json(path)
    results = payload.get("results") or []
    parsed: list[CaseResult] = []

    for row in results:
        artifact_dir = _optional_path(row.get("artifact_directory"))
        artifact_dir = _copied_artifact_dir(path, row, artifact_dir)
        score_payload = _score_payload_for_summary_row(row, artifact_dir)
        parsed.append(
            _case_from_payload(
                score_payload,
                suite=str(row.get("suite") or ""),
                test_id=str(row.get("test_id") or score_payload.get("testId") or ""),
                artifact_dir=artifact_dir,
                final_response=row.get("final_response"),
                attempts=row.get("attempts"),
                buckets=buckets,
            )
        )

    return parsed


def _score_payload_for_summary_row(row: dict[str, Any], artifact_dir: Path | None) -> dict[str, Any]:
    payload = dict(row)
    if "overall_score" in payload and "overallScore" not in payload:
        payload["overallScore"] = payload["overall_score"]
    if "hard_gate_failures" in payload and "hardGateFailures" not in payload:
        payload["hardGateFailures"] = payload["hard_gate_failures"]
    if "required_fixes" in payload and "requiredFixes" not in payload:
        payload["requiredFixes"] = payload["required_fixes"]

    score_path = artifact_dir / "score.json" if artifact_dir else None
    if score_path and score_path.exists():
        score_payload = _read_json(score_path)
        score_payload.update({key: value for key, value in payload.items() if value is not None})
        return score_payload

    return payload


def _parse_score_file(path: Path, buckets: dict[str, str]) -> CaseResult:
    payload = _read_json(path)
    suite = _suite_from_score_path(path)
    test_id = str(payload.get("testId") or payload.get("test_id") or path.parent.parent.name)
    final_path = path.parent / "final.txt"
    final_response = final_path.read_text(encoding="utf-8") if final_path.exists() else None
    return _case_from_payload(
        payload,
        suite=suite,
        test_id=test_id,
        artifact_dir=path.parent,
        final_response=final_response,
        attempts=None,
        buckets=buckets,
    )


def _case_from_payload(
    payload: dict[str, Any],
    *,
    suite: str,
    test_id: str,
    artifact_dir: Path | None,
    final_response: str | None,
    attempts: int | None,
    buckets: dict[str, str],
) -> CaseResult:
    score_path = artifact_dir / "score.json" if artifact_dir else None
    final_path = artifact_dir / "final.txt" if artifact_dir else None
    steps_path = artifact_dir / "steps.jsonl" if artifact_dir else None
    observation_path = artifact_dir / "observations.json" if artifact_dir else None
    diagnostics_path = artifact_dir / "diagnostics.json" if artifact_dir else None
    input_path = artifact_dir / "input.json" if artifact_dir else None
    observed_state = (
        _read_json(observation_path)
        if observation_path is not None and observation_path.exists()
        else None
    )
    tool_calls = _tool_calls_from_steps(steps_path)
    state_preflight = _state_preflight_from_steps(steps_path)
    diagnostics = (
        _read_json(diagnostics_path)
        if diagnostics_path is not None and diagnostics_path.exists()
        else None
    )
    timings = diagnostics.get("timingsMs") if isinstance(diagnostics, dict) else None
    if not isinstance(timings, dict):
        timings = payload.get("timing") if isinstance(payload.get("timing"), dict) else {}
    call_counts = diagnostics.get("callCounts") if isinstance(diagnostics, dict) else None
    if not isinstance(call_counts, dict):
        call_counts = {}
    input_payload = (
        _read_json(input_path)
        if input_path is not None and input_path.exists()
        else {}
    )
    config_hashes = (
        input_payload.get("config_hashes")
        if isinstance(input_payload.get("config_hashes"), dict)
        else {}
    )
    prompt_contract = {
        "configured_system_prompt_sha256": config_hashes.get("system_prompt"),
        "production_system_prompt_sha256": config_hashes.get("production_system_prompt"),
        "personality_sha256": config_hashes.get("personality"),
    }

    case = CaseResult(
        suite=suite,
        test_id=test_id,
        bucket=_bucket_for(suite, test_id, buckets),
        status=payload.get("status"),
        passed=bool(payload.get("passed", False)),
        overall_score=_to_float(payload.get("overallScore") or payload.get("overall_score")),
        threshold=_to_float(payload.get("threshold")),
        profile=payload.get("profile"),
        metric_scores={str(k): float(v) for k, v in (payload.get("scores") or {}).items()},
        hard_gates=list(payload.get("hardGateFailures") or payload.get("hard_gate_failures") or []),
        latency_ms=_to_int(payload.get("latencyMs") or payload.get("latency_ms")),
        first_token_ms=_to_int(timings.get("firstVisibleContent")),
        prompt_build_ms=_to_float(timings.get("promptBuild")),
        model_calls=_to_int(
            call_counts.get("providerRequests")
            if call_counts.get("providerRequests") is not None
            else payload.get("model_calls") or payload.get("modelCalls")
        ),
        tokens_in=_to_int(payload.get("tokensIn") or payload.get("tokens_in")),
        tokens_out=_to_int(payload.get("tokensOut") or payload.get("tokens_out")),
        total_tokens=_to_int(payload.get("totalTokens") or payload.get("total_tokens")),
        attempts=attempts or _to_int(payload.get("attempts")),
        tool_calls=tool_calls,
        harness_trace={
            **({"state_preflight": state_preflight} if state_preflight is not None else {}),
            "prompt_contract": prompt_contract,
        },
        artifact_path=str(artifact_dir) if artifact_dir else None,
        final_path=str(final_path) if final_path and final_path.exists() else None,
        score_path=str(score_path) if score_path and score_path.exists() else None,
        steps_path=str(steps_path) if steps_path and steps_path.exists() else None,
        observation_path=(
            str(observation_path)
            if observation_path is not None and observation_path.exists()
            else None
        ),
        diagnostics_path=(
            str(diagnostics_path)
            if diagnostics_path is not None and diagnostics_path.exists()
            else None
        ),
        diagnostics=diagnostics,
        timings_ms={str(key): _to_float(value) for key, value in timings.items()},
        observed_state=observed_state,
        final_response=final_response,
        problems=list(payload.get("problems") or []),
        required_fixes=list(payload.get("requiredFixes") or payload.get("required_fixes") or []),
    )
    case.failure_labels = classify_failure_labels(case)
    return case


def _tool_calls_from_steps(path: Path | None) -> list[dict[str, Any]]:
    if path is None or not path.exists():
        return []

    calls: list[dict[str, Any]] = []
    by_id: dict[str, dict[str, Any]] = {}
    for line in path.read_text(encoding="utf-8-sig").splitlines():
        if not line.strip():
            continue
        try:
            step = json.loads(line)
        except json.JSONDecodeError:
            continue

        step_type = step.get("step_type")
        call_id = str(step.get("call_id") or "")
        if step_type == "tool_call":
            call = {
                "call_id": call_id or None,
                "tool_name": step.get("tool_name"),
                "arguments": step.get("arguments"),
                "result": None,
                "error": None,
                "success": None,
            }
            calls.append(call)
            if call_id:
                by_id[call_id] = call
        elif step_type == "tool_result" and call_id in by_id:
            call = by_id[call_id]
            call["result"] = step.get("result")
            call["error"] = step.get("error")
            call["success"] = _tool_result_success(step.get("result"), step.get("error"))
    return calls


def _state_preflight_from_steps(path: Path | None) -> dict[str, Any] | None:
    if path is None or not path.exists():
        return None
    for line in path.read_text(encoding="utf-8-sig").splitlines():
        if not line.strip():
            continue
        try:
            step = json.loads(line)
        except json.JSONDecodeError:
            continue
        if step.get("step_type") != "state_preflight":
            continue
        content = step.get("content")
        try:
            observed = json.loads(content) if isinstance(content, str) else content
        except json.JSONDecodeError:
            observed = None
        if isinstance(observed, dict) and "observedInitialState" in observed:
            verification = observed.get("postResetVerification")
            return {
                "observed_initial_state": observed.get("observedInitialState"),
                "observed_initial_state_sha256": observed.get(
                    "observedInitialStateSha256"
                ),
                "reset_action": observed.get("resetAction"),
                "reset_taken": observed.get("resetTaken"),
                "post_reset_verification": {
                    "passed": (
                        verification.get("passed")
                        if isinstance(verification, dict)
                        else None
                    ),
                    "comparison": (
                        verification.get("comparison")
                        if isinstance(verification, dict)
                        else None
                    ),
                },
                "timestamp_utc": observed.get("timestampUtc")
                or step.get("started_at"),
                "passed": (
                    verification.get("passed")
                    if isinstance(verification, dict)
                    else None
                ),
                "observed": observed.get("observedInitialState"),
            }
        return {
            "passed": None,
            "observed": observed,
            "observed_initial_state": observed,
            "timestamp_utc": step.get("started_at"),
        }
    return None


def _tool_result_success(result: Any, error: Any) -> bool | None:
    if error is not None and str(error).strip():
        return False
    if result is None:
        return None
    if isinstance(result, dict):
        structured = _structured_result_success(result)
        if structured is not None:
            return structured
    if isinstance(result, str):
        if not result.strip():
            return None
        if result.lstrip().lower().startswith("error:"):
            return False
        try:
            parsed = json.loads(result)
        except json.JSONDecodeError:
            parsed = None
        if isinstance(parsed, dict):
            structured = _structured_result_success(parsed)
            if structured is not None:
                return structured
    return True


def _structured_result_success(result: dict[str, Any]) -> bool | None:
    for key in ("ok", "success"):
        value = result.get(key)
        if isinstance(value, bool):
            return value
    error = result.get("error")
    if error is not None and str(error).strip():
        return False
    status = str(result.get("status") or "").strip().lower()
    if status in {"error", "failed", "failure"}:
        return False
    if status in {"ok", "success", "succeeded"}:
        return True
    return None


def _bucket_for(suite: str, test_id: str, buckets: dict[str, str]) -> str | None:
    return buckets.get(f"{suite}/{test_id}") or buckets.get(test_id) or buckets.get(suite)


def _suite_from_score_path(path: Path) -> str:
    try:
        return path.parents[2].name
    except IndexError:
        return "unknown"


def _read_json(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def _optional_path(value: Any) -> Path | None:
    if value is None or str(value).strip() == "":
        return None
    return Path(str(value))


def _copied_artifact_dir(
    summary_path: Path,
    row: dict[str, Any],
    reported: Path | None,
) -> Path | None:
    if reported is None:
        return None
    suite = str(row.get("suite") or "")
    test_id = str(row.get("test_id") or "")
    if not suite or not test_id:
        return reported
    candidate = summary_path.parent / suite / test_id / reported.name
    return candidate if candidate.exists() else reported


def _to_float(value: Any) -> float | None:
    if value is None:
        return None
    return float(value)


def _to_int(value: Any) -> int | None:
    if value is None:
        return None
    return int(value)
