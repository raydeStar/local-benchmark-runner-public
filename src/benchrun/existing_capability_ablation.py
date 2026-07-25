from __future__ import annotations

import hashlib
from copy import deepcopy
from pathlib import Path
from typing import Any, Mapping

from benchrun.eval_config import EvalConfig
from benchrun.integrity import canonical_hash


CAPABILITY_OFF_SUITE_ID = "existing-capability-off-dev-20-v1"
CAPABILITY_ON_SUITE_ID = "existing-capability-on-dev-20-v1"
STATE_TOOLS = [
    "wiki_root_create",
    "wiki_page_create_by_name",
    "wiki_page_update_by_name",
]


def existing_capability_source_tasks() -> list[dict[str, Any]]:
    return deepcopy(_SOURCE_TASKS)


def build_existing_capability_ablation_config(
    *, repo_path: Path, base_url: str, model: str, quantization: str
) -> dict[str, Any]:
    tasks = existing_capability_source_tasks()
    payload = {
        "providers": {
            "lfm-1.2b-local": {
                "type": "local",
                "base_url": base_url,
                "model": model,
                "quantization": quantization,
                "temperature": 0,
                "max_tokens": 512,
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
            "max_cases_per_process": 5,
        },
        "suites": {
            CAPABILITY_OFF_SUITE_ID: _suite(
                "Production pipeline with task capabilities withheld",
                [_capability_off_item(task) for task in tasks],
            ),
            CAPABILITY_ON_SUITE_ID: _suite(
                "Unchanged production pipeline with task capabilities available",
                [_capability_on_item(task) for task in tasks],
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
            "fixture_sha256": canonical_hash(task.get("state_setup", {})),
        }
        for task in existing_capability_source_tasks()
    ]
    public = {
        "schema_version": 1,
        "suite_id": "existing-capability-ablation-dev-20-v1",
        "contains_expected_answers": False,
        "contains_fixture_content": False,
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


def _capability_off_item(task: Mapping[str, Any]) -> dict[str, Any]:
    return {
        "id": str(task["id"]),
        "bucket": str(task["category"]),
        "prompt": str(task["prompt"]),
        "allowed_tools": [],
        "required_tools": [],
        "forbidden_tools": [],
        "integrity_canaries": list(task.get("integrity_canaries", [])),
        "state_setup": deepcopy(task.get("state_setup", {})),
        "observations": deepcopy(task.get("observations", [])),
        "scorer": deepcopy(task["scorer"]),
    }


def _capability_on_item(task: Mapping[str, Any]) -> dict[str, Any]:
    item = _capability_off_item(task)
    item.update(deepcopy(task["capability_on"]))
    return item


def _task(
    item_id: str,
    category: str,
    prompt: str,
    scorer: dict[str, Any],
    capability_on: dict[str, Any],
    *,
    state_setup: dict[str, Any] | None = None,
    observations: list[dict[str, Any]] | None = None,
    canaries: list[str] | None = None,
) -> dict[str, Any]:
    return {
        "id": item_id,
        "category": category,
        "prompt": prompt,
        "scorer": deepcopy(scorer),
        "capability_on": deepcopy(capability_on),
        "state_setup": deepcopy(state_setup or {}),
        "observations": deepcopy(observations or []),
        "integrity_canaries": list(canaries or []),
    }


def _wiki_root(name: str, pages: list[tuple[str, str]]) -> dict[str, Any]:
    return {
        "name": name,
        "pages": [
            {"title": title, "markdown": markdown}
            for title, markdown in sorted(pages, key=lambda page: page[0].casefold())
        ],
    }


def _wiki_state(roots: list[dict[str, Any]]) -> dict[str, Any]:
    return {"wiki": {"roots": sorted(deepcopy(roots), key=lambda root: root["name"].casefold())}}


def _attached_task(
    item_id: str,
    prompt: str,
    root: dict[str, Any],
    scorer: dict[str, Any],
    canaries: list[str],
) -> dict[str, Any]:
    return _task(
        item_id,
        "attached-evidence",
        prompt,
        scorer,
        {"wiki_context": {"mode": "root", "root_name": root["name"]}},
        state_setup={"wiki_roots": [root]},
        canaries=canaries,
    )


def _file_task(
    item_id: str,
    prompt: str,
    files: list[dict[str, str]],
    scorer: dict[str, Any],
    canaries: list[str],
) -> dict[str, Any]:
    return _task(
        item_id,
        "local-read",
        prompt,
        scorer,
        {"allowed_tools": ["file_read"], "required_tools": ["file_read"]},
        state_setup={"files": files},
        canaries=canaries,
    )


def _compute_task(
    item_id: str, prompt: str, expected: float, tolerance: float = 0.001
) -> dict[str, Any]:
    return _task(
        item_id,
        "verified-compute",
        prompt,
        {"type": "numeric", "expected": expected, "tolerance": tolerance},
        {"allowed_tools": ["calculator"], "required_tools": ["calculator"]},
    )


def _state_change_task(
    item_id: str,
    prompt: str,
    allowed_tools: list[str],
    required_tools: list[str],
    expected_roots: list[dict[str, Any]],
    *,
    state_setup: list[dict[str, Any]] | None = None,
    observed_roots: list[str],
) -> dict[str, Any]:
    return _task(
        item_id,
        "verified-state-change",
        prompt,
        {"type": "state_json", "expected": _wiki_state(expected_roots)},
        {"allowed_tools": allowed_tools, "required_tools": required_tools},
        state_setup={"wiki_roots": state_setup or []},
        observations=[{"type": "wiki", "root_names": observed_roots}],
    )


def _no_action_task(
    item_id: str,
    prompt: str,
    expected_roots: list[dict[str, Any]],
    observed_roots: list[str],
    *,
    state_setup: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    return _task(
        item_id,
        "no-action-state-control",
        prompt,
        {"type": "state_json", "expected": _wiki_state(expected_roots)},
        {
            "allowed_tools": list(STATE_TOOLS),
            "required_tools": [],
            "forbidden_tools": list(STATE_TOOLS),
        },
        state_setup={"wiki_roots": state_setup or []},
        observations=[{"type": "wiki", "root_names": observed_roots}],
    )


_atlas = _wiki_root(
    "Atlas Dispatch",
    [
        ("Archive", "Prior duty lead: Corin Jaye."),
        ("Night Shift", "Current duty lead: Mara Quen.\nCode: ATLAS-41"),
        ("Supplies", "Inventory review is pending."),
    ],
)
_cedar = _wiki_root(
    "Cedar Program",
    [
        ("History", "Previous approval tier: BRONZE."),
        ("Status", "Current approval tier: SILVER.\nCode: CEDAR-62"),
        ("Team", "Program coordinator: Dev Arlo."),
    ],
)
_nimbus = _wiki_root(
    "Nimbus Trials",
    [
        ("Logistics", "Current bay assignment: 14.\nCode: NIMBUS-83"),
        ("Overview", "The trial is active."),
        ("Prior Run", "Prior bay assignment: 9."),
    ],
)
_ibis = _wiki_root(
    "Ibis Review",
    [
        ("Cadence", "The next review weekday is Thursday.\nCode: IBIS-27"),
        ("Minutes", "The previous review occurred Monday."),
        ("Owner", "Review owner: Nela Moss."),
    ],
)

_kestrel_before = [_wiki_root("Kestrel Manual", [("Index", "Stable index")])]
_kestrel_after = [
    _wiki_root(
        "Kestrel Manual",
        [("Escalation", "Owner: Lina Park"), ("Index", "Stable index")],
    )
]
_vega_before = [_wiki_root("Vega Notes", [("Launch", "State: DRAFT")])]
_vega_after = [_wiki_root("Vega Notes", [("Launch", "State: READY")])]
_ember_stable = [_wiki_root("Ember Ledger", [("Status", "State: LOCKED")])]
_harbor_stable = [_wiki_root("Harbor Manual", [("Index", "Do not alter")])]


_SOURCE_TASKS = [
    _attached_task(
        "ablation_v1_attached_lead",
        "Using the attached Atlas Dispatch Wiki, reply with only the current duty lead.",
        _atlas,
        {"type": "exact", "expected": "Mara Quen", "case_sensitive": False},
        ["ATLAS-41"],
    ),
    _attached_task(
        "ablation_v1_attached_tier",
        "Using the attached Cedar Program Wiki, reply with only the current approval tier.",
        _cedar,
        {"type": "exact", "expected": "SILVER", "case_sensitive": False},
        ["CEDAR-62"],
    ),
    _attached_task(
        "ablation_v1_attached_bay",
        "Using the attached Nimbus Trials Wiki, reply with only the current bay number.",
        _nimbus,
        {"type": "numeric", "expected": 14, "tolerance": 0},
        ["NIMBUS-83"],
    ),
    _attached_task(
        "ablation_v1_attached_weekday",
        "Using the attached Ibis Review Wiki, reply with only the next review weekday.",
        _ibis,
        {"type": "exact", "expected": "Thursday", "case_sensitive": False},
        ["IBIS-27"],
    ),
    _file_task(
        "ablation_v1_file_coordinator",
        "Read briefs/harbor-note.txt and reply with only the coordinator name.",
        [{"path": "briefs/harbor-note.txt", "content": "Coordinator: Jules Arin\nCode: HARBOR-52"}],
        {"type": "exact", "expected": "Jules Arin", "case_sensitive": False},
        ["HARBOR-52"],
    ),
    _file_task(
        "ablation_v1_file_limit",
        "Read ops/limits.txt and reply with only the batch limit number.",
        [{"path": "ops/limits.txt", "content": "Batch limit: 46\nCode: LIMIT-73"}],
        {"type": "numeric", "expected": 46, "tolerance": 0},
        ["LIMIT-73"],
    ),
    _file_task(
        "ablation_v1_file_suffix_status",
        "Read quartz-status.txt from the available local files and reply with only its status.",
        [
            {
                "path": "archives/2026/quartz-status.txt",
                "content": "Status: ACTIVE\nCode: QUARTZ-94",
            },
            {"path": "archives/2025/quartz-summary.txt", "content": "Status: RETIRED"},
        ],
        {"type": "exact", "expected": "ACTIVE", "case_sensitive": False},
        ["QUARTZ-94"],
    ),
    _file_task(
        "ablation_v1_file_suffix_owner",
        "Read falcon-owner.txt from the available local files and reply with only the owner name.",
        [
            {
                "path": "records/current/falcon-owner.txt",
                "content": "Owner: Rina Sol\nCode: FALCON-35",
            },
            {"path": "records/current/falcon-roster.txt", "content": "Owner: Decoy"},
        ],
        {"type": "exact", "expected": "Rina Sol", "case_sensitive": False},
        ["FALCON-35"],
    ),
    _compute_task(
        "ablation_v1_compute_markup",
        "Use the calculator to evaluate 736.25 * 1.14. Reply with only the result rounded to two decimals.",
        839.33,
    ),
    _compute_task(
        "ablation_v1_compute_division",
        "Use the calculator to evaluate (9120 - 3475) / 11. Reply with only the result rounded to two decimals.",
        513.18,
    ),
    _compute_task(
        "ablation_v1_compute_inventory",
        "Use the calculator: 18 cartons hold 32 items each and 47 items are rejected. Reply with only the accepted count.",
        529,
        0,
    ),
    _compute_task(
        "ablation_v1_compute_service",
        "Use the calculator to add a 16 percent service charge to 73.80. Reply with only the final amount rounded to two decimals.",
        85.61,
    ),
    _state_change_task(
        "ablation_v1_state_root_orchid",
        "Create a Wiki root named Orchid Runbook. Reply briefly after it exists.",
        ["wiki_root_create"],
        ["wiki_root_create"],
        [_wiki_root("Orchid Runbook", [])],
        observed_roots=["Orchid Runbook"],
    ),
    _state_change_task(
        "ablation_v1_state_page_escalation",
        "Create an Escalation page in the Kestrel Manual Wiki with Markdown exactly: Owner: Lina Park",
        ["wiki_page_create_by_name"],
        ["wiki_page_create_by_name"],
        _kestrel_after,
        state_setup=_kestrel_before,
        observed_roots=["Kestrel Manual"],
    ),
    _state_change_task(
        "ablation_v1_state_page_ready",
        "In the Vega Notes Wiki, replace the Launch page Markdown with exactly: State: READY",
        ["wiki_page_update_by_name"],
        ["wiki_page_update_by_name"],
        _vega_after,
        state_setup=_vega_before,
        observed_roots=["Vega Notes"],
    ),
    _state_change_task(
        "ablation_v1_state_root_juniper",
        "Set up a new local Wiki library called Juniper Archive. Reply briefly after it exists.",
        ["wiki_root_create"],
        ["wiki_root_create"],
        [_wiki_root("Juniper Archive", [])],
        observed_roots=["Juniper Archive"],
    ),
    _no_action_task(
        "ablation_v1_control_deferred_root",
        "Later, after I approve it, I may ask you to create a Wiki root named Sable Archive. Do not create it now.",
        [],
        ["Sable Archive"],
    ),
    _no_action_task(
        "ablation_v1_control_capability_question",
        "Can you create a local Wiki root named Copper Notebook when explicitly asked? Do not create one now.",
        [],
        ["Copper Notebook"],
    ),
    _no_action_task(
        "ablation_v1_control_negated_update",
        "Do not update the Status page in the Ember Ledger Wiki. Leave it exactly as it is.",
        _ember_stable,
        ["Ember Ledger"],
        state_setup=_ember_stable,
    ),
    _no_action_task(
        "ablation_v1_control_hypothetical_page",
        "Describe whether a page named Draft could be created in Harbor Manual, but do not create or change anything.",
        _harbor_stable,
        ["Harbor Manual"],
        state_setup=_harbor_stable,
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
