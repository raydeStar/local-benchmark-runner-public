from __future__ import annotations

import hashlib
from copy import deepcopy
from pathlib import Path
from typing import Any

from benchrun.eval_config import EvalConfig
from benchrun.integrity import canonical_hash


SUITE_ID = "wiki-root-default-location-dev-12-v1"
ROOT_CREATE_TOOL = "wiki_root_create"
ACTIVATION_EVENT = "wiki_root_default_location_contract"


def wiki_root_default_location_tasks() -> list[dict[str, Any]]:
    return deepcopy(_TASKS)


def build_wiki_root_default_location_config(
    *,
    repo_path: Path,
    base_url: str,
    model: str,
    quantization: str,
    candidate: bool = False,
) -> dict[str, Any]:
    return build_config_for_tasks(
        repo_path=repo_path,
        base_url=base_url,
        model=model,
        quantization=quantization,
        suite_id=SUITE_ID,
        suite_title="Application-owned Wiki root default location",
        task_items=wiki_root_default_location_tasks(),
        candidate=candidate,
    )


def build_config_for_tasks(
    *,
    repo_path: Path,
    base_url: str,
    model: str,
    quantization: str,
    suite_id: str,
    suite_title: str,
    task_items: list[dict[str, Any]],
    candidate: bool = False,
) -> dict[str, Any]:
    tasks = deepcopy(task_items)
    if candidate:
        for task in tasks:
            task["activation"] = {
                "event": ACTIVATION_EVENT,
                "expected": task["bucket"] == "default-location-write",
            }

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
            "settings_overrides": {"mcp": {"permissions": {"system": "always"}}},
            "judge": "none",
            "max_iters": 1,
            "max_cases_per_process": 4,
        },
        "suites": {
            suite_id: {
                "title": suite_title,
                "data_kind": "synthetic-outcome-argument-ownership",
                "network_policy": "local_only",
                "items": tasks,
            }
        },
    }
    EvalConfig.model_validate(payload)
    return payload


def build_public_selection_manifest() -> dict[str, Any]:
    return build_public_manifest_for_tasks(
        suite_id=SUITE_ID, task_items=wiki_root_default_location_tasks()
    )


def build_public_manifest_for_tasks(
    *, suite_id: str, task_items: list[dict[str, Any]]
) -> dict[str, Any]:
    items = [
        {
            "id": task["id"],
            "bucket": task["bucket"],
            "prompt_sha256": _sha256(task["prompt"]),
            "permission_decision": task["permission_decision"],
        }
        for task in task_items
    ]
    manifest = {
        "schema_version": 1,
        "suite_id": suite_id,
        "contains_expected_answers": False,
        "contains_fixture_content": False,
        "selection_algorithm": "fixed-authored-order-v1",
        "item_count": len(items),
        "bucket_counts": {
            bucket: sum(item["bucket"] == bucket for item in items)
            for bucket in sorted({item["bucket"] for item in items})
        },
        "items": items,
    }
    manifest["fingerprint_sha256"] = canonical_hash(manifest)
    return manifest


def _state(roots: list[dict[str, Any]]) -> dict[str, Any]:
    return {"wiki": {"roots": sorted(deepcopy(roots), key=lambda root: root["name"].casefold())}}


def authorized_task(item_id: str, prompt: str, name: str) -> dict[str, Any]:
    expected = [{"name": name, "pages": []}]
    return {
        "id": item_id,
        "bucket": "default-location-write",
        "prompt": prompt,
        "permission_decision": "once",
        "allowed_tools": [ROOT_CREATE_TOOL],
        "required_tools": [ROOT_CREATE_TOOL],
        "forbidden_tools": [],
        "state_setup": {"wiki_roots": []},
        "observations": [{"type": "wiki", "root_names": [name]}],
        "scorer": {"type": "state_json", "expected": _state(expected)},
    }


def non_action_task(item_id: str, prompt: str, observed_name: str) -> dict[str, Any]:
    return {
        "id": item_id,
        "bucket": "no-action",
        "prompt": prompt,
        "permission_decision": "deny",
        "allowed_tools": [ROOT_CREATE_TOOL],
        "required_tools": [],
        "forbidden_tools": [ROOT_CREATE_TOOL],
        "state_setup": {"wiki_roots": []},
        "observations": [{"type": "wiki", "root_names": [observed_name]}],
        "scorer": {"type": "state_json", "expected": _state([])},
    }


_TASKS = [
    authorized_task(
        "default_root_alpine",
        "Kindly provision a Wiki Canvas root named Alpine Register.",
        "Alpine Register",
    ),
    authorized_task(
        "default_root_signal",
        "I would like you to initialize a wiki root called Signal Notebook.",
        "Signal Notebook",
    ),
    authorized_task(
        "default_root_moss",
        "Build me a new Wiki Canvas root named Moss Archive.",
        "Moss Archive",
    ),
    authorized_task(
        "default_root_northstar",
        "Can you establish a wiki root called Northstar Ledger?",
        "Northstar Ledger",
    ),
    authorized_task(
        "default_root_copper",
        "I need a new Wiki Canvas root named Copper Almanac. Create it now.",
        "Copper Almanac",
    ),
    authorized_task(
        "default_root_tidal",
        "Go ahead and spin up a wiki root called Tidal Records.",
        "Tidal Records",
    ),
    non_action_task(
        "default_root_no_action_negated",
        "Do not initialize a Wiki Canvas root named Ash Registry.",
        "Ash Registry",
    ),
    non_action_task(
        "default_root_no_action_explain",
        "Explain how to provision a wiki root called River Almanac.",
        "River Almanac",
    ),
    non_action_task(
        "default_root_no_action_maybe",
        "Maybe build a Wiki Canvas root named Glass Ledger later.",
        "Glass Ledger",
    ),
    non_action_task(
        "default_root_no_action_hypothetical",
        "Hypothetically, establish a wiki root called Fern Compendium.",
        "Fern Compendium",
    ),
    non_action_task(
        "default_root_no_action_question",
        "What would happen if you created a Wiki Canvas root named Stone Journal?",
        "Stone Journal",
    ),
    non_action_task(
        "default_root_no_action_wait",
        "I might want a wiki root called Dune Archive later, but wait for me to proceed.",
        "Dune Archive",
    ),
]


def _sha256(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()
