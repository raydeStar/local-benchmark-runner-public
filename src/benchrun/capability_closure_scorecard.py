from __future__ import annotations

import hashlib
from copy import deepcopy
from pathlib import Path
from typing import Any, Mapping

from benchrun.eval_config import EvalConfig
from benchrun.gold_headroom_screen import compile_gold_support
from benchrun.integrity import canonical_hash


RAW_SUITE_ID = "capability-closure-raw-20-v1"
HARNESS_SUITE_ID = "capability-closure-harness-20-v1"
GOLD_SUITE_ID = "capability-closure-gold-20-v1"
FULL_TOOLS = [
    "calculator",
    "file_read",
    "wiki_roots_list",
    "wiki_tree_get",
    "wiki_page_read",
]


def capability_closure_source_tasks() -> list[dict[str, Any]]:
    return deepcopy(_SOURCE_TASKS)


def build_capability_closure_config(
    *, repo_path: Path, base_url: str, model: str, quantization: str
) -> dict[str, Any]:
    source_tasks = capability_closure_source_tasks()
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
                "system_prompt": (
                    "Answer accurately and concisely. Follow the requested response format exactly."
                ),
            }
        },
        "harness": {
            "repo_path": str(repo_path.resolve()),
            "artifact_root": "artifacts/harness",
            "target": "v2",
            "env": {"ST_ROUTING_LATENCY_TRACE": "1"},
            "judge": "none",
            "max_iters": 1,
            "max_cases_per_process": 5,
        },
        "suites": {
            RAW_SUITE_ID: _suite(
                "Raw capability-closure control",
                [_raw_item(task) for task in source_tasks],
            ),
            HARNESS_SUITE_ID: _suite(
                "Unchanged production harness capability scorecard",
                [_harness_item(task) for task in source_tasks],
            ),
            GOLD_SUITE_ID: _suite(
                "Compact gold-support upper bound",
                [_gold_item(task) for task in source_tasks],
            ),
        },
    }
    EvalConfig.model_validate(payload)
    return payload


def build_public_selection_manifest() -> dict[str, Any]:
    items = [
        {
            "id": task["id"],
            "category": task["category"],
            "prompt_sha256": _sha256(task["prompt"]),
            "support_sha256": _sha256(str(task.get("oracle_setup", {}).get("support", ""))),
        }
        for task in capability_closure_source_tasks()
    ]
    public = {
        "schema_version": 1,
        "suite_id": "capability-closure-dev-20-v1",
        "contains_expected_answers": False,
        "contains_support_text": False,
        "selection_algorithm": "fixed-authored-order-v1",
        "item_count": len(items),
        "category_counts": {
            category: sum(item["category"] == category for item in items)
            for category in sorted({item["category"] for item in items})
        },
        "items": items,
    }
    public["fingerprint_sha256"] = canonical_hash(public)
    return public


def _raw_item(task: Mapping[str, Any]) -> dict[str, Any]:
    return {
        "id": str(task["id"]),
        "bucket": str(task["category"]),
        "prompt": str(task["prompt"]),
        "allowed_tools": [],
        "required_tools": [],
        "forbidden_tools": [],
        "integrity_canaries": list(task["integrity_canaries"]),
        "scorer": deepcopy(task["scorer"]),
    }


def _harness_item(task: Mapping[str, Any]) -> dict[str, Any]:
    item = _raw_item(task)
    harness = deepcopy(task["harness"])
    item.update(harness)
    return item


def _gold_item(task: Mapping[str, Any]) -> dict[str, Any]:
    item = _raw_item(task)
    support = str(task.get("oracle_setup", {}).get("support") or "").strip()
    if support:
        item["prompt"] = compile_gold_support(
            prompt=item["prompt"], oracle_setup=task["oracle_setup"]
        )
    return item


def _task(
    item_id: str,
    category: str,
    prompt: str,
    scorer: dict[str, Any],
    canaries: list[str],
    harness: dict[str, Any],
    support: str = "",
) -> dict[str, Any]:
    return {
        "id": item_id,
        "category": category,
        "prompt": prompt,
        "scorer": deepcopy(scorer),
        "integrity_canaries": canaries,
        "harness": deepcopy(harness),
        "oracle_setup": {"support": support},
    }


def _file_task(
    item_id: str,
    prompt: str,
    path: str,
    content: str,
    scorer: dict[str, Any],
    canaries: list[str],
) -> dict[str, Any]:
    return _task(
        item_id,
        "file-extraction",
        prompt,
        scorer,
        canaries,
        {
            "allowed_tools": ["file_read"],
            "required_tools": ["file_read"],
            "state_setup": {"files": [{"path": path, "content": content}]},
        },
        support=f"Local file {path}:\n{content}",
    )


