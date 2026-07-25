from __future__ import annotations

import re

from benchrun.models import CaseResult


def classify_failure_labels(case: CaseResult) -> list[str]:
    if case.passed and not case.problems and not case.hard_gates:
        return []

    text = " ".join(
        [
            case.final_response or "",
            " ".join(case.problems),
            " ".join(case.required_fixes),
            " ".join(case.hard_gates),
        ]
    ).lower()

    labels: list[str] = []
    _add_if(labels, "unnecessary clarification", "clarification" in text)
    _add_if(labels, "format miss", _has_any(text, ["exactly", "json", "format", "comma", "required text"]))
    _add_if(labels, "arithmetic error", _looks_arithmetic_case(case))
    _add_if(labels, "reasoning miss", _looks_reasoning_case(case))
    _add_if(labels, "tool grounding weak", _has_any(text, ["groundingfactuality", "tool incorporation", "source"]))
    _add_if(labels, "tool misuse", _has_any(text, ["disallowed tool", "required tools", "forbidden tools"]))
    _add_if(labels, "too verbose", _has_any(text, ["chars; limit", "too long", "response length"]))
    _add_if(labels, "hard gate", bool(case.hard_gates))
    _add_if(labels, "runtime error", _has_any(text, ["httperror", "runtimeerror", "exception", "timed out"]))

    return labels or ["quality miss"]


def _add_if(labels: list[str], label: str, condition: bool) -> None:
    if condition and label not in labels:
        labels.append(label)


def _has_any(text: str, needles: list[str]) -> bool:
    return any(needle in text for needle in needles)


def _looks_mathy(case: CaseResult) -> bool:
    haystack = case.final_response or ""
    return bool(re.search(r"\b\d+\s+[*+/]\s+\d+\b", haystack))


def _looks_arithmetic_case(case: CaseResult) -> bool:
    name = case.test_id.lower()
    return any(token in name for token in ["arithmetic", "calculator"]) or _looks_mathy(case)


def _looks_reasoning_case(case: CaseResult) -> bool:
    if case.bucket == "reasoning":
        return not _looks_arithmetic_case(case)
    name = case.test_id.lower()
    return any(token in name for token in ["bat_ball", "months_28_days", "reasoning"])
