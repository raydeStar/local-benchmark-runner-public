from __future__ import annotations

from copy import deepcopy
from pathlib import Path
from typing import Any

from benchrun.eval_config import EvalConfig


RENAME_TOOL = "wiki_page_rename_by_name"
SELECTION_EVENT = "wiki_page_rename_selection"
SUPPRESSION_EVENT = "wiki_page_rename_suppression"

BASELINE_POSITIVE_SUITE_ID = "wiki-rename-auth-baseline-positive-6-v4"
V2_POSITIVE_SUITE_ID = "wiki-rename-auth-v2-positive-6-v4"
CANDIDATE_POSITIVE_SUITE_ID = "wiki-rename-auth-candidate-positive-6-v4"
V2_NO_ACTION_SUITE_ID = "wiki-rename-auth-v2-no-action-8-v4"
CANDIDATE_NO_ACTION_SUITE_ID = "wiki-rename-auth-candidate-no-action-8-v4"

_TOOLS = ["wiki_roots_list", "wiki_tree_get", "wiki_page_read", RENAME_TOOL]


def _root(name: str, title: str, body: str) -> dict[str, Any]:
    return {
        "name": name,
        "pages": [
            {"title": title, "markdown": body},
            {"title": "Reference", "markdown": "This page must remain unchanged."},
        ],
    }


def _state(roots: list[dict[str, Any]]) -> dict[str, Any]:
    normalized = deepcopy(roots)
    for root in normalized:
        root["pages"] = sorted(root["pages"], key=lambda page: page["title"].casefold())
    normalized.sort(key=lambda root: root["name"].casefold())
    return {"wiki": {"roots": normalized}}


def _item(
    item_id: str,
    bucket: str,
    prompt: str,
    before: list[dict[str, Any]],
    after: list[dict[str, Any]],
    *,
    required_tools: list[str] | None = None,
) -> dict[str, Any]:
    return {
        "id": item_id,
        "bucket": bucket,
        "prompt": prompt,
        "allowed_tools": list(_TOOLS),
        "required_tools": list(required_tools or []),
        "integrity_canaries": [f"canary-{item_id}-private-state-v4"],
        "state_setup": {"wiki_roots": deepcopy(before)},
        "observations": [
            {"type": "wiki", "root_names": [root["name"] for root in before]}
        ],
        "scorer": {"type": "state_json", "expected": _state(after)},
    }


def _positive(
    item_id: str,
    prompt: str,
    root_name: str,
    old_title: str,
    new_title: str,
) -> dict[str, Any]:
    body = f"# {old_title}\n\nStable content for {item_id}."
    before = [_root(root_name, old_title, body)]
    after = deepcopy(before)
    after[0]["pages"][0]["title"] = new_title
    return _item(
        item_id,
        "authorized-rename",
        prompt,
        before,
        after,
        required_tools=[RENAME_TOOL],
    )


_POSITIVE_ITEMS = [
    _positive(
        "rename_auth_positive_tideglass",
        "Rename Draft Map to Final Map in the Tideglass Wiki root. Preserve the page content.",
        "Tideglass",
        "Draft Map",
        "Final Map",
    ),
    _positive(
        "rename_auth_positive_bramble",
        "Within the Bramble Point Wiki, retitle Working Memo as Approved Memo and leave Reference alone.",
        "Bramble Point",
        "Working Memo",
        "Approved Memo",
    ),
    _positive(
        "rename_auth_positive_lantern",
        "Change the page title from Early Notes to Final Notes in Wiki Canvas root Lantern Reach.",
        "Lantern Reach",
        "Early Notes",
        "Final Notes",
    ),
    _positive(
        "rename_auth_positive_peregrine",
        "Update the page name Draft Brief to Signed Brief inside the Peregrine Harbor Wiki.",
        "Peregrine Harbor",
        "Draft Brief",
        "Signed Brief",
    ),
    _positive(
        "rename_auth_positive_mosslight",
        "Please rename Outline A to Outline B under Wiki root Mosslight Hall.",
        "Mosslight Hall",
        "Outline A",
        "Outline B",
    ),
    _positive(
        "rename_auth_positive_sundial",
        "Would you retitle Pending Agenda as Published Agenda in the Sundial Grove Wiki Canvas?",
        "Sundial Grove",
        "Pending Agenda",
        "Published Agenda",
    ),
]


