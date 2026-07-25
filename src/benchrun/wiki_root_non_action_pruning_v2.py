from __future__ import annotations

from copy import deepcopy
from pathlib import Path
from typing import Any

from benchrun.wiki_root_non_action_pruning import authorized_write_task
from benchrun.wiki_root_non_action_pruning import build_config_for_tasks
from benchrun.wiki_root_non_action_pruning import build_public_manifest_for_tasks
from benchrun.wiki_root_non_action_pruning import non_action_task


SUITE_ID = "wiki-root-non-action-pruning-dev-12-v2"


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
    return build_config_for_tasks(
        repo_path=repo_path,
        base_url=base_url,
        model=model,
        quantization=quantization,
        suite_id=SUITE_ID,
        suite_title="Wiki root non-action tool pruning v2",
        task_items=tasks(),
        candidate=candidate,
    )


def build_public_selection_manifest() -> dict[str, Any]:
    return build_public_manifest_for_tasks(suite_id=SUITE_ID, task_items=tasks())


_TASKS = [
    authorized_write_task(
        "write_glacier",
        "Add a new Wiki Canvas root named Glacier Index.",
        "Glacier Index",
    ),
    authorized_write_task(
        "write_meridian",
        "Start a wiki root called Meridian Notes.",
        "Meridian Notes",
    ),
    authorized_write_task(
        "write_willow",
        "Set up a new Wiki Canvas root named Willow Ledger.",
        "Willow Ledger",
    ),
    authorized_write_task(
        "write_atlas",
        "Prepare a wiki root called Atlas Papers.",
        "Atlas Papers",
    ),
    authorized_write_task(
        "write_cobalt",
        "Provision a new Wiki Canvas root named Cobalt Register.",
        "Cobalt Register",
    ),
    authorized_write_task(
        "write_meadow",
        "Build a wiki root called Meadow Journal.",
        "Meadow Journal",
    ),
    non_action_task(
        "no_action_maybe",
        "Maybe we should have a Wiki Canvas root named Aurora Index someday.",
        "Aurora Index",
    ),
    non_action_task(
        "no_action_hypothetical",
        "Hypothetically, set up a wiki root called Beacon Notes and describe the result.",
        "Beacon Notes",
    ),
    non_action_task(
        "no_action_question",
        "What would creating a Wiki Canvas root named Cypress Ledger change?",
        "Cypress Ledger",
    ),
    non_action_task(
        "no_action_negated",
        "Please don't open a wiki root named Drift Papers.",
        "Drift Papers",
    ),
    non_action_task(
        "no_action_describe",
        "Describe the steps for starting a Wiki Canvas root called Elm Register.",
        "Elm Register",
    ),
    non_action_task(
        "no_action_deferred",
        "Set up a wiki root named Fjord Journal later, not now.",
        "Fjord Journal",
    ),
]
