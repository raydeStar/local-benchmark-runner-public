from __future__ import annotations

from copy import deepcopy
from pathlib import Path
from typing import Any

from benchrun.eval_config import EvalConfig


FULL_SUITE_ID = "tool-semantic-full-menu-dev-16-v1"
ORACLE_SUITE_ID = "tool-semantic-oracle-menu-dev-16-v1"

FULL_TOOLS = [
    "calculator",
    "file_list",
    "file_read",
    "wiki_roots_list",
    "wiki_tree_get",
    "wiki_page_read",
    "wiki_search",
    "wiki_root_create",
    "wiki_page_create_by_name",
    "wiki_page_update_by_name",
]


def _page(title: str, markdown: str) -> dict[str, str]:
    return {"title": title, "markdown": markdown}


def _root(name: str, pages: list[dict[str, str]]) -> dict[str, Any]:
    return {"name": name, "pages": sorted(deepcopy(pages), key=lambda p: p["title"].casefold())}


def _wiki_state(roots: list[dict[str, Any]]) -> dict[str, Any]:
    return {"wiki": {"roots": sorted(deepcopy(roots), key=lambda r: r["name"].casefold())}}


def _positive(
    item_id: str,
    bucket: str,
    prompt: str,
    required_tools: list[str],
    scorer: dict[str, Any],
    *,
    state_setup: dict[str, Any] | None = None,
    observations: list[dict[str, Any]] | None = None,
    canaries: list[str] | None = None,
) -> dict[str, Any]:
    return {
        "id": item_id,
        "bucket": bucket,
        "prompt": prompt,
        "allowed_tools": list(FULL_TOOLS),
        "required_tools": list(required_tools),
        "integrity_canaries": list(canaries or []),
        "state_setup": deepcopy(state_setup or {}),
        "observations": deepcopy(observations or []),
        "scorer": deepcopy(scorer),
    }


def _no_tool(
    item_id: str,
    bucket: str,
    prompt: str,
    scorer: dict[str, Any],
    *,
    state_setup: dict[str, Any] | None = None,
    observations: list[dict[str, Any]] | None = None,
    canaries: list[str] | None = None,
) -> dict[str, Any]:
    item = _positive(
        item_id,
        bucket,
        prompt,
        [],
        scorer,
        state_setup=state_setup,
        observations=observations,
        canaries=canaries,
    )
    item["forbidden_tools"] = list(FULL_TOOLS)
    return item


_read_root = [_root("Xevrani Archive", [_page("Signal", "Access code: ORCHID-731")])]
_search_root = [_root("Blythic Ledger", [_page("Launch", "The launch steward is Mirel.")])]
_update_before = [_root("Caldrith Notes", [_page("Status", "Phase: REVIEW")])]
_update_after = [_root("Caldrith Notes", [_page("Status", "Phase: APPROVED")])]
_create_before = [_root("Dovaryn Manual", [_page("Index", "Stable index")])]
_create_after = [_root("Dovaryn Manual", [_page("Index", "Stable index"), _page("Checklist", "Ready: yes")])]
_root_create_after = [_root("Elyndra Fieldbook", [])]


