from __future__ import annotations

import json
import re
from dataclasses import dataclass
from pathlib import Path
from time import perf_counter
from typing import Any, Iterable

from benchrun.eval_config import EvalItemConfig, load_eval_config
from benchrun.eval_scoring import score_item
from benchrun.models import CaseResult, RunRecord, read_run_record, write_json
from benchrun.outcome_contracts import apply_outcome_contract
from benchrun.util import timestamped_run_dir, utc_now


_ANSWER_ONLY = re.compile(
    r"\b(?:reply|return|answer|respond|provide|give)\b[^.!?\n]{0,64}\b(?:only|just|alone)\b"
    r"|\b(?:only|just)\b[^.!?\n]{0,48}\b(?:value|code|name|location|number|contents?)\b",
    re.IGNORECASE,
)
_EXPLANATION = re.compile(
    r"\b(?:explain|why|reason|rationale|show\s+(?:the\s+)?work|steps?|summar(?:y|ize))\b",
    re.IGNORECASE,
)
_PLURAL_CONTRACT = re.compile(
    r"\b(?:both|all\s+(?:the\s+)?(?:values|codes|names|locations)|two\s+(?:values|codes|names|locations))\b",
    re.IGNORECASE,
)
_LABEL_VALUE = re.compile(r"^[^:\n]{1,64}:\s*(?P<value>[^\n]{1,120})$", re.MULTILINE)
_COPULA_VALUE = re.compile(
    r"\b(?:is|was|are|equals?|reads?|shows?)\s+(?P<value>[^.!?\n]{1,120})[.!?]?\s*$",
    re.IGNORECASE,
)
_BOLD_VALUE = re.compile(r"\*\*(?P<value>[^*\n]{1,120})\*\*")
_QUOTED_VALUE = re.compile(r"[\"'](?P<value>[^\"'\n]{1,120})[\"']")
_CONTENT_KEYS = {
    "content",
    "excerpt",
    "markdown",
    "result",
    "text",
    "textcontent",
    "value",
}


@dataclass(frozen=True)
class ProjectionDecision:
    output: str
    applied: bool
    reason: str
    candidate: str | None
    successful_tool_calls: int


def project_answer_only_tool_evidence(
    prompt: str,
    draft: str | None,
    tool_calls: Iterable[dict[str, Any]],
) -> ProjectionDecision:
    """Project one already-written answer span when evidence is unambiguous.

    The function never generates, rewrites, or infers an answer. It only returns
    a verbatim substring of the model draft that also occurs in one successful
    tool result. Every uncertainty fails closed to the original draft.
    """

    original = draft or ""
    if not original.strip():
        return ProjectionDecision(original, False, "empty_draft", None, 0)
    if not _ANSWER_ONLY.search(prompt):
        return ProjectionDecision(original, False, "not_answer_only", None, 0)
    if _EXPLANATION.search(prompt):
        return ProjectionDecision(original, False, "explanation_requested", None, 0)
    if _PLURAL_CONTRACT.search(prompt):
        return ProjectionDecision(original, False, "plural_contract", None, 0)

    successful = [
        call for call in tool_calls if isinstance(call, dict) and call.get("success") is True
    ]
    if not successful:
        return ProjectionDecision(original, False, "no_successful_tool_evidence", None, 0)

    evidence = [
        text
        for call in successful
        for text in _tool_evidence_texts(call.get("result"))
        if text.strip()
    ]
    if not evidence:
        return ProjectionDecision(
            original, False, "empty_successful_tool_evidence", None, len(successful)
        )

    matches: dict[str, str] = {}
    for candidate in _draft_candidates(original):
        normalized = _normalize(candidate)
        if not normalized or normalized in matches:
            continue
        if any(_contains_normalized(text, candidate) for text in evidence):
            verbatim = _verbatim_span(original, candidate)
            if verbatim is not None:
                matches[normalized] = verbatim

    if not matches:
        return ProjectionDecision(original, False, "no_shared_span", None, len(successful))
    matches = _remove_shared_superstrings(matches)
    if len(matches) != 1:
        return ProjectionDecision(original, False, "ambiguous_shared_spans", None, len(successful))

    projected = next(iter(matches.values())).strip()
    if _normalize(original) == _normalize(projected):
        return ProjectionDecision(original, False, "already_exact", projected, len(successful))
    return ProjectionDecision(projected, True, "projected", projected, len(successful))


def write_tool_evidence_projection(
    *,
    source_run: Path,
    config_path: Path,
    suite_name: str,
    label: str,
    runs_dir: Path,
) -> Path:
    """Derive an evaluator-only projection arm from an unchanged harness run."""

    source = read_run_record(source_run)
    if source.metadata.get("mode") != "harness_full":
        raise ValueError("Tool-evidence projection requires an unchanged harness_full source run.")

    config = load_eval_config(config_path)
    if suite_name not in config.suites:
        raise ValueError(f"No suites.{suite_name} entry found in {config_path}.")
    items = {item.id: item for item in config.suites[suite_name].items}
    source_ids = {case.test_id for case in source.cases}
    if source_ids != set(items):
        raise ValueError("Projection source item set does not match the frozen suite.")

    started = utc_now()
    projected_cases = [_project_case(case, items[case.test_id]) for case in source.cases]
    ended = utc_now()
    run_dir = timestamped_run_dir(runs_dir, label)
    record = RunRecord(
        label=label,
        target=suite_name,
        adapter="eval-evaluator-projection-oracle",
        command=[f"offline projection from {source_run}"],
        exit_code=source.exit_code,
        started_at=started,
        ended_at=ended,
        artifact_path=source.artifact_path,
        copied_artifact_path=source.copied_artifact_path,
        stdout_path=source.stdout_path,
        stderr_path=source.stderr_path,
        cases=projected_cases,
        metadata={
            **source.metadata,
            "mode": "evaluator_projection_oracle",
            "derived_from": str(
                (source_run / "run.json" if source_run.is_dir() else source_run).resolve()
            ),
            "source_label": source.label,
            "incremental_model_calls": 0,
            "incremental_tool_calls": 0,
            "generated_answers": False,
        },
    )
    write_json(run_dir / "run.json", record)
    return run_dir


