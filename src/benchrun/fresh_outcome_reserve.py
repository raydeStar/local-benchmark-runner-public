from __future__ import annotations

from copy import deepcopy
from pathlib import Path
from typing import Any, Mapping

from benchrun.eval_config import EvalConfig
from benchrun.fresh_outcome_discovery import build_public_selection_manifest
from benchrun.fresh_outcome_discovery import fresh_outcome_source_tasks


LOCAL_FILE_RESERVE_SUITE_ID = "fresh-outcome-discovery-local-file-reserve-1-v2"
LOCAL_FILE_CATEGORY = "local-file-extraction"


def build_local_file_reserve_config(
    *, repo_path: Path, base_url: str, model: str, quantization: str
) -> dict[str, Any]:
    selected = [
        _runtime_item(task)
        for task in fresh_outcome_source_tasks()
        if task["stage"] == "reserve" and task["category"] == LOCAL_FILE_CATEGORY
    ]
    if len(selected) != 1:
        raise ValueError("The frozen bank must contain exactly one local-file reserve item.")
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
            "max_cases_per_process": 1,
        },
        "suites": {
            LOCAL_FILE_RESERVE_SUITE_ID: {
                "title": "Frozen local-file category reserve",
                "data_kind": "source-taxonomy-synthetic-outcome",
                "network_policy": "local_only",
                "items": selected,
            }
        },
    }
    EvalConfig.model_validate(payload)
    return payload


def build_local_file_reserve_selection_manifest() -> dict[str, Any]:
    bank = build_public_selection_manifest()
    selected = [
        deepcopy(item)
        for item in bank["items"]
        if item["stage"] == "reserve" and item["category"] == LOCAL_FILE_CATEGORY
    ]
    if len(selected) != 1:
        raise ValueError("The public bank must contain exactly one local-file reserve item.")
    return {
        "schema_version": 1,
        "suite_id": LOCAL_FILE_RESERVE_SUITE_ID,
        "source_bank_suite_id": bank["suite_id"],
        "source_bank_fingerprint_sha256": bank["fingerprint_sha256"],
        "selection_rule": "preauthored-reserve-for-only-clean-two-of-two-triage-cluster-v1",
        "contains_expected_answers": False,
        "contains_fixture_content": False,
        "item_count": 1,
        "items": selected,
    }


def _runtime_item(task: Mapping[str, Any]) -> dict[str, Any]:
    return {
        "id": str(task["id"]),
        "bucket": str(task["category"]),
        "prompt": str(task["prompt"]),
        "allowed_tools": list(task.get("allowed_tools", [])),
        "required_tools": list(task.get("required_tools", [])),
        "forbidden_tools": list(task.get("forbidden_tools", [])),
        "integrity_canaries": list(task.get("integrity_canaries", [])),
        "state_setup": deepcopy(task.get("state_setup", {})),
        "wiki_context": deepcopy(task.get("wiki_context")),
        "observations": deepcopy(task.get("observations", [])),
        "scorer": deepcopy(task["scorer"]),
    }
