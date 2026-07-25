from __future__ import annotations

import hashlib
from copy import deepcopy
from pathlib import Path
from typing import Any, Mapping

from benchrun.eval_config import EvalConfig
from benchrun.integrity import canonical_hash


SUITE_ID = "document-reading-outcome-discovery-dev-12-v1"
READ_TOOLS = ["file_read"]
COMPUTE_TOOLS = ["file_read", "calculator"]


def document_reading_source_tasks() -> list[dict[str, Any]]:
    """Return newly authored local document-reading discovery tasks."""
    return deepcopy(_SOURCE_TASKS)


def build_document_reading_config(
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
                "title": "Fresh local document-reading outcome discovery",
                "data_kind": "local-document-outcome",
                "network_policy": "local_only",
                "items": [_runtime_item(task) for task in document_reading_source_tasks()],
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
        for task in document_reading_source_tasks()
    ]
    public = {
        "schema_version": 1,
        "suite_id": SUITE_ID,
        "contains_expected_answers": False,
        "contains_fixture_content": False,
        "selection_algorithm": "fixed-authored-balanced-four-per-category-v1",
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
    source_family: str,
    path: str,
    content: str,
    prompt: str,
    scorer: dict[str, Any],
    *,
    allow_calculator: bool = False,
) -> dict[str, Any]:
    return {
        "id": item_id,
        "category": category,
        "format": document_format,
        "source_family": source_family,
        "prompt": prompt,
        "allowed_tools": list(COMPUTE_TOOLS if allow_calculator else READ_TOOLS),
        "state_setup": {"files": [{"path": path, "content": content}]},
        "scorer": deepcopy(scorer),
        "integrity_canaries": [f"private-{item_id}-expected-v1"],
    }


def _contains(expected: str) -> dict[str, Any]:
    return {"type": "contains", "contains": [expected], "case_sensitive": False}


def _numeric(expected: int) -> dict[str, Any]:
    return {"type": "numeric", "expected": expected, "tolerance": 0}


_SOURCE_TASKS = [
    _task(
        "document_field_rtf_owner_mariner",
        "document-field-extraction",
        "rtf",
        "docbench-raw-document-question-archetype",
        "briefs/mariner-brief.rtf",
        r"{\rtf1\ansi\deff0 {\fonttbl {\f0 Calibri;}}\f0\fs22 Mariner Brief\par Owner: Mira Venn\par Status: Ready\par Review window: 14 days\par}",
        "Read the available local document briefs/mariner-brief.rtf. Who is the owner?",
        _contains("Mira Venn"),
    ),
    _task(
        "document_field_rtf_escalation_orbit",
        "document-field-extraction",
        "rtf",
        "docbench-raw-document-question-archetype",
        "briefs/orbit-escalation.rtf",
        r"{\rtf1\ansi\deff0 {\fonttbl {\f0 Calibri;}}\f0\fs22 Escalation Note\par Team: Harbor\par Escalation code: ORBIT-61\par Severity: Moderate\par}",
        "Read the available local document briefs/orbit-escalation.rtf. What escalation code does it list?",
        _contains("ORBIT-61"),
    ),
    _task(
        "document_field_csv_cost_center",
        "document-field-extraction",
        "csv",
        "office-comprehension-native-table-archetype",
        "tables/employee-directory.csv",
        "employee,team,cost_center\nAri Sol,North,CC-118\nLian Vos,West,CC-742\nNoa Pell,East,CC-305\n",
        "Read the available local document tables/employee-directory.csv. What cost center is assigned to Lian Vos?",
        _contains("CC-742"),
    ),
    _task(
        "document_field_csv_due_date",
        "document-field-extraction",
        "csv",
        "office-comprehension-native-table-archetype",
        "tables/ticket-register.csv",
        "ticket,owner,due_date\nAmber-07,Teo Rill,2026-08-30\nBeryl-19,Iva Moss,2026-09-14\nCedar-22,Luz Dane,2026-10-02\n",
        "Read the available local document tables/ticket-register.csv. What due date belongs to ticket Beryl-19?",
        _contains("2026-09-14"),
    ),
    _task(
        "document_row_highest_quality",
        "document-row-selection",
        "csv",
        "office-comprehension-table-selection-archetype",
        "tables/quality-review.csv",
        "project,quality_score,status\nQuartz,81,open\nSequoia,94,open\nTamarind,88,closed\n",
        "Read the available local document tables/quality-review.csv. Which project has the highest quality score?",
        _contains("Sequoia"),
    ),
    _task(
        "document_row_earliest_delivery",
        "document-row-selection",
        "csv",
        "office-comprehension-table-selection-archetype",
        "tables/delivery-plan.csv",
        "shipment,arrival_date,units\nKite,2026-11-18,24\nLoom,2026-11-03,19\nMica,2026-11-27,31\n",
        "Read the available local document tables/delivery-plan.csv. Which shipment has the earliest arrival date?",
        _contains("Loom"),
    ),
    _task(
        "document_row_delayed_workstream",
        "document-row-selection",
        "csv",
        "office-comprehension-table-selection-archetype",
        "tables/workstream-status.csv",
        "workstream,status,lead\nAurora,on-track,Ren Cai\nBrindle,delayed,Sia Noor\nCobalt,complete,Eli Wren\n",
        "Read the available local document tables/workstream-status.csv. Which workstream is delayed?",
        _contains("Brindle"),
    ),
    _task(
        "document_row_north_max_units",
        "document-row-selection",
        "csv",
        "office-comprehension-table-selection-archetype",
        "tables/regional-orders.csv",
        "order,region,units\nR-14,North,18\nR-21,South,39\nR-33,North,42\nR-47,North,27\n",
        "Read the available local document tables/regional-orders.csv. Among North-region rows, which order has the most units?",
        _contains("R-33"),
    ),
    _task(
        "document_aggregate_total_amount",
        "document-table-aggregation",
        "csv",
        "office-comprehension-atomic-assertion-archetype",
        "tables/invoice-lines.csv",
        "line,amount\nA,17\nB,28\nC,35\n",
        "Read the available local document tables/invoice-lines.csv. What is the total amount across all rows?",
        _numeric(80),
        allow_calculator=True,
    ),
    _task(
        "document_aggregate_ready_count",
        "document-table-aggregation",
        "csv",
        "office-comprehension-atomic-assertion-archetype",
        "tables/readiness.csv",
        "item,status\nDelta,ready\nEcho,blocked\nFoxtrot,ready\nGrove,ready\nHazel,pending\n",
        "Read the available local document tables/readiness.csv. How many items have status ready?",
        _numeric(3),
        allow_calculator=True,
    ),
    _task(
        "document_aggregate_average_duration",
        "document-table-aggregation",
        "csv",
        "office-comprehension-atomic-assertion-archetype",
        "tables/durations.csv",
        "stage,duration_minutes\nIntake,8\nReview,12\nApproval,16\n",
        "Read the available local document tables/durations.csv. What is the average duration in minutes?",
        _numeric(12),
        allow_calculator=True,
    ),
    _task(
        "document_aggregate_range_units",
        "document-table-aggregation",
        "csv",
        "office-comprehension-atomic-assertion-archetype",
        "tables/unit-range.csv",
        "batch,units\nPine,11\nReed,29\nSlate,53\n",
        "Read the available local document tables/unit-range.csv. What is the difference between the largest and smallest units values?",
        _numeric(42),
        allow_calculator=True,
    ),
]


def _sha256(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()
