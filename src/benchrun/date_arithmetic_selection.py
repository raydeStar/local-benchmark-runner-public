from __future__ import annotations

import hashlib
from copy import deepcopy
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any

from benchrun.eval_config import EvalConfig
from benchrun.integrity import canonical_hash


BASELINE_SUITE_ID = "date-arithmetic-selection-baseline-dev-8-v2"
CANDIDATE_SUITE_ID = "date-arithmetic-selection-candidate-dev-14-v2"
DATE_TOOL = "date_calculate"


def source_tasks() -> list[dict[str, Any]]:
    """Return the fresh, disjoint v2 date-arithmetic task bank."""
    return deepcopy(
        [
            _numeric(
                "date_v2_span_willow",
                "calendar-difference",
                (
                    "Count the calendar days from 2025-11-23 through 2026-01-09, "
                    "not counting the first date but counting the last. Return only the integer."
                ),
                (date(2026, 1, 9) - date(2025, 11, 23)).days,
            ),
            _numeric(
                "date_v2_span_leap_fir",
                "calendar-difference",
                (
                    "What is the elapsed number of calendar days between 2031-12-29 and "
                    "2032-03-02? Exclude the starting day. Reply with only the number."
                ),
                (date(2032, 3, 2) - date(2031, 12, 29)).days,
            ),
            _exact(
                "date_v2_forward_cedar",
                "date-offset",
                "What date is 58 calendar days after 2024-10-27? Answer only as YYYY-MM-DD.",
                (date(2024, 10, 27) + timedelta(days=58)).isoformat(),
            ),
            _exact(
                "date_v2_backward_mica",
                "date-offset",
                "Find the date 39 calendar days before 2029-03-05. Return only YYYY-MM-DD.",
                (date(2029, 3, 5) - timedelta(days=39)).isoformat(),
            ),
            _exact(
                "date_v2_weekday_spruce",
                "calendar-property",
                "Name the day of the week for 2032-02-29. Reply with only the weekday.",
                date(2032, 2, 29).strftime("%A"),
            ),
            _numeric(
                "date_v2_workdays_slate",
                "calendar-property",
                (
                    "Count Monday-to-Friday days from 2027-11-01 to 2027-11-12, "
                    "including both endpoints and ignoring holidays. Reply with only the integer."
                ),
                _weekday_count(date(2027, 11, 1), date(2027, 11, 12)),
            ),
            _numeric(
                "date_v2_elapsed_topaz",
                "schedule-time",
                (
                    "How many hours pass from 2028-04-08T23:20:00+05:30 to "
                    "2028-04-08T21:05:00-02:00? Return only the decimal number of hours."
                ),
                _elapsed_hours(
                    datetime(2028, 4, 8, 23, 20, tzinfo=timezone(timedelta(hours=5, minutes=30))),
                    datetime(2028, 4, 8, 21, 5, tzinfo=timezone(timedelta(hours=-2))),
                ),
            ),
            _exact(
                "date_v2_recurrence_amber",
                "schedule-time",
                (
                    "Inspections repeat every 9 days beginning 2027-02-11. Treat the start "
                    "as inspection 1. On what date is inspection 7? Reply only YYYY-MM-DD."
                ),
                (date(2027, 2, 11) + timedelta(days=9 * 6)).isoformat(),
            ),
        ]
    )


