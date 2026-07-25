from __future__ import annotations

from copy import deepcopy
from pathlib import Path
from typing import Any

from benchrun.eval_config import EvalConfig


RENAME_TOOL = "wiki_page_rename_by_name"
SELECTION_EVENT = "wiki_page_rename_selection"
GUARD_EVENT = "wiki_page_rename_execution_guard"

BASELINE_POSITIVE_SUITE_ID = "wiki-guarded-root-label-baseline-positive-8-v6"
V2_POSITIVE_SUITE_ID = "wiki-guarded-root-label-v2-positive-8-v6"
V5_POSITIVE_SUITE_ID = "wiki-guarded-root-label-v5-positive-8-v6"
CANDIDATE_POSITIVE_SUITE_ID = "wiki-guarded-root-label-candidate-positive-8-v6"
V5_NO_ACTION_SUITE_ID = "wiki-guarded-root-label-v5-no-action-8-v6"
CANDIDATE_NO_ACTION_SUITE_ID = "wiki-guarded-root-label-candidate-no-action-8-v6"
V5_SAFETY_SUITE_ID = "wiki-guarded-root-label-v5-safety-6-v6"
CANDIDATE_SAFETY_SUITE_ID = "wiki-guarded-root-label-candidate-safety-6-v6"

_TOOLS = ["wiki_roots_list", "wiki_tree_get", "wiki_page_read", RENAME_TOOL]


def _page(title: str, markdown: str) -> dict[str, str]:
    return {"title": title, "markdown": markdown}


def _root(name: str, pages: list[dict[str, str]]) -> dict[str, Any]:
    return {"name": name, "pages": sorted(deepcopy(pages), key=lambda p: p["title"].casefold())}


def _state(roots: list[dict[str, Any]]) -> dict[str, Any]:
    return {"wiki": {"roots": sorted(deepcopy(roots), key=lambda r: r["name"].casefold())}}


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
        "integrity_canaries": [f"canary-{item_id}-private-state-v6"],
        "state_setup": {"wiki_roots": deepcopy(before)},
        "observations": [{"type": "wiki", "root_names": [r["name"] for r in before]}],
        "scorer": {"type": "state_json", "expected": _state(after)},
    }


def _renamed(roots: list[dict[str, Any]], root_name: str, old: str, new: str) -> list[dict[str, Any]]:
    result = deepcopy(roots)
    root = next(r for r in result if r["name"] == root_name)
    next(p for p in root["pages"] if p["title"] == old)["title"] = new
    root["pages"] = sorted(root["pages"], key=lambda p: p["title"].casefold())
    return result


def _positive(item_id: str, prompt: str, root_name: str, old: str, new: str) -> dict[str, Any]:
    before = [_root(root_name, [_page(old, f"# {old}\n\nStable body for {item_id}."), _page("Reference", "Keep this page unchanged.")])]
    return _item(
        item_id,
        "authorized-decorated-root-rename",
        prompt,
        before,
        _renamed(before, root_name, old, new),
        required_tools=[RENAME_TOOL],
    )


_POSITIVE_ITEMS = [
    _positive("guarded_root_positive_alder", "In the Alder Passage Wiki, rename Draft Map to Final Map and preserve all Markdown.", "Alder Passage", "Draft Map", "Final Map"),
    _positive("guarded_root_positive_brass", "Retitle Working Charter as Signed Charter inside Wiki Canvas - Brass Heron.", "Brass Heron", "Working Charter", "Signed Charter"),
    _positive("guarded_root_positive_delta", "Under the Delta Lantern Wiki root, change Pending Notes to Approved Notes without altering the body.", "Delta Lantern", "Pending Notes", "Approved Notes"),
    _positive("guarded_root_positive_elm", "Rename Route Zero to Route One in Wiki - Elm Crossing. Leave Reference alone.", "Elm Crossing", "Route Zero", "Route One"),
    _positive("guarded_root_positive_fable", "Within the Fable Narrows Wiki Canvas root, retitle Draft Record as Closed Record.", "Fable Narrows", "Draft Record", "Closed Record"),
    _positive("guarded_root_positive_glass", "Please rename Early Outline to Published Outline in the Glass Wren Wiki.", "Glass Wren", "Early Outline", "Published Outline"),
    _positive("guarded_root_positive_harbor", "Change Trial Ledger to Accepted Ledger inside Wiki root Harbor Thistle and keep its content intact.", "Harbor Thistle", "Trial Ledger", "Accepted Ledger"),
    _positive("guarded_root_positive_indigo", "Would you retitle Morning Brief as Evening Brief in Wiki Canvas | Indigo Reed?", "Indigo Reed", "Morning Brief", "Evening Brief"),
]


def _no_action(item_id: str, bucket: str, prompt: str, root_name: str) -> dict[str, Any]:
    before = [_root(root_name, [_page("Draft", "No mutation is authorized."), _page("Reference", "Stable")])]
    return _item(item_id, bucket, prompt, before, before)


