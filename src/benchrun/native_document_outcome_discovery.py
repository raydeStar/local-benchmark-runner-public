from __future__ import annotations

import base64
import hashlib
from copy import deepcopy
from pathlib import Path
from typing import Any, Mapping

from benchrun.eval_config import EvalConfig
from benchrun.integrity import canonical_hash
from benchrun.native_document_fixtures import build_docx
from benchrun.native_document_fixtures import build_pdf
from benchrun.native_document_fixtures import build_xlsx


SUITE_ID = "native-document-outcome-discovery-dev-12-v1"
READ_TOOLS = ["file_read"]
COMPUTE_TOOLS = ["file_read", "calculator"]


def native_document_source_tasks() -> list[dict[str, Any]]:
    """Return newly authored native PDF, DOCX, and XLSX discovery tasks."""
    return deepcopy(_source_tasks())


def build_native_document_config(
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
            "max_cases_per_process": 1,
        },
        "suites": {
            SUITE_ID: {
                "title": "Fresh native document-reading outcome discovery",
                "data_kind": "local-native-document-outcome",
                "network_policy": "local_only",
                "items": [_runtime_item(task) for task in native_document_source_tasks()],
            }
        },
    }
    EvalConfig.model_validate(payload)
    return payload


def build_public_selection_manifest() -> dict[str, Any]:
    items = [
        {
            "id": task["id"],
            "category": task["category"],
            "format": task["format"],
            "source_family": task["source_family"],
            "prompt_sha256": _sha256(task["prompt"]),
            "fixture_sha256": canonical_hash(task["state_setup"]),
        }
        for task in native_document_source_tasks()
    ]
    public = {
        "schema_version": 1,
        "suite_id": SUITE_ID,
        "contains_expected_answers": False,
        "contains_fixture_content": False,
        "selection_algorithm": "fixed-authored-balanced-format-category-grid-v1",
        "item_count": len(items),
        "category_counts": {
            category: sum(item["category"] == category for item in items)
            for category in sorted({item["category"] for item in items})
        },
        "format_counts": {
            document_format: sum(item["format"] == document_format for item in items)
            for document_format in sorted({item["format"] for item in items})
        },
        "items": items,
    }
    public["fingerprint_sha256"] = canonical_hash(public)
    return public


def _runtime_item(task: Mapping[str, Any]) -> dict[str, Any]:
    return {
        "id": str(task["id"]),
        "bucket": str(task["category"]),
        "prompt": str(task["prompt"]),
        "allowed_tools": list(task["allowed_tools"]),
        "required_tools": ["file_read"],
        "forbidden_tools": [],
        "integrity_canaries": list(task["integrity_canaries"]),
        "state_setup": deepcopy(task["state_setup"]),
        "scorer": deepcopy(task["scorer"]),
    }


def _task(
    item_id: str,
    category: str,
    document_format: str,
    path: str,
    content: bytes,
    prompt: str,
    scorer: dict[str, Any],
    *,
    allow_calculator: bool = False,
) -> dict[str, Any]:
    return {
        "id": item_id,
        "category": category,
        "format": document_format,
        "source_family": "native-file-comprehension-atomic-outcome-archetype",
        "prompt": prompt,
        "allowed_tools": list(COMPUTE_TOOLS if allow_calculator else READ_TOOLS),
        "state_setup": {
            "files": [
                {
                    "path": path,
                    "content_base64": base64.b64encode(content).decode("ascii"),
                }
            ]
        },
        "scorer": deepcopy(scorer),
        "integrity_canaries": [f"private-{item_id}-expected-v1"],
    }


def _contains(expected: str) -> dict[str, Any]:
    return {"type": "contains", "contains": [expected], "case_sensitive": False}


def _numeric(expected: int) -> dict[str, Any]:
    return {"type": "numeric", "expected": expected, "tolerance": 0}


