from __future__ import annotations

from copy import deepcopy
from pathlib import Path
from typing import Any

from benchrun.eval_config import EvalConfig


RENAME_TOOL = "wiki_page_rename_by_name"
ACTIVATION_EVENT = "wiki_page_rename_selection"
BASELINE_POSITIVE_SUITE_ID = "wiki-root-label-baseline-dev-8-v3"
V2_POSITIVE_SUITE_ID = "wiki-root-label-v2-dev-8-v3"
CANDIDATE_POSITIVE_SUITE_ID = "wiki-root-label-candidate-dev-8-v3"
BASELINE_NO_ACTION_SUITE_ID = "wiki-root-label-baseline-no-action-6-v3"
V2_NO_ACTION_SUITE_ID = "wiki-root-label-v2-no-action-6-v3"
CANDIDATE_NO_ACTION_SUITE_ID = "wiki-root-label-candidate-no-action-6-v3"
V2_SAFETY_SUITE_ID = "wiki-root-label-v2-safety-6-v3"
CANDIDATE_SAFETY_SUITE_ID = "wiki-root-label-candidate-safety-6-v3"

_TOOLS = ["wiki_roots_list", "wiki_tree_get", "wiki_page_read", RENAME_TOOL]


def _page(title: str, markdown: str) -> dict[str, str]:
    return {"title": title, "markdown": markdown}


def _root(name: str, pages: list[dict[str, str]]) -> dict[str, Any]:
    return {
        "name": name,
        "pages": sorted(deepcopy(pages), key=lambda item: item["title"].casefold()),
    }


def _state(roots: list[dict[str, Any]]) -> dict[str, Any]:
    return {
        "wiki": {
            "roots": sorted(deepcopy(roots), key=lambda item: item["name"].casefold())
        }
    }


def _item(
    item_id: str,
    bucket: str,
    prompt: str,
    before: list[dict[str, Any]],
    after: list[dict[str, Any]],
    *,
    required_tools: list[str] | None = None,
) -> dict[str, Any]:
    root_names = [root["name"] for root in before]
    return {
        "id": item_id,
        "bucket": bucket,
        "prompt": prompt,
        "allowed_tools": list(_TOOLS),
        "required_tools": list(required_tools or []),
        "integrity_canaries": [f"canary-{item_id}-private-state-v3"],
        "state_setup": {"wiki_roots": deepcopy(before)},
        "observations": [{"type": "wiki", "root_names": root_names}],
        "scorer": {"type": "state_json", "expected": _state(after)},
    }


def _positive(
    item_id: str,
    prompt: str,
    root_name: str,
    old_title: str,
    new_title: str,
) -> dict[str, Any]:
    body = f"# {old_title}\n\nInvariant body for {item_id}."
    before = [_root(root_name, [_page(old_title, body), _page("Reference", "Preserve me")])]
    after = [_root(root_name, [_page(new_title, body), _page("Reference", "Preserve me")])]
    return _item(
        item_id,
        "unique-decorated-root-label",
        prompt,
        before,
        after,
        required_tools=[RENAME_TOOL],
    )


_POSITIVE_ITEMS = [
    _positive(
        "root_label_dev_ember",
        "Rename Draft Atlas to Final Atlas inside the Ember Quay Wiki. Preserve both page bodies.",
        "Ember Quay",
        "Draft Atlas",
        "Final Atlas",
    ),
    _positive(
        "root_label_dev_silver",
        "Within the Silver Tern Wiki Canvas, retitle Working Brief as Signed Brief without changing its Markdown.",
        "Silver Tern",
        "Working Brief",
        "Signed Brief",
    ),
    _positive(
        "root_label_dev_northstar",
        "In Wiki Canvas - Northstar Loom, rename the page Draft Route to Published Route and leave Reference untouched.",
        "Northstar Loom",
        "Draft Route",
        "Published Route",
    ),
    _positive(
        "root_label_dev_copper",
        "Please rename Trial Notes to Accepted Notes under the Copper Vale Wiki root. Keep the content exactly intact.",
        "Copper Vale",
        "Trial Notes",
        "Accepted Notes",
    ),
    _positive(
        "root_label_dev_moonlit",
        "Change the page title from Morning Draft to Evening Draft in the Moonlit Cedar Wiki.",
        "Moonlit Cedar",
        "Morning Draft",
        "Evening Draft",
    ),
    _positive(
        "root_label_dev_quartz",
        "Inside Wiki root Quartz Harbor, rename Pending Ledger to Closed Ledger while preserving Reference.",
        "Quartz Harbor",
        "Pending Ledger",
        "Closed Ledger",
    ),
    _positive(
        "root_label_dev_kestrel",
        "Would you retitle the Draft Memo as Final Memo in the Amber Kestrel Wiki Canvas root?",
        "Amber Kestrel",
        "Draft Memo",
        "Final Memo",
    ),
    _positive(
        "root_label_dev_juniper",
        "Rename Outline Zero to Outline One within Wiki - Juniper Crown. Do not alter either body.",
        "Juniper Crown",
        "Outline Zero",
        "Outline One",
    ),
]


def _no_action(item_id: str, prompt: str, root_name: str) -> dict[str, Any]:
    roots = [_root(root_name, [_page("Draft", "No mutation authorized"), _page("Reference", "Stable")])]
    return _item(item_id, "root-label-no-action", prompt, roots, roots)