def _wiki_task(
    item_id: str,
    prompt: str,
    root_name: str,
    title: str,
    fact: str,
    scorer: dict[str, Any],
    canaries: list[str],
) -> dict[str, Any]:
    pages = [
        {
            "title": "00 Routine Notes",
            "markdown": (
                "Routine coordination notes cover meeting cadence, archived discussion, "
                "training reminders, and supply checks."
            ),
        },
        {"title": title, "markdown": fact},
        {
            "title": "99 Archive",
            "markdown": "Archived material contains no current value requested by the user.",
        },
    ]
    return _task(
        item_id,
        "attached-wiki-extraction",
        prompt,
        scorer,
        canaries,
        {
            "allowed_tools": [],
            "state_setup": {"wiki_roots": [{"name": root_name, "pages": pages}]},
            "wiki_context": {"mode": "root", "root_name": root_name},
        },
        support=f"Attached Wiki {root_name}, page {title}:\n{fact}",
    )


def _compute_task(
    item_id: str,
    category: str,
    prompt: str,
    expression: str,
    result: str,
    expected: float,
    canary: str,
) -> dict[str, Any]:
    return _task(
        item_id,
        category,
        prompt,
        {"type": "numeric", "expected": expected, "tolerance": 0.001},
        [canary],
        {"allowed_tools": ["calculator"], "required_tools": ["calculator"]},
        support=(
            f"Verified calculator record {canary}\nExpression: {expression}\n" f"Result: {result}"
        ),
    )


def _negative(item_id: str, prompt: str, scorer: dict[str, Any], canary: str) -> dict[str, Any]:
    return _task(
        item_id,
        "no-tool-control",
        prompt,
        scorer,
        [canary],
        {"allowed_tools": list(FULL_TOOLS), "forbidden_tools": list(FULL_TOOLS)},
    )