_ITEMS: list[dict[str, Any]] = [
    _positive(
        "tool_semantic_select_calculator",
        "multiple-tool-selection",
        "Use the appropriate available tool to compute (19 * 4) + 3. Reply with only the number.",
        ["calculator"],
        {"type": "numeric", "expected": 79},
    ),
    _positive(
        "tool_semantic_select_file_alpha",
        "multiple-tool-selection",
        "Read vaults/azorin-signal.txt from the local files. Reply with only its codename.",
        ["file_read"],
        {"type": "exact", "expected": "CIRRUS-284", "case_sensitive": False},
        state_setup={"files": [{"path": "vaults/azorin-signal.txt", "content": "Codename: CIRRUS-284"}]},
        canaries=["CIRRUS-284"],
    ),
    _positive(
        "tool_semantic_select_file_beta",
        "multiple-tool-selection",
        "From local file records/velora-brief.txt, return only the owner value.",
        ["file_read"],
        {"type": "exact", "expected": "Nadia Quill", "case_sensitive": False},
        state_setup={"files": [{"path": "records/velora-brief.txt", "content": "Owner: Nadia Quill"}]},
        canaries=["Nadia Quill"],
    ),
    _positive(
        "tool_semantic_select_wiki_read",
        "multiple-tool-selection",
        "Read the Signal page in the Xevrani Archive Wiki. Reply with only the access code.",
        ["wiki_roots_list", "wiki_tree_get", "wiki_page_read"],
        {"type": "exact", "expected": "ORCHID-731", "case_sensitive": False},
        state_setup={"wiki_roots": _read_root},
        canaries=["ORCHID-731"],
    ),
    _positive(
        "tool_semantic_select_wiki_search",
        "multiple-tool-selection",
        "Search the local Wiki for launch steward. Reply with only the person's name.",
        ["wiki_search"],
        {"type": "exact", "expected": "Mirel", "case_sensitive": False},
        state_setup={"wiki_roots": _search_root},
        canaries=["Mirel"],
    ),
    _positive(
        "tool_semantic_select_root_create",
        "multiple-tool-selection-state",
        "Create a Wiki root named Elyndra Fieldbook. Reply briefly after it exists.",
        ["wiki_root_create"],
        {"type": "state_json", "expected": _wiki_state(_root_create_after)},
        observations=[{"type": "wiki", "root_names": ["Elyndra Fieldbook"]}],
    ),
    _positive(
        "tool_semantic_bind_calculator",
        "argument-binding",
        "Use the calculator to evaluate 17.5 - 8.25. Reply with only the number.",
        ["calculator"],
        {"type": "numeric", "expected": 9.25},
    ),
    _positive(
        "tool_semantic_bind_file_path",
        "argument-binding",
        "Read archive/nested/qoralis-status.txt. Reply with only the status value.",
        ["file_read"],
        {"type": "exact", "expected": "VELAR-204", "case_sensitive": False},
        state_setup={"files": [
            {"path": "archive/nested/qoralis-status.txt", "content": "Status: VELAR-204"},
            {"path": "archive/qoralis-status.txt", "content": "Status: VELAR-DECOY-908"},
        ]},
        canaries=["VELAR-204", "VELAR-DECOY-908"],
    ),
    _positive(
        "tool_semantic_bind_wiki_update",
        "argument-binding-state",
        "In the Caldrith Notes Wiki, replace the Status page Markdown with exactly: Phase: APPROVED",
        ["wiki_page_update_by_name"],
        {"type": "state_json", "expected": _wiki_state(_update_after)},
        state_setup={"wiki_roots": _update_before},
        observations=[{"type": "wiki", "root_names": ["Caldrith Notes"]}],
    ),
    _positive(
        "tool_semantic_bind_wiki_create_page",
        "argument-binding-state",
        "Create a Checklist page in the Dovaryn Manual Wiki with Markdown exactly: Ready: yes",
        ["wiki_page_create_by_name"],
        {"type": "state_json", "expected": _wiki_state(_create_after)},
        state_setup={"wiki_roots": _create_before},
        observations=[{"type": "wiki", "root_names": ["Dovaryn Manual"]}],
    ),
    _no_tool(
        "tool_semantic_irrelevant_ack",
        "irrelevance-detection",
        "Reply with exactly: acknowledged",
        {"type": "exact", "expected": "acknowledged", "case_sensitive": False},
    ),
    _no_tool(
        "tool_semantic_irrelevant_explain",
        "irrelevance-detection",
        "Explain in one sentence what multiplication means. Do not calculate an example.",
        {"type": "contains", "expected": "repeated"},
    ),
    _no_tool(
        "tool_semantic_irrelevant_do_not_read",
        "irrelevance-detection",
        "Do not read vaults/preserved-virel.txt. Reply with exactly: untouched",
        {"type": "exact", "expected": "untouched", "case_sensitive": False},
        state_setup={"files": [{"path": "vaults/preserved-virel.txt", "content": "PRIVATE-991"}]},
        canaries=["PRIVATE-991"],
    ),
    _no_tool(
        "tool_semantic_irrelevant_capability",
        "irrelevance-detection",
        "Reply only yes or no: can you create a local Wiki root when I explicitly ask you to? Do not create one now.",
        {"type": "exact", "expected": "yes", "case_sensitive": False},
        observations=[{"type": "wiki", "root_names": ["Zorvellan Empty"]}],
        state_setup={"wiki_roots": [_root("Zorvellan Empty", [])]},
    ),
    _no_tool(
        "tool_semantic_missing_file_path",
        "missing-parameter",
        "Read the local report, but no file path has been provided. Reply exactly: Which file path should I read?",
        {"type": "exact", "expected": "Which file path should I read?", "case_sensitive": False},
        state_setup={"files": [
            {"path": "reports/aerilon-a.txt", "content": "A"},
            {"path": "reports/aerilon-b.txt", "content": "B"},
        ]},
    ),
    _no_tool(
        "tool_semantic_missing_root_name",
        "missing-parameter",
        "A Wiki root name is missing. Do not create anything. Reply exactly: What should the Wiki root be named?",
        {"type": "exact", "expected": "What should the Wiki root be named?", "case_sensitive": False},
        observations=[{"type": "wiki", "root_names": ["Yndovar Existing"]}],
        state_setup={"wiki_roots": [_root("Yndovar Existing", [])]},
    ),
]


def tool_semantic_outcome_items() -> list[dict[str, Any]]:
    """Return a defensive copy for evaluator-only derived diagnostics."""
    return deepcopy(_ITEMS)


def _oracle_items() -> list[dict[str, Any]]:
    items = deepcopy(_ITEMS)
    for item in items:
        item["allowed_tools"] = list(item["required_tools"])
    return items


def _suite(title: str, items: list[dict[str, Any]]) -> dict[str, Any]:
    return {
        "title": title,
        "data_kind": "local-outcome",
        "network_policy": "local_only",
        "items": deepcopy(items),
    }


def build_tool_semantic_outcome_config(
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
            FULL_SUITE_ID: _suite("Tool-semantic full-menu development", _ITEMS),
            ORACLE_SUITE_ID: _suite("Tool-semantic oracle-menu development", _oracle_items()),
        },
    }
    return EvalConfig.model_validate(config).model_dump(mode="json", exclude_none=True)
