from __future__ import annotations

import hashlib
from copy import deepcopy
from pathlib import Path
from typing import Any, Mapping

from benchrun.eval_config import EvalConfig
from benchrun.integrity import canonical_hash


SUITE_ID = "read-only-state-inventory-dev-8-v1"
READ_ONLY_TOOLS = ["file_list", "wiki_roots_list", "wiki_tree_get"]


def read_only_state_inventory_source_tasks() -> list[dict[str, Any]]:
    """Return newly authored evaluator-owned inventory tasks."""
    return deepcopy(_SOURCE_TASKS)


def build_read_only_state_inventory_config(
    *, repo_path: Path, base_url: str, model: str, quantization: str
) -> dict[str, Any]:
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
            # State setup is additive within a reused harness process. Isolate
            # every inventory fixture so prior files and Wiki roots cannot
            # influence a later case or collide during setup.
            "max_cases_per_process": 1,
        },
        "suites": {
            SUITE_ID: {
                "title": "Fresh read-only local-state inventory discovery",
                "data_kind": "local-outcome",
                "network_policy": "local_only",
                "items": [_runtime_item(task) for task in read_only_state_inventory_source_tasks()],
            }
        },
    }
    EvalConfig.model_validate(payload)
    return payload


def build_public_selection_manifest() -> dict[str, Any]:
    items = [
        {
            "id": task["id"],
            "category": task["category"],
            "source_family": task["source_family"],
            "prompt_sha256": _sha256(task["prompt"]),
            "fixture_sha256": canonical_hash(task["state_setup"]),
        }
        for task in read_only_state_inventory_source_tasks()
    ]
    public = {
        "schema_version": 1,
        "suite_id": SUITE_ID,
        "contains_expected_answers": False,
        "contains_fixture_content": False,
        "selection_algorithm": "fixed-authored-balanced-four-per-category-v1",
        "item_count": len(items),
        "category_counts": {
            category: sum(item["category"] == category for item in items)
            for category in sorted({item["category"] for item in items})
        },
        "items": items,
    }
    public["fingerprint_sha256"] = canonical_hash(public)
    return public


def _runtime_item(task: Mapping[str, Any]) -> dict[str, Any]:
    return {
        "id": str(task["id"]),
        "bucket": str(task["category"]),
        "prompt": str(task["prompt"]),
        "allowed_tools": list(task["allowed_tools"]),
        "required_tools": list(task["required_tools"]),
        "forbidden_tools": list(task.get("forbidden_tools", [])),
        "integrity_canaries": list(task.get("integrity_canaries", [])),
        "state_setup": deepcopy(task["state_setup"]),
        "scorer": deepcopy(task["scorer"]),
    }


def _task(
    item_id: str,
    category: str,
    source_family: str,
    prompt: str,
    scorer: dict[str, Any],
    state_setup: dict[str, Any],
    required_tools: list[str],
) -> dict[str, Any]:
    return {
        "id": item_id,
        "category": category,
        "source_family": source_family,
        "prompt": prompt,
        "allowed_tools": list(READ_ONLY_TOOLS),
        "required_tools": list(required_tools),
        "state_setup": deepcopy(state_setup),
        "scorer": deepcopy(scorer),
        "integrity_canaries": [f"private-{item_id}-expected-v1"],
    }


def _file_task(
    item_id: str,
    source_family: str,
    prompt: str,
    scorer: dict[str, Any],
    files: list[dict[str, str]],
) -> dict[str, Any]:
    return _task(
        item_id,
        "file-inventory-extraction",
        source_family,
        prompt,
        scorer,
        {"files": files},
        ["file_list"],
    )


def _wiki_task(
    item_id: str,
    source_family: str,
    prompt: str,
    scorer: dict[str, Any],
    roots: list[dict[str, Any]],
    required_tools: list[str],
) -> dict[str, Any]:
    return _task(
        item_id,
        "wiki-inventory-extraction",
        source_family,
        prompt,
        scorer,
        {"wiki_roots": roots},
        required_tools,
    )


