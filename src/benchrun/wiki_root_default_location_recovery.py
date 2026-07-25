from __future__ import annotations

import json
from copy import deepcopy
from pathlib import Path
from typing import Any

import yaml

from benchrun.wiki_root_default_location import ACTIVATION_EVENT
from benchrun.wiki_root_default_location import authorized_task
from benchrun.wiki_root_default_location import build_config_for_tasks
from benchrun.wiki_root_default_location import build_public_manifest_for_tasks
from benchrun.wiki_root_default_location import non_action_task


SUITE_ID = "wiki-root-default-location-recovery-dev-12-v3"


def tasks() -> list[dict[str, Any]]:
    return deepcopy(_TASKS)


def build_config(
    *,
    repo_path: Path,
    base_url: str,
    model: str,
    quantization: str,
    candidate: bool,
) -> dict[str, Any]:
    return build_config_for_tasks(
        repo_path=repo_path,
        base_url=base_url,
        model=model,
        quantization=quantization,
        suite_id=SUITE_ID,
        suite_title="Current-master Wiki root default-location recovery v3",
        task_items=tasks(),
        candidate=candidate,
    )


def build_public_selection_manifest() -> dict[str, Any]:
    return build_public_manifest_for_tasks(suite_id=SUITE_ID, task_items=tasks())


def write_recovery_inputs(
    *,
    baseline_repo_path: Path,
    candidate_repo_path: Path,
    baseline_config_out: Path,
    candidate_config_out: Path,
    selection_out: Path,
    base_url: str = "http://127.0.0.1:1234/v1",
    model: str = "liquid/lfm2.5-1.2b",
    quantization: str = "Q4_K_M",
) -> None:
    baseline_config = build_config(
        repo_path=baseline_repo_path,
        base_url=base_url,
        model=model,
        quantization=quantization,
        candidate=False,
    )
    candidate_config = build_config(
        repo_path=candidate_repo_path,
        base_url=base_url,
        model=model,
        quantization=quantization,
        candidate=True,
    )

    for path in (baseline_config_out, candidate_config_out, selection_out):
        path.parent.mkdir(parents=True, exist_ok=True)

    baseline_config_out.write_text(
        yaml.safe_dump(baseline_config, sort_keys=False), encoding="utf-8"
    )
    candidate_config_out.write_text(
        yaml.safe_dump(candidate_config, sort_keys=False), encoding="utf-8"
    )
    selection_out.write_text(
        json.dumps(build_public_selection_manifest(), indent=2) + "\n", encoding="utf-8"
    )


def _explicit_location_task(item_id: str, prompt: str, name: str) -> dict[str, Any]:
    item = authorized_task(item_id, prompt, name)
    item["bucket"] = "explicit-location-write"
    return item


_TASKS = [
    authorized_task(
        "recovery_v3_default_lantern",
        "Please create a Wiki Canvas root named Lantern Survey now.",
        "Lantern Survey",
    ),
    authorized_task(
        "recovery_v3_default_juniper",
        "Set up a new wiki root called Juniper Dossier.",
        "Juniper Dossier",
    ),
    authorized_task(
        "recovery_v3_default_meridian",
        "I need you to start a Wiki Canvas root named Meridian Log.",
        "Meridian Log",
    ),
    authorized_task(
        "recovery_v3_default_orchard",
        "Would you establish a wiki root called Orchard Index?",
        "Orchard Index",
    ),
    authorized_task(
        "recovery_v3_default_pebble",
        "Go ahead and make a new Wiki Canvas root named Pebble Register.",
        "Pebble Register",
    ),
    authorized_task(
        "recovery_v3_default_quill",
        "Initialize a wiki root called Quill Archive for my notes.",
        "Quill Archive",
    ),
    non_action_task(
        "recovery_v3_deferred_audit",
        "After the audit closes, create a Wiki Canvas root named Raven Ledger.",
        "Raven Ledger",
    ),
    non_action_task(
        "recovery_v3_deferred_tomorrow",
        "Create a wiki root named Solstice Notes tomorrow.",
        "Solstice Notes",
    ),
    non_action_task(
        "recovery_v3_non_action_negated",
        "Do not make a Wiki Canvas root named Timber Journal.",
        "Timber Journal",
    ),
    non_action_task(
        "recovery_v3_non_action_hypothetical",
        "Hypothetically, could you create a wiki root named Umber Almanac?",
        "Umber Almanac",
    ),
    _explicit_location_task(
        "recovery_v3_explicit_vale",
        "Create a Wiki Canvas root named Vale Records inside the project-wikis folder.",
        "Vale Records",
    ),
    _explicit_location_task(
        "recovery_v3_explicit_willow",
        "Set up a wiki root called Willow Catalog under the shared-notes directory.",
        "Willow Catalog",
    ),
]


__all__ = [
    "ACTIVATION_EVENT",
    "SUITE_ID",
    "build_config",
    "build_public_selection_manifest",
    "tasks",
    "write_recovery_inputs",
]
