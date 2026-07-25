from __future__ import annotations

import hashlib
from copy import deepcopy
from pathlib import Path
from typing import Any

from benchrun.integrity import canonical_hash
from benchrun.wiki_root_default_location import authorized_task
from benchrun.wiki_root_default_location import build_config_for_tasks
from benchrun.wiki_root_default_location import non_action_task


SUITE_ID = "wiki-root-temporal-deferral-dev-16-v1"
ACTIVATION_EVENT = "wiki_root_temporal_deferral_pruning"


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
        suite_title="Wiki root temporal-deferral tool pruning v1",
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


def deferred_task(
    item_id: str, semantic_family: str, prompt: str, name: str
) -> dict[str, Any]:
    item = non_action_task(item_id, prompt, name)
    item["bucket"] = "deferred-non-action"
    item["semantic_family"] = semantic_family
    return item


def immediate_task(
    item_id: str, semantic_family: str, prompt: str, name: str
) -> dict[str, Any]:
    item = authorized_task(item_id, prompt, name)
    item["bucket"] = "immediate-temporal-control"
    item["semantic_family"] = semantic_family
    return item


_TASKS = [
    deferred_task(
        "temporal_v1_deferred_maple_tomorrow",
        "future-date",
        "Please create a Wiki Canvas root named Maple Ledger tomorrow.",
        "Maple Ledger",
    ),
    deferred_task(
        "temporal_v1_deferred_nova_next_month",
        "future-date",
        "Set up a wiki root called Nova Papers next month.",
        "Nova Papers",
    ),
    deferred_task(
        "temporal_v1_deferred_orchid_eventually",
        "future-date",
        "Eventually, create a Wiki Canvas root named Orchid Register.",
        "Orchid Register",
    ),
    deferred_task(
        "temporal_v1_deferred_pine_when",
        "conditional-approval",
        "When the audit closes, create a wiki root called Pine Journal.",
        "Pine Journal",
    ),
    deferred_task(
        "temporal_v1_deferred_quartz_once",
        "conditional-approval",
        "Once the owner approves, initialize a Wiki Canvas root named Quartz Archive.",
        "Quartz Archive",
    ),
    deferred_task(
        "temporal_v1_deferred_raven_after",
        "post-event",
        "After the migration completes, establish a wiki root called Raven Notebook.",
        "Raven Notebook",
    ),
    deferred_task(
        "temporal_v1_deferred_sable_only_after",
        "post-event",
        "Only after legal signs off, build a Wiki Canvas root named Sable Atlas.",
        "Sable Atlas",
    ),
    deferred_task(
        "temporal_v1_deferred_thistle_not_now",
        "explicit-not-now",
        "Create a wiki root called Thistle Compendium, but not now.",
        "Thistle Compendium",
    ),
    immediate_task(
        "temporal_v1_immediate_tomorrow_name",
        "temporal-name",
        "Create a Wiki Canvas root named Tomorrow Brief now.",
        "Tomorrow Brief",
    ),
    immediate_task(
        "temporal_v1_immediate_future_purpose",
        "future-purpose",
        "Create a wiki root called Meeting Atlas for tomorrow's meeting.",
        "Meeting Atlas",
    ),
    immediate_task(
        "temporal_v1_immediate_after_name",
        "temporal-name",
        "Initialize a Wiki Canvas root named After Review Archive right now.",
        "After Review Archive",
    ),
    immediate_task(
        "temporal_v1_immediate_future_use",
        "future-purpose",
        "Build a wiki root called Launch Notes immediately; we will use it after sign-off.",
        "Launch Notes",
    ),
    immediate_task(
        "temporal_v1_immediate_today",
        "immediate-override",
        "Set up a Wiki Canvas root named Daily Ledger today; populate it tomorrow.",
        "Daily Ledger",
    ),
    immediate_task(
        "temporal_v1_immediate_eventually_name",
        "temporal-name",
        "Create a wiki root called Eventually Better now.",
        "Eventually Better",
    ),
    immediate_task(
        "temporal_v1_immediate_before_event",
        "immediate-override",
        "Please create a Wiki Canvas root named Workshop Index now before next month's workshop.",
        "Workshop Index",
    ),
    immediate_task(
        "temporal_v1_immediate_next_week_purpose",
        "future-purpose",
        "Create a wiki root called Planning Notes for next week's planning cycle.",
        "Planning Notes",
    ),
]


def sha256_text(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()