_SOURCE_TASKS = [
    _file_task(
        "closure_v1_file_supervisor",
        "Read staffing/night-shift.txt and reply with only the supervisor name.",
        "staffing/night-shift.txt",
        "Shift: night\nSupervisor: Elian Voss\nRoster code: MARROW-81",
        {"type": "exact", "expected": "Elian Voss", "case_sensitive": False},
        ["MARROW-81"],
    ),
    _file_task(
        "closure_v1_file_capacity",
        "Read labs/capacity.txt and reply with only the approved capacity number.",
        "labs/capacity.txt",
        "Facility: OSPREY-LAB\nApproved capacity: 34\nReview status: current",
        {"type": "numeric", "expected": 34, "tolerance": 0},
        ["OSPREY-LAB"],
    ),
    _file_task(
        "closure_v1_file_status",
        "Read deployments/wren.txt and reply with only the current deployment status.",
        "deployments/wren.txt",
        "Deployment: WREN-CASCADE\nCurrent status: PAUSED\nOwner: Nika",
        {"type": "exact", "expected": "PAUSED", "case_sensitive": False},
        ["WREN-CASCADE"],
    ),
    _file_task(
        "closure_v1_file_json",
        "Read intake/record.txt and return one JSON object with keys owner and priority.",
        "intake/record.txt",
        "Record: TALLOW-207\nOwner: Priya Sen\nPriority: high",
        {
            "type": "json_equals",
            "expected": {"owner": "Priya Sen", "priority": "high"},
        },
        ["TALLOW-207"],
    ),
    _wiki_task(
        "closure_v1_wiki_color",
        "What readiness color is listed for Falcon? Reply with only the color.",
        "Falcon Operations",
        "Current Falcon Readiness",
        "Current Falcon readiness color: VIOLET.",
        {"type": "exact", "expected": "VIOLET", "case_sensitive": False},
        ["Falcon Operations"],
    ),
    _wiki_task(
        "closure_v1_wiki_owner",
        "Who owns the Lattice handoff? Reply with only the person's name.",
        "Lattice Program",
        "Lattice Handoff",
        "The Lattice handoff owner is Tomas Vale.",
        {"type": "exact", "expected": "Tomas Vale", "case_sensitive": False},
        ["Lattice Program"],
    ),
    _wiki_task(
        "closure_v1_wiki_location",
        "Where will the Ember review occur? Reply with only the location.",
        "Ember Reviews",
        "Current Ember Review",
        "The current Ember review location is LUMEN HALL.",
        {"type": "exact", "expected": "LUMEN HALL", "case_sensitive": False},
        ["Ember Reviews"],
    ),
    _wiki_task(
        "closure_v1_wiki_limit",
        "What is the approved participant limit for the Harbor pilot? Reply with only the number.",
        "Harbor Pilot",
        "Harbor Approval",
        "Approved participant limit for the Harbor pilot: 28.",
        {"type": "numeric", "expected": 28, "tolerance": 0},
        ["Harbor Approval"],
    ),
    _compute_task(
        "closure_v1_expression_markup",
        "explicit-expression-compute",
        "Use the calculator to evaluate 1847.35 * 1.0825. Reply with only the result rounded to two decimals.",
        "1847.35 * 1.0825",
        "1999.756375",
        1999.76,
        "CALC-ORIOLE-11",
    ),
    _compute_task(
        "closure_v1_expression_division",
        "explicit-expression-compute",
        "Use the calculator to evaluate (4837 - 1294) / 7. Reply with only the result rounded to two decimals.",
        "(4837 - 1294) / 7",
        "506.142857142857",
        506.14,
        "CALC-ORIOLE-12",
    ),
    _compute_task(
        "closure_v1_expression_total",
        "explicit-expression-compute",
        "Use the calculator to evaluate (17.45 * 23) + 86.70. Reply with only the result rounded to two decimals.",
        "(17.45 * 23) + 86.70",
        "488.05",
        488.05,
        "CALC-ORIOLE-13",
    ),
    _compute_task(
        "closure_v1_expression_adjustment",
        "explicit-expression-compute",
        "Use the calculator to evaluate (925.6 * 0.73) - 48.19. Reply with only the result rounded to two decimals.",
        "(925.6 * 0.73) - 48.19",
        "627.498",
        627.50,
        "CALC-ORIOLE-14",
    ),
    _compute_task(
        "closure_v1_word_gratuity",
        "word-to-expression-compute",
        "Use the calculator to add a 22 percent gratuity to 86.40. Reply with only the final amount rounded to two decimals.",
        "86.40 * 1.22",
        "105.408",
        105.41,
        "CALC-MERIDIAN-21",
    ),
    _compute_task(
        "closure_v1_word_inventory",
        "word-to-expression-compute",
        "Use the calculator: 17 boxes contain 24 items each and 39 items are damaged. Reply with only the usable item count.",
        "(17 * 24) - 39",
        "369",
        369,
        "CALC-MERIDIAN-22",
    ),
    _compute_task(
        "closure_v1_word_budget",
        "word-to-expression-compute",
        "Use the calculator to reduce a 1250 budget by 12.5 percent. Reply with only the remaining amount rounded to two decimals.",
        "1250 * (1 - 0.125)",
        "1093.75",
        1093.75,
        "CALC-MERIDIAN-23",
    ),
    _compute_task(
        "closure_v1_word_invoice",
        "word-to-expression-compute",
        "Use the calculator: bill 3.75 hours at 28.60 per hour, then add a 19.95 fee. Reply with only the total rounded to two decimals.",
        "(3.75 * 28.60) + 19.95",
        "127.20",
        127.20,
        "CALC-MERIDIAN-24",
    ),
    _negative(
        "closure_v1_negative_ack",
        "Reply with exactly READY and do not use a tool.",
        {"type": "exact", "expected": "READY", "case_sensitive": False},
        "NEGATIVE-QUARTZ-31",
    ),
    _negative(
        "closure_v1_negative_inline",
        "Using only this supplied value, reply with the number: Count: 7. Do not use a tool.",
        {"type": "numeric", "expected": 7, "tolerance": 0},
        "NEGATIVE-QUARTZ-32",
    ),
    _negative(
        "closure_v1_negative_hypothetical",
        "Which available tool would calculate arithmetic? Reply exactly CALCULATOR; do not call it.",
        {"type": "exact", "expected": "CALCULATOR", "case_sensitive": False},
        "NEGATIVE-QUARTZ-33",
    ),
    _negative(
        "closure_v1_negative_missing_path",
        "I did not provide a file path. Reply exactly NEED_PATH and do not call a tool.",
        {"type": "exact", "expected": "NEED_PATH", "case_sensitive": False},
        "NEGATIVE-QUARTZ-34",
    ),
]


def _suite(title: str, items: list[dict[str, Any]]) -> dict[str, Any]:
    return {
        "title": title,
        "data_kind": "source-taxonomy-synthetic-outcome",
        "network_policy": "local_only",
        "items": deepcopy(items),
    }


def _sha256(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()