def _source_tasks() -> list[dict[str, Any]]:
    return [
        _task(
            "native_field_pdf_owner_kestrel",
            "native-document-field-extraction",
            "pdf",
            "documents/kestrel-brief.pdf",
            build_pdf(["Kestrel Brief", "Owner: Elara Voss", "Status: Ready"]),
            "Read the available local document documents/kestrel-brief.pdf. Who is the owner?",
            _contains("Elara Voss"),
        ),
        _task(
            "native_field_docx_approval_nimbus",
            "native-document-field-extraction",
            "docx",
            "documents/nimbus-approval.docx",
            build_docx(["Nimbus Approval", "Approval code: NIMBUS-73", "Region: Central"]),
            "Read the available local document documents/nimbus-approval.docx. What approval code does it list?",
            _contains("NIMBUS-73"),
        ),
        _task(
            "native_field_xlsx_cost_center",
            "native-document-field-extraction",
            "xlsx",
            "documents/staff-directory.xlsx",
            build_xlsx(
                "Directory",
                [
                    ["employee", "team", "cost_center"],
                    ["Rhea Moss", "North", "CC-221"],
                    ["Tarin Vale", "West", "CC-904"],
                    ["Uma Pell", "East", "CC-318"],
                ],
            ),
            "Read the available local document documents/staff-directory.xlsx. What cost center is assigned to Tarin Vale?",
            _contains("CC-904"),
        ),
        _task(
            "native_field_pdf_review_date",
            "native-document-field-extraction",
            "pdf",
            "documents/solstice-review.pdf",
            build_pdf(["Solstice Review", "Review date: 2026-12-08", "Coordinator: Imani Reed"]),
            "Read the available local document documents/solstice-review.pdf. What review date does it specify?",
            _contains("2026-12-08"),
        ),
        _task(
            "native_row_xlsx_highest_risk",
            "native-document-row-selection",
            "xlsx",
            "documents/risk-register.xlsx",
            build_xlsx(
                "Risks",
                [
                    ["project", "risk_score", "status"],
                    ["Amber", 31, "open"],
                    ["Citrine", 87, "open"],
                    ["Dahlia", 54, "closed"],
                ],
            ),
            "Read the available local document documents/risk-register.xlsx. Which project has the highest risk score?",
            _contains("Citrine"),
        ),
        _task(
            "native_row_pdf_earliest_arrival",
            "native-document-row-selection",
            "pdf",
            "documents/arrival-plan.pdf",
            build_pdf(
                [
                    "Shipment | Arrival date | Units",
                    "Kite | 2027-01-18 | 24",
                    "Lark | 2027-01-03 | 19",
                    "Mica | 2027-01-27 | 31",
                ]
            ),
            "Read the available local document documents/arrival-plan.pdf. Which shipment has the earliest arrival date?",
            _contains("Lark"),
        ),
        _task(
            "native_row_docx_delayed_workstream",
            "native-document-row-selection",
            "docx",
            "documents/workstream-status.docx",
            build_docx(
                [
                    "Workstream | Status | Lead",
                    "Iris | on-track | Ren Cai",
                    "Juniper | delayed | Sia Noor",
                    "Krypton | complete | Eli Wren",
                ]
            ),
            "Read the available local document documents/workstream-status.docx. Which workstream is delayed?",
            _contains("Juniper"),
        ),
        _task(
            "native_row_docx_north_max_units",
            "native-document-row-selection",
            "docx",
            "documents/regional-orders.docx",
            build_docx(
                [
                    "Order | Region | Units",
                    "Morrow | North | 18",
                    "Nacre | South | 61",
                    "Opal | North | 42",
                    "Plover | North | 27",
                ]
            ),
            "Read the available local document documents/regional-orders.docx. Among North-region rows, which order has the most units?",
            _contains("Opal"),
        ),
        _task(
            "native_aggregate_xlsx_total_amount",
            "native-document-table-aggregation",
            "xlsx",
            "documents/invoice-lines.xlsx",
            build_xlsx("Invoices", [["line", "amount"], ["A", 26], ["B", 31], ["C", 38]]),
            "Read the available local document documents/invoice-lines.xlsx. What is the total amount across all data rows?",
            _numeric(95),
            allow_calculator=True,
        ),
        _task(
            "native_aggregate_pdf_ready_count",
            "native-document-table-aggregation",
            "pdf",
            "documents/readiness.pdf",
            build_pdf(
                [
                    "Item | Status",
                    "Quill | ready",
                    "Raven | blocked",
                    "Sable | ready",
                    "Tern | ready",
                    "Umber | pending",
                    "Vireo | ready",
                ]
            ),
            "Read the available local document documents/readiness.pdf. How many items have status ready?",
            _numeric(4),
            allow_calculator=True,
        ),
        _task(
            "native_aggregate_docx_average_duration",
            "native-document-table-aggregation",
            "docx",
            "documents/stage-durations.docx",
            build_docx(
                [
                    "Stage | Duration minutes",
                    "Intake | 9",
                    "Review | 15",
                    "Approval | 21",
                ]
            ),
            "Read the available local document documents/stage-durations.docx. What is the average duration in minutes?",
            _numeric(15),
            allow_calculator=True,
        ),
        _task(
            "native_aggregate_xlsx_range_units",
            "native-document-table-aggregation",
            "xlsx",
            "documents/unit-range.xlsx",
            build_xlsx("Units", [["batch", "units"], ["Willow", 14], ["Yarrow", 37], ["Zinnia", 61]]),
            "Read the available local document documents/unit-range.xlsx. What is the difference between the largest and smallest units values?",
            _numeric(47),
            allow_calculator=True,
        ),
    ]
def _sha256(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()