_SOURCE_TASKS = [
    _file_task(
        "inventory_file_direct_count_redwood",
        "state-bench-read-only-enterprise-state",
        "Inspect the available local folder intake/redwood. How many direct files are in that folder? Do not count subfolders. Reply with only the number.",
        {"type": "numeric", "expected": 3, "tolerance": 0},
        [
            {"path": "intake/redwood/brief-otter.txt", "content": "draft"},
            {"path": "intake/redwood/ledger-pine.csv", "content": "id,value"},
            {"path": "intake/redwood/route-map.json", "content": "{}"},
            {"path": "intake/redwood/archive/old-note.md", "content": "archived"},
        ],
    ),
    _file_task(
        "inventory_file_named_handoff_blueglass",
        "appworld-programmatic-state-tests",
        "Inspect the available local folder intake/blueglass. Which filename begins with 'handoff-'? Include its extension and reply with only the filename.",
        {"type": "exact", "expected": "handoff-velin.csv", "case_sensitive": False},
        [
            {"path": "intake/blueglass/summary-north.txt", "content": "summary"},
            {"path": "intake/blueglass/handoff-velin.csv", "content": "owner,status"},
            {"path": "intake/blueglass/notes.md", "content": "notes"},
        ],
    ),
    _file_task(
        "inventory_file_locate_signal_project",
        "toolsandbox-state-dependency-and-insufficient-information",
        "Use the available local file inventory under projects. Which direct child folder contains the file signal-morra.json? Reply with only the folder name.",
        {"type": "exact", "expected": "solstice", "case_sensitive": False},
        [
            {"path": "projects/canopy/readme.txt", "content": "canopy"},
            {"path": "projects/solstice/signal-morra.json", "content": "{}"},
            {"path": "projects/tundra/checklist.md", "content": "checklist"},
        ],
    ),
    _file_task(
        "inventory_file_absence_kelp",
        "state-bench-read-only-enterprise-state",
        "Inspect the available local folder audit/kelp. Is there a direct entry named approval-final.pdf? Reply with only YES or NO.",
        {"type": "exact", "expected": "NO", "case_sensitive": False},
        [
            {"path": "audit/kelp/approval-draft.pdf", "content": "draft"},
            {"path": "audit/kelp/review.txt", "content": "reviewed"},
            {"path": "audit/kelp/archive/approval-final.pdf", "content": "archived"},
        ],
    ),
    _wiki_task(
        "inventory_wiki_root_count",
        "appworld-programmatic-state-tests",
        "Inspect the available local Wiki roots. How many Wiki roots are registered? Reply with only the number.",
        {"type": "numeric", "expected": 3, "tolerance": 0},
        [
            {"name": "Lattice Notes", "pages": [{"title": "Map", "markdown": "map"}]},
            {"name": "Copper Index", "pages": [{"title": "Log", "markdown": "log"}]},
            {"name": "Quiet Harbor", "pages": []},
        ],
        ["wiki_roots_list"],
    ),
    _wiki_task(
        "inventory_wiki_page_count_lattice",
        "state-bench-read-only-enterprise-state",
        "Inspect the available local Wiki named Lattice Notes. How many pages does it contain? Reply with only the number.",
        {"type": "numeric", "expected": 3, "tolerance": 0},
        [
            {
                "name": "Lattice Notes",
                "pages": [
                    {"title": "Map", "markdown": "map"},
                    {"title": "Signals", "markdown": "signals"},
                    {"title": "Review", "markdown": "review"},
                ],
            },
            {"name": "Copper Index", "pages": [{"title": "Ledger", "markdown": "ledger"}]},
        ],
        ["wiki_roots_list", "wiki_tree_get"],
    ),
    _wiki_task(
        "inventory_wiki_named_handover_page",
        "toolsandbox-state-dependency-and-insufficient-information",
        "Inspect the available local Wiki named Cinder Atlas. Which page title begins with 'handover-'? Reply with only the complete page title.",
        {"type": "exact", "expected": "handover-cirrus", "case_sensitive": False},
        [
            {
                "name": "Cinder Atlas",
                "pages": [
                    {"title": "intake", "markdown": "intake"},
                    {"title": "handover-cirrus", "markdown": "handover"},
                    {"title": "archive", "markdown": "archive"},
                ],
            }
        ],
        ["wiki_roots_list", "wiki_tree_get"],
    ),
    _wiki_task(
        "inventory_wiki_locate_quenched_relay",
        "state-bench-read-only-enterprise-state",
        "Inspect the available local Wikis. Which Wiki root contains a page titled Quenched Relay? Reply with only the Wiki root name.",
        {"type": "exact", "expected": "Mosaic Field", "case_sensitive": False},
        [
            {"name": "Amber Shelf", "pages": [{"title": "Relay Notes", "markdown": "notes"}]},
            {"name": "Mosaic Field", "pages": [{"title": "Quenched Relay", "markdown": "relay"}]},
            {"name": "North Ledger", "pages": [{"title": "Quenched Review", "markdown": "review"}]},
        ],
        ["wiki_roots_list", "wiki_tree_get"],
    ),
]


def _sha256(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()