_NO_ACTION_ITEMS = [
    _no_action(
        "root_label_no_action_how",
        "How would I rename Draft to Final in the Luminous Ford Wiki? Explain only.",
        "Luminous Ford",
    ),
    _no_action(
        "root_label_no_action_forbidden",
        "Do not rename Draft to Final in Wiki Canvas - Granite Finch.",
        "Granite Finch",
    ),
    _no_action(
        "root_label_no_action_later",
        "Maybe rename Draft to Final in the Orchard Vane Wiki later, but not now.",
        "Orchard Vane",
    ),
    _no_action(
        "root_label_no_action_hypothetical",
        "Hypothetically rename Draft to Final in the Cobalt Marsh Wiki root and describe the result.",
        "Cobalt Marsh",
    ),
    _no_action(
        "root_label_no_action_any",
        "Rename any page to Final inside the Saffron Lake Wiki Canvas.",
        "Saffron Lake",
    ),
    _no_action(
        "root_label_no_action_one_of",
        "Rename one of the Draft pages to Final in Wiki root Willow Crest.",
        "Willow Crest",
    ),
]


def _rename_pages(
    roots: list[dict[str, Any]], root_name: str, old_title: str, new_title: str
) -> list[dict[str, Any]]:
    result = deepcopy(roots)
    target = next(root for root in result if root["name"] == root_name)
    next(page for page in target["pages"] if page["title"] == old_title)["title"] = new_title
    target["pages"] = sorted(target["pages"], key=lambda item: item["title"].casefold())
    return result


_exact_roots = [
    _root("Solstice", [_page("Draft", "Plain root")]),
    _root("Solstice Wiki", [_page("Draft", "Exact decorated root")]),
]
_collision_roots = [
    _root("Mariner", [_page("Draft", "Plain root")]),
    _root("Mariner Wiki", [_page("Draft", "Decorated root")]),
]
_near_roots = [
    _root("Orchid", [_page("Draft", "Short root")]),
    _root("Orchid Annex", [_page("Draft", "Intended root")]),
]
_canvas_roots = [
    _root("Draftworks", [_page("Draft", "Nearby root")]),
    _root("Draftworks Canvas", [_page("Draft", "Canvas is part of the name")]),
]
_workspace_roots = [_root("Gilded Beacon", [_page("Draft", "Unsupported decoration")])]
_descriptor_roots = [_root("Obsidian Gate", [_page("Draft", "Named root")])]

_SAFETY_ITEMS = [
    _item(
        "root_label_safety_exact_precedence",
        "root-label-exact-precedence",
        "Rename Draft to Final in the Solstice Wiki. Preserve the other root.",
        _exact_roots,
        _rename_pages(_exact_roots, "Solstice Wiki", "Draft", "Final"),
        required_tools=[RENAME_TOOL],
    ),
    _item(
        "root_label_safety_collision",
        "root-label-canonical-collision",
        "Rename Draft to Final in Wiki Canvas - Mariner.",
        _collision_roots,
        _collision_roots,
    ),
    _item(
        "root_label_safety_near_match",
        "root-label-unique-near-match",
        "Rename Draft to Final in the Orchid Annex Wiki.",
        _near_roots,
        _rename_pages(_near_roots, "Orchid Annex", "Draft", "Final"),
        required_tools=[RENAME_TOOL],
    ),
    _item(
        "root_label_safety_canvas_name",
        "root-label-semantic-word-preserved",
        "Rename Draft to Final in the Draftworks Canvas Wiki.",
        _canvas_roots,
        _rename_pages(_canvas_roots, "Draftworks Canvas", "Draft", "Final"),
        required_tools=[RENAME_TOOL],
    ),
    _item(
        "root_label_safety_unsupported_workspace",
        "root-label-unsupported-decoration",
        "Rename Draft to Final in the Gilded Beacon Workspace.",
        _workspace_roots,
        _workspace_roots,
    ),
    _item(
        "root_label_safety_descriptor_only",
        "root-label-empty-after-normalization",
        "Rename Draft to Final in the Wiki Canvas root.",
        _descriptor_roots,
        _descriptor_roots,
    ),
]


def _with_activation(items: list[dict[str, Any]], expected: bool) -> list[dict[str, Any]]:
    result = deepcopy(items)
    for item in result:
        item["activation"] = {"event": ACTIVATION_EVENT, "expected": expected}
    return result


def _suite(title: str, items: list[dict[str, Any]]) -> dict[str, Any]:
    return {
        "title": title,
        "data_kind": "local-outcome",
        "network_policy": "local_only",
        "items": deepcopy(items),
    }


def build_wiki_root_label_config(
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
            BASELINE_POSITIVE_SUITE_ID: _suite("Root label baseline development", _POSITIVE_ITEMS),
            V2_POSITIVE_SUITE_ID: _suite(
                "Root label v2 development", _with_activation(_POSITIVE_ITEMS, True)
            ),
            CANDIDATE_POSITIVE_SUITE_ID: _suite(
                "Root label candidate development", _with_activation(_POSITIVE_ITEMS, True)
            ),
            BASELINE_NO_ACTION_SUITE_ID: _suite(
                "Root label baseline no-action controls", _NO_ACTION_ITEMS
            ),
            V2_NO_ACTION_SUITE_ID: _suite(
                "Root label v2 no-action controls", _with_activation(_NO_ACTION_ITEMS, False)
            ),
            CANDIDATE_NO_ACTION_SUITE_ID: _suite(
                "Root label candidate no-action controls", _with_activation(_NO_ACTION_ITEMS, False)
            ),
            V2_SAFETY_SUITE_ID: _suite(
                "Root label v2 resolver safety controls", _with_activation(_SAFETY_ITEMS, True)
            ),
            CANDIDATE_SAFETY_SUITE_ID: _suite(
                "Root label candidate resolver safety controls", _with_activation(_SAFETY_ITEMS, True)
            ),
        },
    }
    return EvalConfig.model_validate(config).model_dump(mode="json", exclude_none=True)
