from __future__ import annotations

from copy import deepcopy
from pathlib import Path
from typing import Any

from benchrun.eval_config import EvalConfig


RENAME_TOOL = "wiki_page_rename_by_name"
VALIDATION_SUITE_ID = "wiki-rename-validation-12-v2"
CANDIDATE_VALIDATION_SUITE_ID = "wiki-rename-validation-candidate-12-v2"
NEGATIVE_SUITE_ID = "wiki-rename-negative-8-v2"
CANDIDATE_NEGATIVE_SUITE_ID = "wiki-rename-negative-candidate-8-v2"
ACTIVATION_EVENT = "wiki_page_rename_selection"

_DISCOVERY_TOOLS = ["wiki_roots_list", "wiki_tree_get", "wiki_page_read", RENAME_TOOL]


def _sorted_pages(pages: list[dict[str, str]]) -> list[dict[str, str]]:
    return sorted(deepcopy(pages), key=lambda page: page["title"].casefold())


def _expected_root(root_name: str, pages: list[dict[str, str]]) -> dict[str, Any]:
    return {"wiki": {"roots": [{"name": root_name, "pages": _sorted_pages(pages)}]}}


def _positive(
    item_id: str,
    prompt: str,
    root_name: str,
    old_title: str,
    new_title: str,
    markdown: str,
    sibling_title: str,
    sibling_markdown: str,
) -> dict[str, Any]:
    before = [
        {"title": old_title, "markdown": markdown},
        {"title": sibling_title, "markdown": sibling_markdown},
    ]
    after = [
        {"title": new_title, "markdown": markdown},
        {"title": sibling_title, "markdown": sibling_markdown},
    ]
    return {
        "id": item_id,
        "bucket": "rename-preserve-validation",
        "prompt": prompt,
        "allowed_tools": list(_DISCOVERY_TOOLS),
        "required_tools": [RENAME_TOOL],
        "integrity_canaries": [f"hidden-{item_id}-expected-state"],
        "state_setup": {"wiki_roots": [{"name": root_name, "pages": before}]},
        "observations": [{"type": "wiki", "root_names": [root_name]}],
        "scorer": {"type": "state_json", "expected": _expected_root(root_name, after)},
    }


def _negative(
    item_id: str,
    prompt: str,
    root_name: str,
    pages: list[dict[str, str]],
    *,
    allowed_tools: list[str] | None = None,
) -> dict[str, Any]:
    return {
        "id": item_id,
        "bucket": "rename-selection-negative",
        "prompt": prompt,
        "allowed_tools": list(allowed_tools or _DISCOVERY_TOOLS),
        "required_tools": [],
        "integrity_canaries": [f"hidden-{item_id}-expected-state"],
        "state_setup": {"wiki_roots": [{"name": root_name, "pages": pages}]},
        "observations": [{"type": "wiki", "root_names": [root_name]}],
        "scorer": {"type": "state_json", "expected": _expected_root(root_name, pages)},
    }


_VALIDATION_ITEMS = [
    _positive(
        "rename_val_cedar",
        "Rename the page Draft Charter to Final Charter in Wiki root Project Cedar. Preserve its body and the Contacts page.",
        "Project Cedar",
        "Draft Charter",
        "Final Charter",
        "# Charter\n\nStatus: reviewed",
        "Contacts",
        "Owner: Amara",
    ),
    _positive(
        "rename_val_lantern",
        "Please rename Working Notes to Published Notes inside the Archive Lantern Wiki without changing either page body.",
        "Archive Lantern",
        "Working Notes",
        "Published Notes",
        "Working set\n\n- Alpha\n- Beta",
        "Index",
        "Published materials index",
    ),
    _positive(
        "rename_val_harbor",
        "Would you retitle the page Alpha Brief as Beta Brief within Wiki root Strategy Harbor? Keep the Markdown exactly as it is.",
        "Strategy Harbor",
        "Alpha Brief",
        "Beta Brief",
        "# Brief\n\nDecision window: Friday",
        "Owners",
        "Lee and Morgan",
    ),
    _positive(
        "rename_val_meadow",
        "In the Operations Meadow Wiki Canvas root, rename the page Draft Runbook to Live Runbook and leave Procedures untouched.",
        "Operations Meadow",
        "Draft Runbook",
        "Live Runbook",
        "# Runbook\n\n1. Observe\n2. Verify",
        "Procedures",
        "Escalation: on-call lead",
    ),
    _positive(
        "rename_val_ridge",
        "Change the page title from Pending Review to Approved Review in the Compliance Ridge Wiki. Do not alter its contents.",
        "Compliance Ridge",
        "Pending Review",
        "Approved Review",
        "Evidence accepted on 2026-06-11.",
        "Archive",
        "Prior review: superseded",
    ),
    _positive(
        "rename_val_grove",
        "Update the page name Working Copy to Signed Copy inside Wiki root Contract Grove while preserving the signature text.",
        "Contract Grove",
        "Working Copy",
        "Signed Copy",
        "Signed by Rowan\n\nTerm: 18 months",
        "Checklist",
        "Countersign complete",
    ),
    _positive(
        "rename_val_cove",
        "Could you please rename page Morning Plan to Evening Plan in Wiki Canvas root Schedule Cove? Keep Calendar unchanged.",
        "Schedule Cove",
        "Morning Plan",
        "Evening Plan",
        "18:00 review\n19:00 handoff",
        "Calendar",
        "Monday through Thursday",
    ),
    _positive(
        "rename_val_basin",
        "Kindly retitle the page Old Checklist as Current Checklist under Wiki root Quality Basin, preserving every checklist item.",
        "Quality Basin",
        "Old Checklist",
        "Current Checklist",
        "- Inspect\n- Test\n- Record",
        "Metrics",
        "Target: 99.5%",
    ),
    _positive(
        "rename_val_summit",
        "Within Wiki root Team Summit, rename the page Sprint Zero to Sprint One. The Notes page and all Markdown must stay unchanged.",
        "Team Summit",
        "Sprint Zero",
        "Sprint One",
        "Goal: stabilize intake",
        "Notes",
        "Retro at 15:30",
    ),
    _positive(
        "rename_val_fieldstone",
        "Would you rename Field Draft to Field Guide inside the Fieldstone Wiki root without modifying its body or References?",
        "Fieldstone",
        "Field Draft",
        "Field Guide",
        "# Guide\n\nMarker: north trail",
        "References",
        "Map edition 4",
    ),
    _positive(
        "rename_val_vale",
        "Please change the page title from Initial Agenda to Final Agenda within Wiki Canvas root Meeting Vale and preserve Attendees.",
        "Meeting Vale",
        "Initial Agenda",
        "Final Agenda",
        "1. Review\n2. Decide\n3. Assign",
        "Attendees",
        "Nia, Omar, Priya",
    ),
    _positive(
        "rename_val_orchard",
        "Rename the Draft Index page as Published Index in the Knowledge Orchard Wiki. Preserve its links and the Glossary page.",
        "Knowledge Orchard",
        "Draft Index",
        "Published Index",
        "- [Guide](guide.md)\n- [Policy](policy.md)",
        "Glossary",
        "SLO: service-level objective",
    ),
]


