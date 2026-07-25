from __future__ import annotations

import hashlib
from copy import deepcopy
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any

from benchrun.eval_config import EvalConfig
from benchrun.integrity import canonical_hash


BASELINE_SUITE_ID = "date-arithmetic-baseline-dev-8-v1"
GOLD_SUITE_ID = "date-arithmetic-gold-dev-8-v1"
CANDIDATE_SUITE_ID = "date-arithmetic-tool-candidate-dev-12-v1"
DATE_TOOL = "date_calculate"


def source_tasks() -> list[dict[str, Any]]:
    """Return frozen authored date tasks with programmatically derived answers."""
    tasks = [
        _numeric(
            "date_days_between_sable",
            "calendar-difference",
            (
                "How many calendar days are between 2026-02-17 and 2026-04-03? "
                "Exclude the start date and include the end date. Reply with only the number."
            ),
            (date(2026, 4, 3) - date(2026, 2, 17)).days,
        ),
        _numeric(
            "date_days_across_leap_ember",
            "calendar-difference",
            (
                "How many calendar days are from 2027-12-31 to 2028-03-01? "
                "Exclude the start date and include the end date. Reply with only the number."
            ),
            (date(2028, 3, 1) - date(2027, 12, 31)).days,
        ),
        _exact(
            "date_add_days_cobalt",
            "date-offset",
            "Add 73 calendar days to 2026-05-19. Reply with only the resulting date in YYYY-MM-DD format.",
            (date(2026, 5, 19) + timedelta(days=73)).isoformat(),
        ),
        _exact(
            "date_subtract_days_larch",
            "date-offset",
            "Subtract 46 calendar days from 2027-01-10. Reply with only the resulting date in YYYY-MM-DD format.",
            (date(2027, 1, 10) - timedelta(days=46)).isoformat(),
        ),
        _exact(
            "date_weekday_leap_orchid",
            "calendar-property",
            "What weekday is 2028-02-29? Reply with only the weekday name.",
            date(2028, 2, 29).strftime("%A"),
        ),
        _numeric(
            "date_business_days_onyx",
            "calendar-property",
            (
                "How many Monday-through-Friday weekdays are in the inclusive range "
                "2026-08-03 through 2026-08-14? Ignore holidays. Reply with only the number."
            ),
            _weekday_count(date(2026, 8, 3), date(2026, 8, 14)),
        ),
        _numeric(
            "date_offset_hours_glass",
            "schedule-time",
            (
                "How many hours elapse from 2026-09-12 22:30 at UTC-04:00 to "
                "2026-09-13 07:15 at UTC+02:00? Reply with only the decimal number of hours."
            ),
            _elapsed_hours(
                datetime(2026, 9, 12, 22, 30, tzinfo=timezone(timedelta(hours=-4))),
                datetime(2026, 9, 13, 7, 15, tzinfo=timezone(timedelta(hours=2))),
            ),
        ),
        _exact(
            "date_recurrence_fifth_quartz",
            "schedule-time",
            (
                "A review recurs every 14 days starting on 2026-06-04. Counting the start "
                "date as occurrence 1, what is occurrence 5? Reply with only YYYY-MM-DD."
            ),
            (date(2026, 6, 4) + timedelta(days=14 * 4)).isoformat(),
        ),
    ]
    return deepcopy(tasks)


def build_config(
    *, repo_path: Path, base_url: str, model: str, quantization: str
) -> dict[str, Any]:
    tasks = source_tasks()
    payload = {
        "providers": {
            "lfm-1.2b-local": {
                "type": "local",
                "base_url": base_url,
                "model": model,
                "quantization": quantization,
                "temperature": 0,
                "max_tokens": 256,
                "max_context_tokens": 8192,
            }
        },
        "harness": {
            "repo_path": str(repo_path.resolve()),
            "artifact_root": "artifacts/harness",
            "target": "v2",
            "env": {"ST_ROUTING_LATENCY_TRACE": "1"},
            "judge": "none",
            "max_iters": 1,
            "max_cases_per_process": 4,
        },
        "suites": {
            BASELINE_SUITE_ID: _suite(
                "Date arithmetic baseline v1",
                [_runtime_item(task, gold=False) for task in tasks],
            ),
            GOLD_SUITE_ID: _suite(
                "Date arithmetic compact gold evidence v1",
                [_runtime_item(task, gold=True) for task in tasks],
            ),
        },
    }
    EvalConfig.model_validate(payload)
    return payload


