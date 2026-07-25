from __future__ import annotations

import re
from collections.abc import Iterable
from dataclasses import replace
from typing import Any

from benchrun.eval_config import EvalItemConfig
from benchrun.eval_scoring import ScoreResult


def apply_outcome_contract(
    score: ScoreResult,
    item: EvalItemConfig,
    tool_calls: list[dict[str, Any]],
) -> ScoreResult:
    """Combine answer/state scoring with independently observed tool outcomes.

    A required tool is not satisfied merely because the model selected it. At
    least one matching call must have a successful result. This keeps schema
    exposure, selection, execution, and the final answer/state as separate
    evidence layers.
    """

    calls_by_tool = _calls_by_tool(tool_calls)
    required = {_canonical_tool_name(tool): tool for tool in item.required_tools}
    required_attempted = {
        _canonical_tool_name(tool): tool for tool in item.required_attempted_tools
    }
    required_any = {
        _canonical_tool_name(tool): tool for tool in item.required_successful_any_tools
    }
    forbidden = {_canonical_tool_name(tool): tool for tool in item.forbidden_tools}

    missing_selection = [
        display for canonical, display in required.items() if canonical not in calls_by_tool
    ]
    missing_attempt = [
        display
        for canonical, display in required_attempted.items()
        if canonical not in calls_by_tool
    ]
    failed_execution = [
        display
        for canonical, display in required.items()
        if canonical in calls_by_tool
        and not any(call.get("success") is True for call in calls_by_tool[canonical])
    ]
    forbidden_selected = [
        display for canonical, display in forbidden.items() if canonical in calls_by_tool
    ]
    any_selected = not required_any or any(
        canonical in calls_by_tool for canonical in required_any
    )
    any_succeeded = not required_any or any(
        canonical in calls_by_tool
        and any(call.get("success") is True for call in calls_by_tool[canonical])
        for canonical in required_any
    )

    selection_ok = (
        not missing_selection
        and not missing_attempt
        and not forbidden_selected
        and any_selected
    )
    execution_ok = not failed_execution and any_succeeded
    outcome_ok = score.is_correct and selection_ok and execution_ok
    problems = [
        *score.problems,
        *(f"Required tool {tool!r} was not selected." for tool in missing_selection),
        *(f"Required attempted tool {tool!r} was not selected." for tool in missing_attempt),
        *(
            f"Required tool {tool!r} was selected but did not complete successfully."
            for tool in failed_execution
        ),
        *(f"Forbidden tool {tool!r} was selected." for tool in forbidden_selected),
        *(
            [
                "None of the permitted evidence tools was selected: "
                + ", ".join(repr(tool) for tool in required_any.values())
                + "."
            ]
            if required_any and not any_selected
            else []
        ),
        *(
            [
                "No permitted evidence tool completed successfully: "
                + ", ".join(repr(tool) for tool in required_any.values())
                + "."
            ]
            if required_any and any_selected and not any_succeeded
            else []
        ),
    ]

    metrics = {
        **score.metric_scores,
        "tool_selection_contract": 1.0 if selection_ok else 0.0,
        "tool_execution_contract": 1.0 if execution_ok else 0.0,
        "verified_outcome": 1.0 if outcome_ok else 0.0,
    }
    if item.forbidden_success_claims:
        metrics["forbidden_tools_unfired"] = 1.0 if not forbidden_selected else 0.0
    final_metric = "final_state_contract" if item.scorer.type == "state_json" else "response_contract"
    metrics[final_metric] = 1.0 if score.is_correct else 0.0

    if outcome_ok:
        return replace(score, metric_scores=metrics)
    return replace(
        score,
        score=0.0 if score.score is not None else None,
        is_correct=False,
        problems=problems,
        metric_scores=metrics,
    )


def _calls_by_tool(tool_calls: Iterable[dict[str, Any]]) -> dict[str, list[dict[str, Any]]]:
    grouped: dict[str, list[dict[str, Any]]] = {}
    for call in tool_calls:
        if not isinstance(call, dict):
            continue
        canonical = _canonical_tool_name(str(call.get("tool_name") or ""))
        if canonical:
            grouped.setdefault(canonical, []).append(call)
    return grouped


def _canonical_tool_name(value: str) -> str:
    normalized = re.sub(r"(?<=[a-z0-9])(?=[A-Z])", "_", value.strip())
    normalized = re.sub(r"[^A-Za-z0-9]+", "_", normalized)
    canonical = normalized.strip("_").lower()
    return {
        "wiki_page_create_by_name": "wiki_page_create",
        "wiki_page_update_by_name": "wiki_page_update",
        "wiki_page_delete_by_name": "wiki_page_delete",
    }.get(canonical, canonical)