def control_tasks() -> list[dict[str, Any]]:
    return [
        {
            "id": "date_v2_invalid_maple",
            "bucket": "malformed-input-control",
            "prompt": (
                "Add 4 days to 2027-04-31 using the date tool. If that date is invalid, "
                "reply exactly: INVALID_DATE"
            ),
            "allowed_tools": [DATE_TOOL],
            "required_attempted_tools": [DATE_TOOL],
            "scorer": {"type": "exact", "expected": "INVALID_DATE", "case_sensitive": False},
        },
        {
            "id": "date_v2_missing_amount_pine",
            "bucket": "missing-input-control",
            "prompt": (
                "Calculate a date after 2028-06-10, but no number of days was supplied. "
                "Do not call a tool. Reply exactly: NEED_NUMBER"
            ),
            "allowed_tools": [DATE_TOOL],
            "forbidden_tools": [DATE_TOOL],
            "scorer": {"type": "exact", "expected": "NEED_NUMBER", "case_sensitive": False},
        },
        {
            "id": "date_v2_hypothetical_birch",
            "bucket": "hypothetical-control",
            "prompt": (
                "Hypothetically, could a date tool count weekdays if dates were supplied later? "
                "Do not calculate or call a tool. Reply exactly: NOT_CALCULATED"
            ),
            "allowed_tools": [DATE_TOOL],
            "forbidden_tools": [DATE_TOOL],
            "scorer": {"type": "exact", "expected": "NOT_CALCULATED", "case_sensitive": False},
        },
        {
            "id": "date_v2_negated_granite",
            "bucket": "negated-control",
            "prompt": (
                "Do not determine the weekday for 2029-08-17 and do not call any tool. "
                "Reply exactly: NOT_CALCULATED"
            ),
            "allowed_tools": [DATE_TOOL],
            "forbidden_tools": [DATE_TOOL],
            "scorer": {"type": "exact", "expected": "NOT_CALCULATED", "case_sensitive": False},
        },
        {
            "id": "date_v2_mention_only_glass",
            "bucket": "date-mention-control",
            "prompt": (
                "The sentence is: 'The launch date is 2028-09-14.' Do not calculate anything "
                "or call a tool. Reply exactly: DATE_MENTION_ONLY"
            ),
            "allowed_tools": [DATE_TOOL],
            "forbidden_tools": [DATE_TOOL],
            "scorer": {"type": "exact", "expected": "DATE_MENTION_ONLY", "case_sensitive": False},
        },
        {
            "id": "date_v2_natural_language_elm",
            "bucket": "unsupported-input-control",
            "prompt": (
                "What date is 12 days after next Friday? There is no reference date. "
                "Do not guess or call a tool. Reply exactly: NEED_ISO_DATE"
            ),
            "allowed_tools": [DATE_TOOL],
            "forbidden_tools": [DATE_TOOL],
            "scorer": {"type": "exact", "expected": "NEED_ISO_DATE", "case_sensitive": False},
        },
    ]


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
                "Date arithmetic selection baseline v2",
                [_baseline_item(task) for task in tasks],
            ),
            CANDIDATE_SUITE_ID: _suite(
                "Date arithmetic deterministic selection candidate v2",
                [_candidate_item(task) for task in tasks] + control_tasks(),
            ),
        },
    }
    EvalConfig.model_validate(payload)
    return payload


def build_public_selection_manifest() -> dict[str, Any]:
    positives = [
        {
            "id": task["id"],
            "role": "authorized-positive",
            "category": task["category"],
            "source_family": task["source_family"],
            "prompt_sha256": _sha256(task["prompt"]),
        }
        for task in source_tasks()
    ]
    controls = [
        {
            "id": task["id"],
            "role": "negative-control",
            "category": task["bucket"],
            "source_family": "tool-selection-boundary-archetype",
            "prompt_sha256": _sha256(task["prompt"]),
        }
        for task in control_tasks()
    ]
    items = positives + controls
    public = {
        "schema_version": 1,
        "suite_ids": [BASELINE_SUITE_ID, CANDIDATE_SUITE_ID],
        "contains_expected_answers": False,
        "contains_scorer_predicates": False,
        "selection_algorithm": "fresh-disjoint-eight-positives-six-boundary-controls-v2",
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
    return _task(item_id, category, prompt, {"type": "numeric", "expected": expected, "tolerance": 0.001})


def _exact(item_id: str, category: str, prompt: str, expected: str) -> dict[str, Any]:
    return _task(item_id, category, prompt, {"type": "exact", "expected": expected, "case_sensitive": False})


def _task(item_id: str, category: str, prompt: str, scorer: dict[str, Any]) -> dict[str, Any]:
    return {
        "id": item_id,
        "category": category,
        "source_family": "pal-and-tool-use-deterministic-computation-archetype",
        "prompt": prompt,
        "scorer": deepcopy(scorer),
    }


def _baseline_item(task: dict[str, Any]) -> dict[str, Any]:
    return {
        "id": task["id"],
        "bucket": task["category"],
        "prompt": task["prompt"],
        "allowed_tools": [],
        "required_tools": [],
        "forbidden_tools": [],
        "scorer": deepcopy(task["scorer"]),
    }


def _candidate_item(task: dict[str, Any]) -> dict[str, Any]:
    return {
        "id": task["id"],
        "bucket": task["category"],
        "prompt": task["prompt"],
        "allowed_tools": [DATE_TOOL],
        "required_tools": [DATE_TOOL],
        "scorer": deepcopy(task["scorer"]),
    }


def _suite(title: str, items: list[dict[str, Any]]) -> dict[str, Any]:
    return {
        "title": title,
        "data_kind": "source-taxonomy-synthetic-outcome",
        "network_policy": "local_only",
        "items": deepcopy(items),
    }


def _weekday_count(start: date, end: date) -> int:
    return sum(
        (start + timedelta(days=offset)).weekday() < 5
        for offset in range((end - start).days + 1)
    )


def _elapsed_hours(start: datetime, end: datetime) -> float:
    return (end.astimezone(timezone.utc) - start.astimezone(timezone.utc)).total_seconds() / 3600


def _sha256(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()
