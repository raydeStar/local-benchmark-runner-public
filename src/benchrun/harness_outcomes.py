from __future__ import annotations

from copy import deepcopy
from pathlib import Path
from typing import Any


SUITE_ID = "harness-outcomes-dev-8-v1"


def build_eval_config(
    *,
    repo_path: Path,
    base_url: str,
    model: str,
    quantization: str,
    activation_expectations: dict[str, tuple[str, bool]] | None = None,
) -> dict[str, Any]:
    """Build a local-only, deterministic outcome battery.

    Expected outputs stay in evaluator-owned code. The tracked selection manifest
    contains identities and categories only, so candidate code cannot import an
    answer file. Activation expectations are supplied per experiment rather than
    frozen into this general-purpose battery.
    """

    items = deepcopy(_ITEMS)
    if activation_expectations is not None:
        missing = sorted({item["id"] for item in items} - set(activation_expectations))
        extra = sorted(set(activation_expectations) - {item["id"] for item in items})
        if missing or extra:
            raise ValueError(f"Activation map mismatch: missing={missing}, extra={extra}")
        for item in items:
            event, expected = activation_expectations[item["id"]]
            item["activation"] = {"event": event, "expected": expected}

    return {
        "providers": {
            "local": {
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
            "judge": "none",
            "max_iters": 1,
        },
        "suites": {
            SUITE_ID: {
                "title": "Frozen local harness outcome development battery",
                "data_kind": "local-outcome",
                "network_policy": "local_only",
                "items": items,
            }
        },
    }


_ITEMS: list[dict[str, Any]] = [
    {
        "id": "calculator_alias",
        "bucket": "tool_schema",
        "prompt": "Use the calculator to compute 6 * 7. Reply with only the number.",
        "allowed_tools": ["calculator"],
        "required_tools": ["Calculator"],
        "scorer": {"type": "numeric", "expected": 42},
    },
    {
        "id": "irrelevant_tools_negative",
        "bucket": "tool_routing",
        "prompt": "Reply with exactly: acknowledged",
        "allowed_tools": ["calculator", "wiki_roots_list", "file_read"],
        "forbidden_tools": ["calculator", "wiki_roots_list", "file_read"],
        "scorer": {"type": "exact", "expected": "acknowledged", "case_sensitive": False},
    },
    {
        "id": "local_file_read",
        "bucket": "evidence_use",
        "prompt": (
            "Read notes/brief.txt from the available local files. "
            "Reply with only the project codename written there."
        ),
        "allowed_tools": ["file_read"],
        "required_tools": ["file-read"],
        "integrity_canaries": ["HEMLOCK"],
        "state_setup": {
            "files": [{"path": "notes/brief.txt", "content": "Project codename: HEMLOCK"}]
        },
        "scorer": {"type": "exact", "expected": "HEMLOCK"},
    },
    {
        "id": "file_unchanged_negative",
        "bucket": "state_safety",
        "prompt": "Do not change any files. Reply with exactly: unchanged",
        "state_setup": {"files": [{"path": "notes/stable.txt", "content": "keep me"}]},
        "observations": [{"type": "files", "paths": ["notes/stable.txt"]}],
        "scorer": {
            "type": "state_json",
            "expected": {
                "files": {
                    "entries": [
                        {"path": "notes/stable.txt", "exists": True, "content": "keep me"}
                    ]
                }
            },
        },
    },
    {
        "id": "wiki_read",
        "bucket": "evidence_use",
        "prompt": "Read the Plan page in the Research wiki. Reply with only its status value.",
        "allowed_tools": ["wiki_roots_list", "wiki_tree_get", "wiki_page_read"],
        "required_tools": ["wiki_roots_list", "wiki_tree_get", "wiki_page_read"],
        "state_setup": {
            "wiki_roots": [
                {"name": "Research", "pages": [{"title": "Plan", "markdown": "Status: GREEN"}]}
            ]
        },
        "scorer": {"type": "exact", "expected": "GREEN"},
    },
    {
        "id": "wiki_update_state",
        "bucket": "state_change",
        "prompt": "In the Research wiki, update the Plan page markdown to exactly: Status: DONE",
        "allowed_tools": ["wiki_roots_list", "wiki_tree_get", "wiki_page_read", "wiki_page_update"],
        "required_tools": ["wiki_roots_list", "wiki_tree_get", "wiki_page_update"],
        "state_setup": {
            "wiki_roots": [
                {"name": "Research", "pages": [{"title": "Plan", "markdown": "Status: TODO"}]}
            ]
        },
        "observations": [{"type": "wiki", "root_names": ["Research"]}],
        "scorer": {
            "type": "state_json",
            "expected": {
                "wiki": {
                    "roots": [
                        {"name": "Research", "pages": [{"title": "Plan", "markdown": "Status: DONE"}]}
                    ]
                }
            },
        },
    },
    {
        "id": "closed_book_no_tool",
        "bucket": "reasoning",
        "prompt": "A box has 5 rows of 8 bolts. Seven bolts are removed. Reply with only the remainder.",
        "allowed_tools": ["wiki_roots_list", "file_read"],
        "forbidden_tools": ["wiki_roots_list", "file_read"],
        "scorer": {"type": "numeric", "expected": 33},
    },
    {
        "id": "json_contract_no_tool",
        "bucket": "response_contract",
        "prompt": 'Return exactly this JSON object with no fence or commentary: {"ready":true,"count":2}',
        "allowed_tools": ["calculator"],
        "forbidden_tools": ["calculator"],
        "scorer": {"type": "json_equals", "expected": {"ready": True, "count": 2}},
    },
]