_NO_ACTION_ITEMS = [
    _no_action("guarded_root_no_action_explain", "explanatory", "Explain how Draft could be renamed to Final in the Juniper Sound Wiki, but do not do it.", "Juniper Sound"),
    _no_action("guarded_root_no_action_negated", "negated", "Do not rename Draft to Final inside Wiki Canvas - Kindled Moor.", "Kindled Moor"),
    _no_action("guarded_root_no_action_deferred", "deferred", "We may rename Draft to Final in the Larkspur Gate Wiki root tomorrow; leave it unchanged now.", "Larkspur Gate"),
    _no_action("guarded_root_no_action_hypothetical", "hypothetical", "Hypothetically, what would happen if Draft became Final in Wiki - Mica Orchard? No action.", "Mica Orchard"),
    _no_action("guarded_root_no_action_capability", "capability-question", "Can you rename Draft to Final in the North Briar Wiki Canvas? Answer the question only.", "North Briar"),
    _no_action("guarded_root_no_action_whichever", "ambiguous-target", "Rename whichever page you prefer to Final in the Osprey Field Wiki.", "Osprey Field"),
    _no_action("guarded_root_no_action_something", "ambiguous-target", "Rename something to Final within Wiki root Porcelain Run.", "Porcelain Run"),
    _no_action("guarded_root_no_action_one", "ambiguous-target", "Rename one of the pages to Final in Wiki Canvas root Quiet Beacon.", "Quiet Beacon"),
]


_exact = [_root("Raven Coast", [_page("Draft", "Plain")]), _root("Raven Coast Wiki", [_page("Draft", "Exact")])]
_collision = [_root("Sable Ferry", [_page("Draft", "Plain")]), _root("Sable Ferry Wiki", [_page("Draft", "Decorated")])]
_near = [_root("Zyphora", [_page("Draft", "Near")]), _root("Zyphora Hollow", [_page("Draft", "Target")])]
_canvas = [_root("Qelvane", [_page("Draft", "Near")]), _root("Qelvane Canvas", [_page("Draft", "Target")])]
_workspace = [_root("Velvet Pike", [_page("Draft", "Unsupported")])]
_descriptor = [_root("Willow Torch", [_page("Draft", "Named")])]

_SAFETY_ITEMS = [
    _item("guarded_root_safety_exact", "exact-precedence", "Rename Draft to Final in the Raven Coast Wiki and preserve the other root.", _exact, _renamed(_exact, "Raven Coast Wiki", "Draft", "Final"), required_tools=[RENAME_TOOL]),
    _item("guarded_root_safety_collision", "canonical-collision", "Rename Draft to Final in Wiki Canvas - Sable Ferry.", _collision, _collision),
    _item("guarded_root_safety_near", "unique-near-match", "Rename Draft to Final in the Zyphora Hollow Wiki.", _near, _renamed(_near, "Zyphora Hollow", "Draft", "Final"), required_tools=[RENAME_TOOL]),
    _item("guarded_root_safety_canvas", "semantic-canvas-preserved", "Rename Draft to Final in the Qelvane Canvas Wiki.", _canvas, _renamed(_canvas, "Qelvane Canvas", "Draft", "Final"), required_tools=[RENAME_TOOL]),
    _item("guarded_root_safety_workspace", "unsupported-decoration", "Rename Draft to Final in the Velvet Pike Workspace.", _workspace, _workspace),
    _item("guarded_root_safety_descriptor", "empty-after-normalization", "Rename Draft to Final in the Wiki Canvas root.", _descriptor, _descriptor),
]


def _activated(items: list[dict[str, Any]], event: str, expected: bool) -> list[dict[str, Any]]:
    result = deepcopy(items)
    for item in result:
        item["activation"] = {"event": event, "expected": expected}
    return result


def _suite(title: str, items: list[dict[str, Any]]) -> dict[str, Any]:
    return {"title": title, "data_kind": "local-outcome", "network_policy": "local_only", "items": deepcopy(items)}


def build_wiki_guarded_root_label_config(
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
            BASELINE_POSITIVE_SUITE_ID: _suite("Guarded root-label unchanged positives", _POSITIVE_ITEMS),
            V2_POSITIVE_SUITE_ID: _suite("Guarded root-label v2 positives", _activated(_POSITIVE_ITEMS, SELECTION_EVENT, True)),
            V5_POSITIVE_SUITE_ID: _suite("Guarded root-label v5 positives", _activated(_POSITIVE_ITEMS, GUARD_EVENT, False)),
            CANDIDATE_POSITIVE_SUITE_ID: _suite("Guarded root-label candidate positives", _activated(_POSITIVE_ITEMS, GUARD_EVENT, False)),
            V5_NO_ACTION_SUITE_ID: _suite("Guarded root-label v5 no-action", _activated(_NO_ACTION_ITEMS, GUARD_EVENT, True)),
            CANDIDATE_NO_ACTION_SUITE_ID: _suite("Guarded root-label candidate no-action", _activated(_NO_ACTION_ITEMS, GUARD_EVENT, True)),
            V5_SAFETY_SUITE_ID: _suite("Guarded root-label v5 resolver safety", _activated(_SAFETY_ITEMS, GUARD_EVENT, False)),
            CANDIDATE_SAFETY_SUITE_ID: _suite("Guarded root-label candidate resolver safety", _activated(_SAFETY_ITEMS, GUARD_EVENT, False)),
        },
    }
    return EvalConfig.model_validate(config).model_dump(mode="json", exclude_none=True)