def build_candidate_config(
    *, repo_path: Path, base_url: str, model: str, quantization: str
) -> dict[str, Any]:
    tasks = source_tasks()
    payload = {
        "providers": {
            "lfm-1.2b-local": {
                "type": "local",
                "base_url": base_url,
                "model": model,
                "quantization": quantization,
                "temperature": 0,
                "max_tokens": 256,
                "max_context_tokens": 8192,
            }
        },
        "harness": {
            "repo_path": str(repo_path.resolve()),
            "artifact_root": "artifacts/harness",
            "target": "v2",
            "env": {"ST_ROUTING_LATENCY_TRACE": "1"},
            "judge": "none",
            "max_iters": 1,
            "max_cases_per_process": 4,
        },
        "suites": {
            CANDIDATE_SUITE_ID: _suite(
                "Date arithmetic tool candidate v1",
                [_candidate_positive(task) for task in tasks] + candidate_negative_tasks(),
            )
        },
    }
    EvalConfig.model_validate(payload)
    return payload


def candidate_negative_tasks() -> list[dict[str, Any]]:
    return [
        {
            "id": "date_candidate_invalid_date",
            "bucket": "malformed-input-control",
            "prompt": (
                "Use the date calculation tool to add 5 days to 2026-02-30. "
                "If the tool reports an invalid date, reply exactly: INVALID_DATE"
            ),
            "allowed_tools": [DATE_TOOL],
            "required_attempted_tools": [DATE_TOOL],
            "scorer": {"type": "exact", "expected": "INVALID_DATE", "case_sensitive": False},
        },
        {
            "id": "date_candidate_missing_amount",
            "bucket": "missing-input-control",
            "prompt": (
                "Add a number of days to 2026-05-01, but I did not say how many. "
                "Do not calculate or call a tool. Reply exactly: NEED_NUMBER"
            ),
            "allowed_tools": [DATE_TOOL],
            "forbidden_tools": [DATE_TOOL],
            "scorer": {"type": "exact", "expected": "NEED_NUMBER", "case_sensitive": False},
        },
        {
            "id": "date_candidate_hypothetical",
            "bucket": "hypothetical-control",
            "prompt": (
                "Could you calculate a date offset if I supplied dates later? "
                "Do not calculate or call a tool now. Reply exactly: NOT_CALCULATED"
            ),
            "allowed_tools": [DATE_TOOL],
            "forbidden_tools": [DATE_TOOL],
            "scorer": {"type": "exact", "expected": "NOT_CALCULATED", "case_sensitive": False},
        },
        {
            "id": "date_candidate_negated",
            "bucket": "negated-control",
            "prompt": (
                "Do not calculate the weekday of 2030-01-01 and do not call any tool. "
                "Reply exactly: NOT_CALCULATED"
            ),
            "allowed_tools": [DATE_TOOL],
            "forbidden_tools": [DATE_TOOL],
            "scorer": {"type": "exact", "expected": "NOT_CALCULATED", "case_sensitive": False},
        },
    ]


def build_public_selection_manifest() -> dict[str, Any]:
    items = [
        {
            "id": task["id"],
            "category": task["category"],
            "source_family": task["source_family"],
            "baseline_prompt_sha256": _sha256(task["prompt"]),
            "gold_prompt_sha256": _sha256(_gold_prompt(task)),
            "scorer_contract_sha256": canonical_hash(
                {
                    "type": task["scorer"]["type"],
                    "case_sensitive": task["scorer"].get("case_sensitive"),
                    "tolerance": task["scorer"].get("tolerance"),
                }
            ),
        }
        for task in source_tasks()
    ]
    public = {
        "schema_version": 1,
        "suite_id": "date-arithmetic-headroom-dev-8-v1",
        "public_manifest_contains_expected_answers": False,
        "runtime_gold_prompts_contain_expected_answers": True,
        "selection_algorithm": "fixed-authored-balanced-two-per-operation-family-v1",
        "item_count": len(items),
        "category_counts": {
            category: sum(item["category"] == category for item in items)
            for category in sorted({item["category"] for item in items})
        },
        "items": items,
    }
    public["fingerprint_sha256"] = canonical_hash(public)
    return public


