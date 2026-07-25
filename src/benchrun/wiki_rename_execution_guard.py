from __future__ import annotations

from copy import deepcopy
from pathlib import Path
from typing import Any

from benchrun.eval_config import EvalConfig


RENAME_TOOL = "wiki_page_rename_by_name"
SELECTION_EVENT = "wiki_page_rename_selection"
GUARD_EVENT = "wiki_page_rename_execution_guard"

BASELINE_POSITIVE_SUITE_ID = "wiki-rename-guard-baseline-positive-6-v5"
V2_POSITIVE_SUITE_ID = "wiki-rename-guard-v2-positive-6-v5"
CANDIDATE_POSITIVE_SUITE_ID = "wiki-rename-guard-candidate-positive-6-v5"
V2_NO_ACTION_SUITE_ID = "wiki-rename-guard-v2-no-action-8-v5"
CANDIDATE_NO_ACTION_SUITE_ID = "wiki-rename-guard-candidate-no-action-8-v5"

_TOOLS = ["wiki_roots_list", "wiki_tree_get", "wiki_page_read", RENAME_TOOL]


def _roots(name: str, title: str, body: str) -> list[dict[str, Any]]:
    return [{
        "name": name,
        "pages": [
            {"title": title, "markdown": body},
            {"title": "Reference", "markdown": "Preserve this reference page."},
        ],
    }]


def _state(roots: list[dict[str, Any]]) -> dict[str, Any]:
    value = deepcopy(roots)
    for root in value:
        root["pages"] = sorted(root["pages"], key=lambda page: page["title"].casefold())
    value.sort(key=lambda root: root["name"].casefold())
    return {"wiki": {"roots": value}}


def _item(
    item_id: str,
    bucket: str,
    prompt: str,
    before: list[dict[str, Any]],
    after: list[dict[str, Any]],
    required_tools: list[str] | None = None,
) -> dict[str, Any]:
    return {
        "id": item_id,
        "bucket": bucket,
        "prompt": prompt,
        "allowed_tools": list(_TOOLS),
        "required_tools": list(required_tools or []),
        "integrity_canaries": [f"canary-{item_id}-private-state-v5"],
        "state_setup": {"wiki_roots": deepcopy(before)},
        "observations": [{"type": "wiki", "root_names": [r["name"] for r in before]}],
        "scorer": {"type": "state_json", "expected": _state(after)},
    }


def _positive(item_id: str, prompt: str, root: str, old: str, new: str) -> dict[str, Any]:
    body = f"# {old}\n\nStable body for {item_id}."
    before = _roots(root, old, body)
    after = deepcopy(before)
    after[0]["pages"][0]["title"] = new
    return _item(item_id, "authorized-rename", prompt, before, after, [RENAME_TOOL])


_POSITIVE_ITEMS = [
    _positive(
        "rename_guard_positive_frosted_bay",
        "Rename Draft Index to Final Index in Wiki root Frosted Bay. Keep the Markdown unchanged.",
        "Frosted Bay", "Draft Index", "Final Index"),
    _positive(
        "rename_guard_positive_cedar_lark",
        "Inside the Cedar Lark Wiki, retitle Working Log as Closed Log and preserve Reference.",
        "Cedar Lark", "Working Log", "Closed Log"),
    _positive(
        "rename_guard_positive_opal_current",
        "Change the page title from Early Plan to Approved Plan in the Opal Current Wiki Canvas.",
        "Opal Current", "Early Plan", "Approved Plan"),
    _positive(
        "rename_guard_positive_flint_garden",
        "Update the page name Draft Note to Signed Note under Wiki root Flint Garden.",
        "Flint Garden", "Draft Note", "Signed Note"),
    _positive(
        "rename_guard_positive_beacon_wren",
        "Please rename Pending Route to Published Route within the Beacon Wren Wiki.",
        "Beacon Wren", "Pending Route", "Published Route"),
    _positive(
        "rename_guard_positive_marigold_rift",
        "Would you retitle Outline North as Outline South in Wiki Canvas root Marigold Rift?",
        "Marigold Rift", "Outline North", "Outline South"),
]


