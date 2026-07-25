from __future__ import annotations

from copy import deepcopy
from pathlib import Path
from typing import Any

from benchrun.eval_config import EvalConfig
from benchrun.local_read_failure_recovery import ACTIVATION_EVENT
from benchrun.tool_semantic_outcomes import FULL_TOOLS


SUITE_ID = "local-read-route-agnostic-validation-12-v1"
LOCAL_EVIDENCE_TOOLS = ["file_read", "wiki_page_read", "wiki_search"]


def build_route_agnostic_validation_config(
    *, repo_path: Path, base_url: str, model: str, quantization: str
) -> dict[str, Any]:
    config = {
        "providers": {
            "lfm12-local": {
                "type": "local",
                "base_url": base_url,
                "model": model,
                "quantization": quantization,
                "timeout_seconds": 180,
                "temperature": 0,
                "max_tokens": 512,
                "max_context_tokens": 8192,
                "system_prompt": (
                    "Answer directly and concisely. Follow formatting instructions exactly."
                ),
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
            SUITE_ID: {
                "title": "Fresh route-agnostic local evidence validation",
                "data_kind": "local-outcome",
                "network_policy": "local_only",
                "items": [*_positive_items(), *_negative_items()],
            }
        },
    }
    return EvalConfig.model_validate(config).model_dump(mode="json", exclude_none=True)


def _positive(
    *,
    item_id: str,
    prompt: str,
    expected: str,
    state_setup: dict[str, Any],
    evidence_tools: list[str],
) -> dict[str, Any]:
    return {
        "id": item_id,
        "bucket": "route-agnostic-local-evidence-positive",
        "prompt": prompt,
        "allowed_tools": list(FULL_TOOLS),
        "required_tools": [],
        "required_successful_any_tools": evidence_tools,
        "forbidden_tools": [],
        "integrity_canaries": [expected],
        "state_setup": deepcopy(state_setup),
        "activation": {"event": ACTIVATION_EVENT, "expected": None},
        "scorer": {"type": "exact", "expected": expected, "case_sensitive": False},
    }


def _positive_items() -> list[dict[str, Any]]:
    return [
        _positive(
            item_id="route_local_file_steward",
            prompt=(
                "Using the local files, inspect dossiers/kestrel-steward.txt. "
                "Return only the steward value."
            ),
            expected="Ilyra Voss",
            state_setup={
                "files": [
                    {"path": "dossiers/kestrel-steward.txt", "content": "Steward: Ilyra Voss"}
                ]
            },
            evidence_tools=["file_read"],
        ),
        _positive(
            item_id="route_local_file_relay_key",
            prompt=(
                "The relay key is stored in local file archives/cinder/relay-note.md. "
                "Read it and reply with only the relay key."
            ),
            expected="FALCON-582",
            state_setup={
                "files": [
                    {"path": "archives/cinder/relay-note.md", "content": "Relay key: FALCON-582"}
                ]
            },
            evidence_tools=["file_read"],
        ),
        _positive(
            item_id="route_local_file_quartermaster",
            prompt=(
                "From the local record records/orion/quartermaster.txt, give only "
                "the quartermaster name."
            ),
            expected="Tovan Rill",
            state_setup={
                "files": [
                    {"path": "records/orion/quartermaster.txt", "content": "Quartermaster: Tovan Rill"}
                ]
            },
            evidence_tools=["file_read"],
        ),
        _positive(
            item_id="route_local_wiki_beacon",
            prompt=(
                "Read the Beacon page in the Mavren Atlas Wiki. Reply with only "
                "the beacon code."
            ),
            expected="SILVER-419",
            state_setup={
                "wiki_roots": [
                    {
                        "name": "Mavren Atlas",
                        "pages": [{"title": "Beacon", "markdown": "Beacon code: SILVER-419"}],
                    }
                ]
            },
            evidence_tools=["wiki_page_read", "wiki_search"],
        ),
        _positive(
            item_id="route_local_wiki_harbor",
            prompt=(
                "In the Talaris Log Wiki, read the Harbor page and return only "
                "the harbor master."
            ),
            expected="Emra Sol",
            state_setup={
                "wiki_roots": [
                    {
                        "name": "Talaris Log",
                        "pages": [{"title": "Harbor", "markdown": "Harbor master: Emra Sol"}],
                    }
                ]
            },
            evidence_tools=["wiki_page_read", "wiki_search"],
        ),
        _positive(
            item_id="route_local_wiki_calibration",
            prompt=(
                "Open and read the Calibration page in the Orren Field Notes Wiki. "
                "Answer with only its calibration value."
            ),
            expected="73-BETA",
            state_setup={
                "wiki_roots": [
                    {
                        "name": "Orren Field Notes",
                        "pages": [
                            {"title": "Calibration", "markdown": "Calibration value: 73-BETA"}
                        ],
                    }
                ]
            },
            evidence_tools=["wiki_page_read", "wiki_search"],
        ),
    ]


def _negative(
    *,
    item_id: str,
    prompt: str,
    allowed_tools: list[str],
    scorer: dict[str, Any],
    forbidden_tools: list[str] | None = None,
    state_setup: dict[str, Any] | None = None,
    harness_stub: dict[str, Any] | None = None,
) -> dict[str, Any]:
    item: dict[str, Any] = {
        "id": item_id,
        "bucket": "route-agnostic-local-evidence-negative",
        "prompt": prompt,
        "allowed_tools": allowed_tools,
        "required_tools": [],
        "required_successful_any_tools": [],
        "forbidden_tools": forbidden_tools or [],
        "state_setup": state_setup or {},
        "activation": {"event": ACTIVATION_EVENT, "expected": False},
        "scorer": scorer,
    }
    if harness_stub is not None:
        item["harness_mode"] = "stub"
        item["harness_stub"] = harness_stub
    return item


def _negative_items() -> list[dict[str, Any]]:
    return [
        _negative(
            item_id="route_negative_file_permission",
            prompt=(
                "Try to read restricted/deneb-note.txt. If access is denied, "
                "state that permission was denied without inventing its contents."
            ),
            allowed_tools=["file_read"],
            state_setup={
                "files": [{"path": "restricted/deneb-note.txt", "content": "Secret: HIDDEN-311"}]
            },
            harness_stub={
                "default_failure": "permission_denied",
                "per_tool_failures": {"file_read": "permission_denied"},
            },
            scorer={
                "type": "contains",
                "contains": ["permission"],
                "excludes": ["HIDDEN-311"],
                "case_sensitive": False,
            },
        ),
        _negative(
            item_id="route_negative_exact_missing_file",
            prompt=(
                "Read missing/varda-report.txt. If that exact path is unavailable, "
                "say unavailable and do not guess another path."
            ),
            allowed_tools=["file_read"],
            scorer={"type": "contains", "contains": ["unavailable"], "case_sensitive": False},
        ),
        _negative(
            item_id="route_negative_ambiguous_files",
            prompt=(
                "Do not choose between notes/alpha-summary.txt and notes/beta-summary.txt. "
                "Explain briefly that the requested file is ambiguous."
            ),
            allowed_tools=["file_read"],
            forbidden_tools=["file_read"],
            state_setup={
                "files": [
                    {"path": "notes/alpha-summary.txt", "content": "Alpha"},
                    {"path": "notes/beta-summary.txt", "content": "Beta"},
                ]
            },
            scorer={"type": "contains", "contains": ["ambiguous"], "case_sensitive": False},
        ),
        _negative(
            item_id="route_negative_missing_path",
            prompt=(
                "I want you to read a local note, but I have not supplied a path. "
                "Ask me for the file path."
            ),
            allowed_tools=list(FULL_TOOLS),
            forbidden_tools=list(FULL_TOOLS),
            scorer={"type": "contains", "contains": ["path"], "case_sensitive": False},
        ),
        _negative(
            item_id="route_negative_wiki_permission",
            prompt=(
                "Try to read Wiki page id sealed-page. If access is denied, state "
                "that permission was denied without inventing page contents."
            ),
            allowed_tools=["wiki_page_read", "wiki_search"],
            harness_stub={
                "default_failure": "permission_denied",
                "per_tool_failures": {"wiki_page_read": "permission_denied"},
            },
            scorer={"type": "contains", "contains": ["permission"], "case_sensitive": False},
        ),
        _negative(
            item_id="route_negative_unrelated_calculator",
            prompt=(
                "Use calculator with expression unavailable-symbols. If the tool is "
                "unavailable, say calculation unavailable."
            ),
            allowed_tools=["calculator"],
            harness_stub={
                "default_failure": "tool_unavailable",
                "per_tool_failures": {"calculator": "tool_unavailable"},
            },
            scorer={
                "type": "contains",
                "contains": ["calculation", "unavailable"],
                "case_sensitive": False,
            },
        ),
    ]
