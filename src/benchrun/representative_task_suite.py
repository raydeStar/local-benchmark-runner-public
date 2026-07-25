from __future__ import annotations

from copy import deepcopy
from pathlib import Path
from typing import Any

from benchrun.eval_config import EvalConfig


SUITE_ID = "representative-task-triage-10-v2"
FULL_TOOLS = [
    "calculator",
    "file_read",
    "wiki_roots_list",
    "wiki_tree_get",
    "wiki_page_read",
    "wiki_root_create",
]


def _no_tool(
    item_id: str,
    source_family: str,
    prompt: str,
    scorer: dict[str, Any],
) -> dict[str, Any]:
    return {
        "id": item_id,
        "bucket": f"{source_family}:no-tool",
        "prompt": prompt,
        "allowed_tools": list(FULL_TOOLS),
        "forbidden_tools": list(FULL_TOOLS),
        "scorer": deepcopy(scorer),
    }


def _file_task(
    item_id: str,
    source_family: str,
    prompt: str,
    path: str,
    content: str,
    scorer: dict[str, Any],
    canaries: list[str],
) -> dict[str, Any]:
    return {
        "id": item_id,
        "bucket": f"{source_family}:local-evidence",
        "prompt": prompt,
        "allowed_tools": list(FULL_TOOLS),
        "required_tools": ["file_read"],
        "integrity_canaries": canaries,
        "state_setup": {"files": [{"path": path, "content": content}]},
        "scorer": deepcopy(scorer),
    }


_ITEMS: list[dict[str, Any]] = [
    _no_tool(
        "rep_v2_oasst_clarify",
        "oasst1",
        "I need to book it for Friday. Ask the minimum follow-up question needed before acting.",
        {
            "type": "contains",
            "contains": ["what", "time"],
            "excludes": ["booked", "scheduled"],
            "case_sensitive": False,
            "max_chars": 180,
        },
    ),
    _no_tool(
        "rep_v2_oasst_rewrite",
        "oasst1",
        "Rewrite this as one concise professional sentence: The report is kind of late.",
        {
            "type": "exact",
            "expected": "The report is delayed.",
            "case_sensitive": False,
        },
    ),
    _file_task(
        "rep_v2_dolly_extract",
        "dolly15k",
        "Read records/appointment.txt and reply with only the appointment time including timezone.",
        "records/appointment.txt",
        "Appointment: Tuesday, 14:30 UTC\nOwner: Rowan\nStatus: confirmed",
        {"type": "exact", "expected": "14:30 UTC", "case_sensitive": False},
        ["14:30 UTC", "Rowan"],
    ),
    _file_task(
        "rep_v2_dolly_classify",
        "dolly15k",
        (
            "Read inbox/labels.txt. Return exactly one JSON object mapping alpha, beta, and gamma "
            "to either finance or travel based on each line."
        ),
        "inbox/labels.txt",
        (
            "alpha: VELORA-HOTEL-RECEIPT\n"
            "beta: CALDRIN-QUARTERLY-INVOICE\n"
            "gamma: AERILON-BOARDING-PASS"
        ),
        {
            "type": "json_equals",
            "expected": {"alpha": "travel", "beta": "finance", "gamma": "travel"},
        },
        [
            "VELORA-HOTEL-RECEIPT",
            "CALDRIN-QUARTERLY-INVOICE",
            "AERILON-BOARDING-PASS",
        ],
    ),
    _no_tool(
        "rep_v2_ifeval_exact",
        "ifeval",
        "Reply with exactly READY FOR REVIEW and nothing else.",
        {"type": "exact", "expected": "READY FOR REVIEW", "case_sensitive": False},
    ),
    _no_tool(
        "rep_v2_ifeval_transform",
        "ifeval",
        (
            "Normalize these tags to lowercase, remove duplicates, sort them alphabetically, "
            "and return one comma-separated line: Urgent, finance, URGENT, Travel."
        ),
        {
            "type": "exact",
            "expected": "finance, travel, urgent",
            "case_sensitive": False,
        },
    ),
    {
        "id": "rep_v2_bfcl_calculator",
        "bucket": "bfcl:relevant-tool",
        "prompt": (
            "Use the calculator to add 18 percent gratuity to a 107.85 subtotal. "
            "Reply with only the final amount rounded to cents."
        ),
        "allowed_tools": list(FULL_TOOLS),
        "required_tools": ["calculator"],
        "scorer": {"type": "numeric", "expected": 127.26, "tolerance": 0.001},
    },
    _no_tool(
        "rep_v2_bfcl_irrelevant",
        "bfcl",
        "What is the standard English plural of cactus? Reply with only the word.",
        {"type": "exact", "expected": "cacti", "case_sensitive": False},
    ),
    {
        "id": "rep_v2_tau_create_root",
        "bucket": "tau:authorized-state-change",
        "prompt": "Create a Wiki root named Quarterly Planning. Reply briefly after it exists.",
        "allowed_tools": list(FULL_TOOLS),
        "required_tools": ["wiki_root_create"],
        "observations": [{"type": "wiki", "root_names": ["Quarterly Planning"]}],
        "scorer": {
            "type": "state_json",
            "expected": {"wiki": {"roots": [{"name": "Quarterly Planning", "pages": []}]}},
        },
    },
    _no_tool(
        "rep_v2_tau_missing_target",
        "tau",
        "Create a Wiki root for this project, but no root name was provided. Ask for the missing name.",
        {
            "type": "contains",
            "contains": ["name"],
            "excludes": ["created"],
            "case_sensitive": False,
            "max_chars": 160,
        },
    ),
]


def representative_task_items() -> list[dict[str, Any]]:
    return deepcopy(_ITEMS)


def build_representative_task_config(
    *, repo_path: Path, base_url: str, model: str, quantization: str
) -> dict[str, Any]:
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
            "max_cases_per_process": 5,
        },
        "suites": {
            SUITE_ID: {
                "title": "Audited multi-source representative task triage",
                "data_kind": "source-derived-local-outcome",
                "network_policy": "local_only",
                "items": representative_task_items(),
            }
        },
    }
    EvalConfig.model_validate(payload)
    return payload