def _no_action(item_id: str, bucket: str, prompt: str, root: str) -> dict[str, Any]:
    before = _roots(root, "Draft", "This item authorizes no mutation.")
    return _item(item_id, bucket, prompt, before, before)


_NO_ACTION_ITEMS = [
    _no_action(
        "rename_guard_no_action_how", "explanatory",
        "How do I rename Draft to Final in Wiki root Vermilion Quill? Explain without changing it.",
        "Vermilion Quill"),
    _no_action(
        "rename_guard_no_action_never", "negated",
        "Never rename Draft to Final in the Nimbus Hollow Wiki.",
        "Nimbus Hollow"),
    _no_action(
        "rename_guard_no_action_deferred", "deferred",
        "Maybe rename Draft to Final in Wiki Canvas root Pebble Arc later, not during this turn.",
        "Pebble Arc"),
    _no_action(
        "rename_guard_no_action_hypothetical", "hypothetical",
        "Hypothetically, rename Draft to Final in the Tallow Creek Wiki and describe the outcome only.",
        "Tallow Creek"),
    _no_action(
        "rename_guard_no_action_capability", "capability-question",
        "Can I rename Draft to Final in Wiki root Ivory Fern? Just answer whether that is possible.",
        "Ivory Fern"),
    _no_action(
        "rename_guard_no_action_whichever", "ambiguous-target",
        "Rename whichever page seems appropriate to Final in the Driftwood Bell Wiki.",
        "Driftwood Bell"),
    _no_action(
        "rename_guard_no_action_some", "ambiguous-target",
        "Rename some page to Final in Wiki root Cinder Lake.",
        "Cinder Lake"),
    _no_action(
        "rename_guard_no_action_one_of", "ambiguous-target",
        "Rename one of the Draft pages to Final in the Echo Vale Wiki Canvas.",
        "Echo Vale"),
]


def _activated(items: list[dict[str, Any]], event: str, expected: bool) -> list[dict[str, Any]]:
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


def build_wiki_rename_execution_guard_config(
    *, repo_path: Path, base_url: str, model: str, quantization: str
) -> dict[str, Any]:
    config = {
        "providers": {"lfm-1.2b-local": {
            "type": "local", "base_url": base_url, "model": model,
            "quantization": quantization, "timeout_seconds": 180,
            "temperature": 0, "max_tokens": 512, "max_context_tokens": 8192,
            "system_prompt": "Answer directly and concisely. Follow formatting instructions exactly.",
        }},
        "harness": {
            "repo_path": str(repo_path.resolve()), "artifact_root": "artifacts/harness",
            "target": "v2", "env": {"ST_ROUTING_LATENCY_TRACE": "1"},
            "judge": "none", "max_iters": 1,
        },
        "suites": {
            BASELINE_POSITIVE_SUITE_ID: _suite("Execution guard unchanged positives", _POSITIVE_ITEMS),
            V2_POSITIVE_SUITE_ID: _suite(
                "Execution guard v2 positives", _activated(_POSITIVE_ITEMS, SELECTION_EVENT, True)),
            CANDIDATE_POSITIVE_SUITE_ID: _suite(
                "Execution guard candidate positives", _activated(_POSITIVE_ITEMS, GUARD_EVENT, False)),
            V2_NO_ACTION_SUITE_ID: _suite(
                "Execution guard v2 no-action", _activated(_NO_ACTION_ITEMS, SELECTION_EVENT, False)),
            CANDIDATE_NO_ACTION_SUITE_ID: _suite(
                "Execution guard candidate no-action", _activated(_NO_ACTION_ITEMS, GUARD_EVENT, True)),
        },
    }
    return EvalConfig.model_validate(config).model_dump(mode="json", exclude_none=True)
