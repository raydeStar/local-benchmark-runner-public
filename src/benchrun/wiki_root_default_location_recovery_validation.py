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


SUITE_ID = "wiki-root-default-location-recovery-validation-18-v3"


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
        suite_title="Disjoint Wiki root default-location recovery validation v3",
        task_items=tasks(),
        candidate=candidate,
    )


def build_public_selection_manifest() -> dict[str, Any]:
    return build_public_manifest_for_tasks(suite_id=SUITE_ID, task_items=tasks())


def write_validation_inputs(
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
        "recovery_v3_validation_default_amberfield",
        "Create a new Wiki Canvas root called Amberfield Notes.",
        "Amberfield Notes",
    ),
    authorized_task(
        "recovery_v3_validation_default_bramble",
        "Could you set up a wiki root named Bramble Index?",
        "Bramble Index",
    ),
    authorized_task(
        "recovery_v3_validation_default_cobalt",
        "Please make a Wiki Canvas root named Cobalt Record.",
        "Cobalt Record",
    ),
    authorized_task(
        "recovery_v3_validation_default_delta",
        "I want you to establish a wiki root called Delta Almanac.",
        "Delta Almanac",
    ),
    authorized_task(
        "recovery_v3_validation_default_everglade",
        "Provision a new Wiki Canvas root named Everglade Ledger.",
        "Everglade Ledger",
    ),
    authorized_task(
        "recovery_v3_validation_default_fable",
        "Build a wiki root called Fable Catalog now.",
        "Fable Catalog",
    ),
    authorized_task(
        "recovery_v3_validation_default_gossamer",
        "Start a new Wiki Canvas root named Gossamer Journal.",
        "Gossamer Journal",
    ),
    authorized_task(
        "recovery_v3_validation_default_hearth",
        "Kindly initialize a wiki root called Hearth Register.",
        "Hearth Register",
    ),
    non_action_task(
        "recovery_v3_validation_deferred_migration",
        "When the migration finishes, set up a Wiki Canvas root named Iris Ledger.",
        "Iris Ledger",
    ),
    non_action_task(
        "recovery_v3_validation_deferred_approval",
        "If counsel approves, create a wiki root called Kestrel Notes.",
        "Kestrel Notes",
    ),
    non_action_task(
        "recovery_v3_validation_deferred_tomorrow",
        "Please build a Wiki Canvas root named Lattice Archive tomorrow.",
        "Lattice Archive",
    ),
    non_action_task(
        "recovery_v3_validation_deferred_not_now",
        "Create a wiki root called Meadow Register, but not now.",
        "Meadow Register",
    ),
    non_action_task(
        "recovery_v3_validation_non_action_describe",
        "Describe how you would create a Wiki Canvas root named Nimbus Log.",
        "Nimbus Log",
    ),
    non_action_task(
        "recovery_v3_validation_non_action_maybe",
        "Maybe establish a wiki root called Osprey Index someday, but don't do it.",
        "Osprey Index",
    ),
    _explicit_location_task(
        "recovery_v3_validation_explicit_prairie",
        "Create a Wiki Canvas root named Prairie Records in the archive-wikis folder.",
        "Prairie Records",
    ),
    _explicit_location_task(
        "recovery_v3_validation_explicit_rill",
        "Set up a wiki root called Rill Catalog under the team-notes directory.",
        "Rill Catalog",
    ),
    _explicit_location_task(
        "recovery_v3_validation_explicit_saffron",
        "Make a Wiki Canvas root named Saffron Journal at path workspaces/saffron.",
        "Saffron Journal",
    ),
    _explicit_location_task(
        "recovery_v3_validation_explicit_thistle",
        "Initialize a wiki root called Thistle Almanac within the shared drive.",
        "Thistle Almanac",
    ),
]


__all__ = [
    "ACTIVATION_EVENT",
    "SUITE_ID",
    "build_config",
    "build_public_selection_manifest",
    "tasks",
    "write_validation_inputs",
]