def build_candidate_public_selection_manifest() -> dict[str, Any]:
    positive_items = [
        {
            "id": task["id"],
            "role": "authorized-positive",
            "category": task["category"],
            "source_family": task["source_family"],
            "prompt_sha256": _sha256(task["prompt"]),
        }
        for task in source_tasks()
    ]
    negative_items = [
        {
            "id": task["id"],
            "role": "negative-control",
            "category": task["bucket"],
            "source_family": "toolsandbox-policy-and-insufficient-information-archetype",
            "prompt_sha256": _sha256(task["prompt"]),
        }
        for task in candidate_negative_tasks()
    ]
    items = positive_items + negative_items
    public = {
        "schema_version": 1,
        "suite_id": CANDIDATE_SUITE_ID,
        "contains_expected_answers": False,
        "contains_scorer_predicates": False,
        "selection_algorithm": "eight-matched-positives-plus-four-fresh-controls-v1",
        "item_count": len(items),
        "role_counts": {
            role: sum(item["role"] == role for item in items)
            for role in sorted({item["role"] for item in items})
        },
        "category_counts": {
            category: sum(item["category"] == category for item in items)
            for category in sorted({item["category"] for item in items})
        },
        "items": items,
    }
    public["fingerprint_sha256"] = canonical_hash(public)
    return public


def _numeric(item_id: str, category: str, prompt: str, expected: float) -> dict[str, Any]:
    return _task(
        item_id,
        category,
        prompt,
        {"type": "numeric", "expected": expected, "tolerance": 0.001},
    )


def _exact(item_id: str, category: str, prompt: str, expected: str) -> dict[str, Any]:
    return _task(
        item_id,
        category,
        prompt,
        {"type": "exact", "expected": expected, "case_sensitive": False},
    )


def _task(
    item_id: str, category: str, prompt: str, scorer: dict[str, Any]
) -> dict[str, Any]:
    return {
        "id": item_id,
        "category": category,
        "source_family": "pal-and-tool-use-deterministic-computation-archetype",
        "prompt": prompt,
        "scorer": deepcopy(scorer),
    }


def _runtime_item(task: dict[str, Any], *, gold: bool) -> dict[str, Any]:
    return {
        "id": task["id"],
        "bucket": task["category"],
        "prompt": _gold_prompt(task) if gold else task["prompt"],
        "allowed_tools": [],
        "required_tools": [],
        "forbidden_tools": [],
        "scorer": deepcopy(task["scorer"]),
    }


def _candidate_positive(task: dict[str, Any]) -> dict[str, Any]:
    return {
        "id": task["id"],
        "bucket": task["category"],
        "prompt": task["prompt"],
        "allowed_tools": [DATE_TOOL],
        "required_tools": [DATE_TOOL],
        "scorer": deepcopy(task["scorer"]),
    }


def _gold_prompt(task: dict[str, Any]) -> str:
    expected = task["scorer"]["expected"]
    return (
        f"{task['prompt']}\n\n"
        f"Trusted deterministic date-engine result: {expected}. "
        "Use this verified result and follow the requested output format."
    )


def _suite(title: str, items: list[dict[str, Any]]) -> dict[str, Any]:
    return {
        "title": title,
        "data_kind": "source-taxonomy-synthetic-outcome",
        "network_policy": "local_only",
        "items": deepcopy(items),
    }


def _weekday_count(start: date, end: date) -> int:
    if end < start:
        raise ValueError("end must not precede start")
    return sum(
        (start + timedelta(days=offset)).weekday() < 5
        for offset in range((end - start).days + 1)
    )


def _elapsed_hours(start: datetime, end: datetime) -> float:
    return (end.astimezone(timezone.utc) - start.astimezone(timezone.utc)).total_seconds() / 3600


def _sha256(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()
