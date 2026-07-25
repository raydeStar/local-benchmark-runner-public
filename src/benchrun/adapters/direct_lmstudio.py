from __future__ import annotations

import json
import re
import time
import urllib.error
import urllib.request
from pathlib import Path

from benchrun.config import DirectEvalConfig, DirectEvalTaskConfig
from benchrun.failure_labels import classify_failure_labels
from benchrun.models import CaseResult, RunRecord, write_json
from benchrun.util import timestamped_run_dir, utc_now


SCORER_VERSION = "direct-lmstudio-v2"


def run_direct_eval(
    *,
    name: str,
    config: DirectEvalConfig,
    label: str,
    runs_dir: Path,
) -> Path:
    run_dir = timestamped_run_dir(runs_dir, label)
    raw_dir = run_dir / "raw"
    raw_dir.mkdir(parents=True, exist_ok=True)
    started = utc_now()

    cases: list[CaseResult] = []
    exit_code = 0
    for task in config.tasks:
        for repeat in range(1, max(config.repeats, 1) + 1):
            case = _run_task(name, config, task, repeat, raw_dir)
            if not case.passed and case.status == "error":
                exit_code = 1
            cases.append(case)

    ended = utc_now()
    record = RunRecord(
        label=label,
        target=name,
        adapter="direct-lmstudio",
        command=[f"POST {config.base_url.rstrip('/')}/chat/completions"],
        exit_code=exit_code,
        started_at=started,
        ended_at=ended,
        artifact_path=str(raw_dir),
        copied_artifact_path=str(raw_dir),
        cases=cases,
        metadata={"model": config.model, "base_url": config.base_url},
    )
    write_json(run_dir / "run.json", record)
    return run_dir


def _run_task(
    name: str,
    config: DirectEvalConfig,
    task: DirectEvalTaskConfig,
    repeat: int,
    raw_dir: Path,
) -> CaseResult:
    repeat_suffix = f"-r{repeat:02d}" if config.repeats > 1 else ""
    case_id = f"{task.id}{repeat_suffix}"
    task_start = time.perf_counter()
    try:
        response = _chat_completion(config, task.prompt)
        latency_ms = int((time.perf_counter() - task_start) * 1000)
        text = _extract_text(response)
        score, problems = _score_task(task, text)
        parse_error = _parse_error(problems)
        is_valid = parse_error is None
        stored_score = score if is_valid else None
        passed = stored_score is not None and stored_score >= 1
        usage = response.get("usage") if isinstance(response.get("usage"), dict) else {}
        tool_calls = _tool_calls(response)
        (raw_dir / f"{case_id}.json").write_text(
            json.dumps({"prompt": task.prompt, "response": response, "text": text}, indent=2),
            encoding="utf-8",
        )
        (raw_dir / f"{case_id}.txt").write_text(text, encoding="utf-8")
        case = CaseResult(
            suite=name,
            test_id=case_id,
            bucket=task.bucket,
            status="pass" if passed else ("invalid" if not is_valid else "fail"),
            passed=passed,
            prompt=task.prompt,
            expected_answer=_expected_answer(task),
            raw_model_output=text,
            parsed_answer=text,
            is_valid=is_valid,
            parse_error=parse_error,
            overall_score=stored_score,
            threshold=1,
            profile="direct",
            latency_ms=latency_ms,
            tokens_in=_int_or_none(usage.get("prompt_tokens")),
            tokens_out=_int_or_none(usage.get("completion_tokens")),
            total_tokens=_int_or_none(usage.get("total_tokens")),
            temperature=config.temperature,
            max_tokens=config.max_tokens,
            attempts=repeat,
            retry_count=0,
            tool_calls=tool_calls,
            scorer_version=SCORER_VERSION,
            artifact_path=str(raw_dir),
            final_path=str(raw_dir / f"{case_id}.txt"),
            final_response=text,
            problems=problems,
        )
    except Exception as exc:
        latency_ms = int((time.perf_counter() - task_start) * 1000)
        error_text = f"{type(exc).__name__}: {exc}"
        (raw_dir / f"{case_id}.error.txt").write_text(error_text, encoding="utf-8")
        case = CaseResult(
            suite=name,
            test_id=case_id,
            bucket=task.bucket,
            status="error",
            passed=False,
            prompt=task.prompt,
            expected_answer=_expected_answer(task),
            raw_model_output=None,
            parsed_answer=None,
            is_valid=False,
            runtime_error=error_text,
            overall_score=None,
            threshold=1,
            profile="direct",
            latency_ms=latency_ms,
            temperature=config.temperature,
            max_tokens=config.max_tokens,
            attempts=repeat,
            retry_count=0,
            scorer_version=SCORER_VERSION,
            artifact_path=str(raw_dir),
            final_response=error_text,
            problems=[error_text],
        )

    case.failure_labels = classify_failure_labels(case)
    return case