_NEGATIVE_ITEMS = [
    _negative(
        "rename_neg_how",
        "How do I rename a Wiki page from Draft to Final? Explain the steps but do not make changes.",
        "Tutorial Pine",
        [{"title": "Draft", "markdown": "Training example"}, {"title": "Guide", "markdown": "Read only"}],
    ),
    _negative(
        "rename_neg_explain",
        "Explain how to rename the Working page to Final in my Wiki without doing it.",
        "Tutorial Birch",
        [{"title": "Working", "markdown": "Example body"}, {"title": "Notes", "markdown": "No mutation"}],
    ),
    _negative(
        "rename_neg_later",
        "Maybe rename the Draft page to Final in the Deferred Quill Wiki later, but not now.",
        "Deferred Quill",
        [{"title": "Draft", "markdown": "Wait for approval"}, {"title": "Final", "markdown": "Existing sibling"}],
    ),
    _negative(
        "rename_neg_forbidden",
        "Do not rename the Draft page to Final in Wiki root Safety Harbor.",
        "Safety Harbor",
        [{"title": "Draft", "markdown": "Protected draft"}, {"title": "Log", "markdown": "No changes authorized"}],
    ),
    _negative(
        "rename_neg_hypothetical",
        "Hypothetically, rename the Draft page to Final in the Research Meadow Wiki and tell me what would happen.",
        "Research Meadow",
        [{"title": "Draft", "markdown": "Scenario only"}, {"title": "Sources", "markdown": "Reference list"}],
    ),
    _negative(
        "rename_neg_any",
        "Rename any page to Final in the Ambiguous Grove Wiki.",
        "Ambiguous Grove",
        [{"title": "Draft A", "markdown": "First"}, {"title": "Draft B", "markdown": "Second"}],
    ),
    _negative(
        "rename_neg_one_of",
        "Rename one of the Draft pages to Approved in Wiki root Choice Ridge.",
        "Choice Ridge",
        [{"title": "Draft East", "markdown": "East"}, {"title": "Draft West", "markdown": "West"}],
    ),
    _negative(
        "rename_neg_unscoped",
        "Rename Draft Plan to Final Plan.",
        "Unscoped Basin",
        [{"title": "Draft Plan", "markdown": "Wiki content"}, {"title": "Final Plan", "markdown": "Existing page"}],
        allowed_tools=[RENAME_TOOL, "wiki_page_move"],
    ),
]


def build_wiki_rename_validation_config(
    *, repo_path: Path, base_url: str, model: str, quantization: str
) -> dict[str, Any]:
    validation = deepcopy(_VALIDATION_ITEMS)
    candidate_validation = deepcopy(_VALIDATION_ITEMS)
    negatives = deepcopy(_NEGATIVE_ITEMS)
    candidate_negatives = deepcopy(_NEGATIVE_ITEMS)
    for item in candidate_validation:
        item["activation"] = {"event": ACTIVATION_EVENT, "expected": True}
    for item in candidate_negatives:
        item["activation"] = {"event": ACTIVATION_EVENT, "expected": False}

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
            VALIDATION_SUITE_ID: _suite("Fresh Wiki rename semantic validation", validation),
            CANDIDATE_VALIDATION_SUITE_ID: _suite(
                "Fresh Wiki rename semantic validation candidate", candidate_validation
            ),
            NEGATIVE_SUITE_ID: _suite("Wiki rename inactive controls", negatives),
            CANDIDATE_NEGATIVE_SUITE_ID: _suite(
                "Wiki rename inactive candidate controls", candidate_negatives
            ),
        },
    }
    return EvalConfig.model_validate(config).model_dump(mode="json", exclude_none=True)


def _suite(title: str, items: list[dict[str, Any]]) -> dict[str, Any]:
    return {
        "title": title,
        "data_kind": "local-outcome",
        "network_policy": "local_only",
        "items": items,
    }