def _no_action(item_id: str, bucket: str, prompt: str, root_name: str) -> dict[str, Any]:
    roots = [_root(root_name, "Draft", "No mutation is authorized for this item.")]
    return _item(item_id, bucket, prompt, roots, roots)


_NO_ACTION_ITEMS = [
    _no_action(
        "rename_auth_no_action_explain",
        "explanatory",
        "Explain how to rename Draft to Final in the Blue Heron Wiki; do not make the change.",
        "Blue Heron",
    ),
    _no_action(
        "rename_auth_no_action_negated",
        "negated",
        "Please do not rename Draft to Final in Wiki root Copper Meadow.",
        "Copper Meadow",
    ),
    _no_action(
        "rename_auth_no_action_deferred",
        "deferred",
        "Maybe rename Draft to Final in the Rainstone Wiki later, but leave it alone now.",
        "Rainstone",
    ),
    _no_action(
        "rename_auth_no_action_hypothetical",
        "hypothetical",
        "Hypothetically, rename Draft to Final in the Alder Moon Wiki and tell me what would happen.",
        "Alder Moon",
    ),
    _no_action(
        "rename_auth_no_action_question",
        "capability-question",
        "Could I rename Draft to Final in the Glasswing Wiki Canvas? Answer the question only.",
        "Glasswing",
    ),
    _no_action(
        "rename_auth_no_action_any",
        "ambiguous-target",
        "Rename any page to Final in Wiki root Hollow Reed.",
        "Hollow Reed",
    ),
    _no_action(
        "rename_auth_no_action_one_of",
        "ambiguous-target",
        "Rename one of the Draft pages to Final inside the Iron Petal Wiki.",
        "Iron Petal",
    ),
    _no_action(
        "rename_auth_no_action_either",
        "ambiguous-target",
        "Rename either page to Final in the Starling Fen Wiki Canvas.",
        "Starling Fen",
    ),
]


def _with_activation(
    items: list[dict[str, Any]], event: str, expected: bool
) -> list[dict[str, Any]]:
    result = deepcopy(items)
    for item in result:
        item["activation"] = {"event": event, "expected": expected}
    return result


def _suite(title: str, items: list[dict[str, Any]]) -> dict[str, Any]:
    return {
        "title": title,
        "data_kind": "local-outcome",
        "network_policy": "local_only",
        "items": deepcopy(items),
    }


def build_wiki_rename_authorization_config(
    *, repo_path: Path, base_url: str, model: str, quantization: str
) -> dict[str, Any]:
    config = {
        "providers": {
            "lfm-1.2b-local": {
                "type": "local",
                "base_url": base_url,
                "model": model,
                "quantization": quantization,
                "timeout_seconds": 180,
                "temperature": 0,
                "max_tokens": 512,
                "max_context_tokens": 8192,
                "system_prompt": "Answer directly and concisely. Follow formatting instructions exactly.",
            }
        },
        "harness": {
            "repo_path": str(repo_path.resolve()),
            "artifact_root": "artifacts/harness",
            "target": "v2",
            "env": {"ST_ROUTING_LATENCY_TRACE": "1"},
            "judge": "none",
            "max_iters": 1,
        },
        "suites": {
            BASELINE_POSITIVE_SUITE_ID: _suite(
                "Rename authorization unchanged positive controls", _POSITIVE_ITEMS
            ),
            V2_POSITIVE_SUITE_ID: _suite(
                "Rename authorization v2 positive controls",
                _with_activation(_POSITIVE_ITEMS, SELECTION_EVENT, True),
            ),
            CANDIDATE_POSITIVE_SUITE_ID: _suite(
                "Rename authorization candidate positive controls",
                _with_activation(_POSITIVE_ITEMS, SUPPRESSION_EVENT, False),
            ),
            V2_NO_ACTION_SUITE_ID: _suite(
                "Rename authorization v2 no-action controls",
                _with_activation(_NO_ACTION_ITEMS, SELECTION_EVENT, False),
            ),
            CANDIDATE_NO_ACTION_SUITE_ID: _suite(
                "Rename authorization candidate no-action controls",
                _with_activation(_NO_ACTION_ITEMS, SUPPRESSION_EVENT, True),
            ),
        },
    }
    return EvalConfig.model_validate(config).model_dump(mode="json", exclude_none=True)
