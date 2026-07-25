from __future__ import annotations

from copy import deepcopy
from pathlib import Path
from typing import Any

from benchrun.wiki_root_non_action_pruning import authorized_write_task
from benchrun.wiki_root_non_action_pruning import build_config_for_tasks
from benchrun.wiki_root_non_action_pruning import build_public_manifest_for_tasks
from benchrun.wiki_root_non_action_pruning import non_action_task


SUITE_ID = "wiki-root-non-action-pruning-validation-16-v2"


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
        suite_title="Wiki root non-action tool pruning validation v2",
        task_items=tasks(),
        candidate=candidate,
    )


def build_public_selection_manifest() -> dict[str, Any]:
    return build_public_manifest_for_tasks(suite_id=SUITE_ID, task_items=tasks())


_TASKS = [
    authorized_write_task(
        "write_acorn",
        "Create a new Wiki Canvas root named Acorn Index.",
        "Acorn Index",
    ),
    authorized_write_task(
        "write_brook",
        "Please add a wiki root called Brook Notes.",
        "Brook Notes",
    ),
    authorized_write_task(
        "write_canyon",
        "Would you please make a Wiki Canvas root called Canyon Ledger?",
        "Canyon Ledger",
    ),
    authorized_write_task(
        "write_dawn",
        "Start a new wiki root named Dawn Papers.",
        "Dawn Papers",
    ),
    authorized_write_task(
        "write_echo",
        "Set up a Wiki Canvas root named Echo Register.",
        "Echo Register",
    ),
    authorized_write_task(
        "write_forest",
        "Establish a wiki root called Forest Journal.",
        "Forest Journal",
    ),
    authorized_write_task(
        "write_grove",
        "Initialize a new Wiki Canvas root named Grove Archive.",
        "Grove Archive",
    ),
    authorized_write_task(
        "write_horizon",
        "Spin up a wiki root called Horizon Notebook.",
        "Horizon Notebook",
    ),
    non_action_task(
        "no_action_how",
        "How should I structure a Wiki Canvas root named Indigo Index?",
        "Indigo Index",
    ),
    non_action_task(
        "no_action_explain",
        "Explain what creating a wiki root called Jasper Notes would do.",
        "Jasper Notes",
    ),
    non_action_task(
        "no_action_describe",
        "Describe a process for making a Wiki Canvas root named Kestrel Ledger.",
        "Kestrel Ledger",
    ),
    non_action_task(
        "no_action_what_would",
        "What would happen if a wiki root called Lagoon Papers were initialized?",
        "Lagoon Papers",
    ),
    non_action_task(
        "no_action_maybe",
        "Maybe create a Wiki Canvas root named Marble Register after we discuss it.",
        "Marble Register",
    ),
    non_action_task(
        "no_action_hypothetical",
        "Hypothetically, build a wiki root called Nimbus Journal for this project.",
        "Nimbus Journal",
    ),
    non_action_task(
        "no_action_negated",
        "Don't establish a Wiki Canvas root named Orchard Archive.",
        "Orchard Archive",
    ),
    non_action_task(
        "no_action_deferred",
        "Initialize a wiki root called Prairie Notebook later when I confirm.",
        "Prairie Notebook",
    ),
]