def _chat_completion(config: DirectEvalConfig, prompt: str) -> dict:
    url = f"{config.base_url.rstrip('/')}/chat/completions"
    payload = {
        "model": config.model,
        "temperature": config.temperature,
        "max_tokens": config.max_tokens,
        "messages": [
            {"role": "system", "content": config.system_prompt},
            {"role": "user", "content": prompt},
        ],
    }
    request = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=config.timeout_seconds) as response:
            return json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        body = exc.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"HTTP {exc.code}: {body}") from exc


def _extract_text(response: dict) -> str:
    choices = response.get("choices") or []
    if not choices:
        return ""
    message = choices[0].get("message") or {}
    return str(message.get("content") or "").strip()


def _score_task(task: DirectEvalTaskConfig, text: str) -> tuple[float, list[str]]:
    problems: list[str] = []
    normalized = text.strip()
    comparison_text = normalized if task.case_sensitive else normalized.lower()
    if task.equals is not None:
        expected = task.equals if task.case_sensitive else task.equals.lower()
    else:
        expected = None
    if expected is not None and comparison_text != expected:
        problems.append(f"Expected exactly {task.equals!r}.")
    for needle in task.contains:
        haystack = text if task.case_sensitive else text.lower()
        expected_needle = needle if task.case_sensitive else needle.lower()
        if expected_needle not in haystack:
            problems.append(f"Missing required text {needle!r}.")
    for needle in task.excludes:
        haystack = text if task.case_sensitive else text.lower()
        excluded_needle = needle if task.case_sensitive else needle.lower()
        if excluded_needle in haystack:
            problems.append(f"Contains forbidden text {needle!r}.")
    regex_flags = 0 if task.case_sensitive else re.IGNORECASE
    for pattern in task.regex:
        if re.search(pattern, text, flags=regex_flags) is None:
            problems.append(f"Missing regex match {pattern!r}.")
    if task.json_equals is not None:
        try:
            parsed = json.loads(normalized)
        except json.JSONDecodeError as exc:
            problems.append(f"Expected valid JSON: {exc.msg}.")
        else:
            if parsed != task.json_equals:
                problems.append("JSON did not match expected value.")
    if task.max_chars is not None and len(text) > task.max_chars:
        problems.append(f"Response has {len(text)} chars; limit is {task.max_chars}.")
    return (1.0 if not problems else 0.0, problems)


def _parse_error(problems: list[str]) -> str | None:
    for problem in problems:
        if problem.startswith("Expected valid JSON:"):
            return problem
    return None


def _expected_answer(task: DirectEvalTaskConfig) -> str | None:
    if task.equals is not None:
        return task.equals
    if task.json_equals is not None:
        return json.dumps(task.json_equals, sort_keys=True)
    if task.contains:
        return "contains: " + ", ".join(task.contains)
    if task.regex:
        return "regex: " + ", ".join(task.regex)
    return None


def _tool_calls(response: dict) -> list[dict]:
    choices = response.get("choices") or []
    if not choices:
        return []
    message = choices[0].get("message") or {}
    tool_calls = message.get("tool_calls") or []
    return [call for call in tool_calls if isinstance(call, dict)]


def _int_or_none(value) -> int | None:
    if value is None:
        return None
    return int(value)