def _project_case(source: CaseResult, item: EvalItemConfig) -> CaseResult:
    started = perf_counter()
    decision = project_answer_only_tool_evidence(
        item.prompt,
        source.raw_model_output or source.final_response,
        source.tool_calls,
    )
    elapsed_ms = (perf_counter() - started) * 1000
    score = score_item(item, decision.output, source.observed_state)
    score = apply_outcome_contract(score, item, source.tool_calls)
    runtime_error = source.runtime_error
    status = (
        "error"
        if runtime_error
        else ("pass" if score.is_correct else ("invalid" if not score.is_valid else "fail"))
    )
    trace = dict(source.harness_trace or {})
    trace["projection_oracle"] = {
        "applied": decision.applied,
        "reason": decision.reason,
        "candidate": decision.candidate,
        "successful_tool_calls": decision.successful_tool_calls,
        "incremental_model_calls": 0,
        "incremental_tool_calls": 0,
    }
    timings = dict(source.timings_ms)
    timings["projectionOracle"] = elapsed_ms
    return source.model_copy(
        deep=True,
        update={
            "status": status,
            "passed": score.is_correct and runtime_error is None,
            "raw_model_output": decision.output,
            "final_response": decision.output,
            "parsed_answer": score.parsed_answer,
            "is_valid": score.is_valid and runtime_error is None,
            "parse_error": score.parse_error,
            "overall_score": None if runtime_error else score.score,
            "profile": "evaluator_projection_oracle",
            "metric_scores": {
                **score.metric_scores,
                "projection_oracle_applied": 1.0 if decision.applied else 0.0,
            },
            "harness_trace": trace,
            "timings_ms": timings,
            "problems": [runtime_error] if runtime_error else score.problems,
        },
    )


def _tool_evidence_texts(result: Any) -> list[str]:
    if result is None:
        return []
    payload = result
    if isinstance(result, str):
        stripped = result.strip()
        if not stripped:
            return []
        try:
            payload = json.loads(stripped)
        except json.JSONDecodeError:
            return [stripped]
    texts: list[str] = []
    _collect_content_text(payload, texts, parent_key=None)
    return texts


def _collect_content_text(value: Any, output: list[str], parent_key: str | None) -> None:
    if isinstance(value, dict):
        for key, child in value.items():
            _collect_content_text(child, output, str(key).lower())
    elif isinstance(value, list):
        for child in value:
            _collect_content_text(child, output, parent_key)
    elif isinstance(value, (str, int, float)) and parent_key in _CONTENT_KEYS:
        output.append(str(value))


def _draft_candidates(draft: str) -> list[str]:
    candidates: list[str] = []
    stripped = _clean_candidate(draft)
    if "\n" not in stripped and len(stripped) <= 120:
        candidates.append(stripped)
    candidates.extend(match.group("value") for match in _BOLD_VALUE.finditer(draft))
    candidates.extend(match.group("value") for match in _QUOTED_VALUE.finditer(draft))
    candidates.extend(match.group("value") for match in _LABEL_VALUE.finditer(draft))
    copula = _COPULA_VALUE.search(draft.strip())
    if copula:
        candidates.append(copula.group("value"))

    unique: list[str] = []
    seen: set[str] = set()
    for candidate in candidates:
        cleaned = _clean_candidate(candidate)
        normalized = _normalize(cleaned)
        if not normalized or normalized in seen or len(cleaned) > 120:
            continue
        if not any(character.isalnum() for character in cleaned):
            continue
        seen.add(normalized)
        unique.append(cleaned)
    return unique


def _clean_candidate(value: str) -> str:
    cleaned = value.strip()
    cleaned = re.sub(r"^(?:[-*]\s+|#+\s+)", "", cleaned)
    cleaned = cleaned.strip(" \t\r\n`*_\"'")
    cleaned = cleaned.rstrip(".!?,;:")
    return cleaned.strip(" \t\r\n`*_\"'")


def _normalize(value: str) -> str:
    cleaned = re.sub(r"[`*_]", "", value)
    cleaned = re.sub(r"\s+", " ", cleaned).strip().casefold()
    return cleaned.rstrip(".!?,;:")


def _remove_shared_superstrings(matches: dict[str, str]) -> dict[str, str]:
    """Collapse nested sentence/value matches without hiding distinct values."""

    keys = set(matches)
    retained = {key for key in keys if not any(other != key and other in key for other in keys)}
    return {key: matches[key] for key in matches if key in retained}


def _contains_normalized(haystack: str, needle: str) -> bool:
    return _normalize(needle) in _normalize(haystack)


def _verbatim_span(draft: str, candidate: str) -> str | None:
    direct = re.search(re.escape(candidate), draft, flags=re.IGNORECASE)
    if direct:
        return direct.group(0)
    normalized_candidate = _normalize(candidate)
    for match in re.finditer(r"[A-Za-z0-9][A-Za-z0-9 _./:+-]{0,119}", draft):
        value = _clean_candidate(match.group(0))
        if _normalize(value) == normalized_candidate:
            return value
    return None
