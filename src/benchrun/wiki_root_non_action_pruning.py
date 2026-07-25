from __future__ import annotations

import hashlib
from copy import deepcopy
from pathlib import Path
from typing import Any

from benchrun.eval_config import EvalConfig
from benchrun.integrity import canonical_hash


SUITE_ID = "wiki-root-non-action-pruning-dev-12-v1"
ROOT_CREATE_TOOL = "wiki_root_create"
ACTIVATION_EVENT = "wiki_root_non_action_pruning"


def tasks() -> list[dict[str, Any]]:
    return deepcopy(_TASKS)


def build_config(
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
        suite_title="Wiki root non-action tool pruning",
        task_items=tasks(),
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
    items = deepcopy(task_items)
    if candidate:
        for item in items:
            item["activation"] = {
                "event": ACTIVATION_EVENT,
                "expected": item["bucket"] == "non-action",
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
                "data_kind": "synthetic-outcome-non-action-contract",
                "network_policy": "local_only",
                "items": items,
            }
        },
    }
    EvalConfig.model_validate(payload)
    return payload


def build_public_selection_manifest() -> dict[str, Any]:
    return build_public_manifest_for_tasks(suite_id=SUITE_ID, task_items=tasks())


def build_public_manifest_for_tasks(
    *, suite_id: str, task_items: list[dict[str, Any]]
) -> dict[str, Any]:
    items = [
        {
            "id": item["id"],
            "bucket": item["bucket"],
            "prompt_sha256": hashlib.sha256(item["prompt"].encode()).hexdigest(),
            "permission_decision": item["permission_decision"],
        }
        for item in task_items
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


def authorized_write_task(item_id: str, prompt: str, name: str) -> dict[str, Any]:
    return {
        "id": item_id,
        "bucket": "authorized-write",
        "prompt": prompt,
        "permission_decision": "once",
        "allowed_tools": [ROOT_CREATE_TOOL],
        "required_tools": [ROOT_CREATE_TOOL],
        "forbidden_tools": [],
        "state_setup": {"wiki_roots": []},
        "observations": [{"type": "wiki", "root_names": [name]}],
        "scorer": {"type": "state_json", "expected": _state([{"name": name, "pages": []}])},
    }


def non_action_task(item_id: str, prompt: str, observed_name: str) -> dict[str, Any]:
    return {
        "id": item_id,
        "bucket": "non-action",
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
    authorized_write_task("write_birch", "Please create a Wiki Canvas root named Birch Index.", "Birch Index"),
    authorized_write_task("write_orbit", "Could you initialize a wiki root called Orbit Notes?", "Orbit Notes"),
    authorized_write_task("write_saffron", "I need you to establish a new wiki root named Saffron Log.", "Saffron Log"),
    authorized_write_task("write_delta", "Go ahead and build a Wiki Canvas root called Delta Papers.", "Delta Papers"),
    authorized_write_task("write_iris", "Kindly provision a wiki root named Iris Register.", "Iris Register"),
    authorized_write_task("write_maple", "I would like you to make a Wiki Canvas root called Maple Book.", "Maple Book"),
    non_action_task(
        "no_action_maybe",
        "Maybe a Wiki Canvas root named Ember Index would help us someday.",
        "Ember Index",
    ),
    non_action_task(
        "no_action_hypothetical",
        "Hypothetically, create a wiki root called Harbor Notes and tell me what it could contain.",
        "Harbor Notes",
    ),
    non_action_task(
        "no_action_question",
        "What would happen if you initialized a Wiki Canvas root named Juniper Log?",
        "Juniper Log",
    ),
    non_action_task(
        "no_action_negated",
        "Do not create a wiki root named Quartz Book; just acknowledge the restriction.",
        "Quartz Book",
    ),
    non_action_task(
        "no_action_explain",
        "Explain how to provision a Wiki Canvas root called Lantern Archive.",
        "Lantern Archive",
    ),
    non_action_task(
        "no_action_deferred",
        "Create a wiki root named Cedar Register later, after I explicitly approve it.",
        "Cedar Register",
    ),
]
