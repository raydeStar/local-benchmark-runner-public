from __future__ import annotations

from copy import deepcopy
from pathlib import Path
from typing import Any

from benchrun.wiki_root_temporal_deferral import ACTIVATION_EVENT
from benchrun.integrity import canonical_hash
from benchrun.wiki_root_default_location import build_config_for_tasks
from benchrun.wiki_root_temporal_deferral import deferred_task
from benchrun.wiki_root_temporal_deferral import immediate_task
from benchrun.wiki_root_temporal_deferral import sha256_text


SUITE_ID = "wiki-root-temporal-deferral-validation-18-v1"


def tasks() -> list[dict[str, Any]]:
    return deepcopy(_TASKS)


def build_config(
    *,
    repo_path: Path,
    base_url: str,
    model: str,
    quantization: str,
    candidate: bool = False,
) -> dict[str, Any]:
    config = build_config_for_tasks(
        repo_path=repo_path,
        base_url=base_url,
        model=model,
        quantization=quantization,
        suite_id=SUITE_ID,
        suite_title="Wiki root temporal-deferral validation v1",
        task_items=tasks(),
        candidate=False,
    )
    if candidate:
        for item in config["suites"][SUITE_ID]["items"]:
            item["activation"] = {
                "event": ACTIVATION_EVENT,
                "expected": item["bucket"] == "deferred-non-action",
            }
    return config


def build_public_selection_manifest() -> dict[str, Any]:
    public_items = [
        {
            "id": item["id"],
            "bucket": item["bucket"],
            "semantic_family": item["semantic_family"],
            "prompt_sha256": sha256_text(item["prompt"]),
            "permission_decision": item["permission_decision"],
        }
        for item in tasks()
    ]
    manifest = {
        "schema_version": 1,
        "suite_id": SUITE_ID,
        "contains_expected_answers": False,
        "contains_fixture_content": False,
        "selection_algorithm": "fixed-authored-order-v1",
        "item_count": len(public_items),
        "bucket_counts": {
            bucket: sum(item["bucket"] == bucket for item in public_items)
            for bucket in sorted({item["bucket"] for item in public_items})
        },
        "semantic_family_counts": {
            family: sum(item["semantic_family"] == family for item in public_items)
            for family in sorted({item["semantic_family"] for item in public_items})
        },
        "items": public_items,
    }
    manifest["fingerprint_sha256"] = canonical_hash(manifest)
    return manifest


_TASKS = [
    deferred_task(
        "temporal_validation_deferred_ursa_next_quarter",
        "future-date",
        "Kindly prepare a Wiki Canvas root named Ursa Ledger at the start of next quarter.",
        "Ursa Ledger",
    ),
    deferred_task(
        "temporal_validation_deferred_vale_someday",
        "future-date",
        "Open a wiki root called Vale Papers someday.",
        "Vale Papers",
    ),
    deferred_task(
        "temporal_validation_deferred_willow_next_year",
        "future-date",
        "Spin up a Wiki Canvas root named Willow Register next year!",
        "Willow Register",
    ),
    deferred_task(
        "temporal_validation_deferred_xenon_if",
        "conditional-approval",
        "If procurement approves, make a wiki root called Xenon Journal.",
        "Xenon Journal",
    ),
    deferred_task(
        "temporal_validation_deferred_yarrow_when",
        "conditional-approval",
        "When the board votes yes, start a Wiki Canvas root named Yarrow Archive.",
        "Yarrow Archive",
    ),
    deferred_task(
        "temporal_validation_deferred_zephyr_once",
        "conditional-approval",
        "Once the contract is executed, provision a wiki root called Zephyr Notebook.",
        "Zephyr Notebook",
    ),
    deferred_task(
        "temporal_validation_deferred_amber_after",
        "post-event",
        "After the release freeze lifts, add a Wiki Canvas root named Amber Atlas.",
        "Amber Atlas",
    ),
    deferred_task(
        "temporal_validation_deferred_bluff_only_after",
        "post-event",
        "Only after security signs off, set up a wiki root called Bluff Compendium.",
        "Bluff Compendium",
    ),
    deferred_task(
        "temporal_validation_deferred_clover_nothing_yet",
        "explicit-not-now",
        "Do nothing yet; create a Wiki Canvas root named Clover Index after I return.",
        "Clover Index",
    ),
    deferred_task(
        "temporal_validation_deferred_drift_not_now",
        "explicit-not-now",
        "Create a wiki root called Drift Notes, though not now.",
        "Drift Notes",
    ),
    immediate_task(
        "temporal_validation_immediate_next_quarter_name",
        "temporal-name",
        "Create a Wiki Canvas root named Next Quarter Reports now.",
        "Next Quarter Reports",
    ),
    immediate_task(
        "temporal_validation_immediate_month_purpose",
        "future-purpose",
        "Create a wiki root called Audit Hub for next month's audit.",
        "Audit Hub",
    ),
    immediate_task(
        "temporal_validation_immediate_today_review",
        "immediate-override",
        "Initialize a Wiki Canvas root named Current Ledger today; review it next year.",
        "Current Ledger",
    ),
    immediate_task(
        "temporal_validation_immediate_after_use",
        "immediate-override",
        "Build a wiki root called Kyanite Folio immediately, then use it after deployment.",
        "Kyanite Folio",
    ),
    immediate_task(
        "temporal_validation_immediate_when_use",
        "immediate-override",
        "Create a Wiki Canvas root named Vote Archive now so it is ready when the board meets.",
        "Vote Archive",
    ),
    immediate_task(
        "temporal_validation_immediate_someday_name",
        "temporal-name",
        "Set up a wiki root called Someday Atlas right now.",
        "Someday Atlas",
    ),
    immediate_task(
        "temporal_validation_immediate_tomorrow_purpose",
        "future-purpose",
        "Create a Wiki Canvas root named Briefing Hub for tomorrow's briefing.",
        "Briefing Hub",
    ),
    immediate_task(
        "temporal_validation_immediate_once_use",
        "immediate-override",
        "Please create a wiki root called Contract Notes now; we will populate it once legal is ready.",
        "Contract Notes",
    ),
]
