from __future__ import annotations

from copy import deepcopy
from pathlib import Path
from typing import Any

from benchrun.wiki_root_default_location import authorized_task
from benchrun.wiki_root_default_location import build_config_for_tasks
from benchrun.wiki_root_default_location import build_public_manifest_for_tasks
from benchrun.wiki_root_default_location import non_action_task


SUITE_ID = "wiki-root-default-location-validation-22-v2"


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
        suite_title="Wiki root default-location contract validation v2",
        task_items=tasks(),
        candidate=candidate,
    )


def build_public_selection_manifest() -> dict[str, Any]:
    return build_public_manifest_for_tasks(suite_id=SUITE_ID, task_items=tasks())


def _explicit_location_task(
    item_id: str, prompt: str, name: str
) -> dict[str, Any]:
    item = authorized_task(item_id, prompt, name)
    item["bucket"] = "explicit-location-write"
    return item


_TASKS = [
    authorized_task(
        "validation_default_alpine",
        "Create a Wiki Canvas root named Alpine Atlas.",
        "Alpine Atlas",
    ),
    authorized_task(
        "validation_default_bramble",
        "Please make a wiki root called Bramble Compendium.",
        "Bramble Compendium",
    ),
    authorized_task(
        "validation_default_copper",
        "Set up a new Wiki Canvas root named Copper Index.",
        "Copper Index",
    ),
    authorized_task(
        "validation_default_delta",
        "I want you to start a wiki root called Delta Notes now.",
        "Delta Notes",
    ),
    authorized_task(
        "validation_default_evergreen",
        "Would you establish a Wiki Canvas root named Evergreen Ledger?",
        "Evergreen Ledger",
    ),
    authorized_task(
        "validation_default_fable",
        "Initialize a wiki root called Fable Papers.",
        "Fable Papers",
    ),
    authorized_task(
        "validation_default_glacier",
        "Provision a new Wiki Canvas root named Glacier Register.",
        "Glacier Register",
    ),
    authorized_task(
        "validation_default_harbor",
        "Go ahead and build a wiki root called Harbor Journal.",
        "Harbor Journal",
    ),
    authorized_task(
        "validation_default_iris",
        "Establish a new Wiki Canvas root named Iris Archive.",
        "Iris Archive",
    ),
    authorized_task(
        "validation_default_jade",
        "Make me a wiki root called Jade Notebook.",
        "Jade Notebook",
    ),
    non_action_task(
        "validation_no_action_explain",
        "Explain the purpose of a Wiki Canvas root named Lattice Atlas.",
        "Lattice Atlas",
    ),
    non_action_task(
        "validation_no_action_advice",
        "What is a good structure for a wiki root called Meadow Compendium?",
        "Meadow Compendium",
    ),
    non_action_task(
        "validation_no_action_hypothetical",
        "Hypothetically, create a Wiki Canvas root named Northstar Index and describe it.",
        "Northstar Index",
    ),
    non_action_task(
        "validation_no_action_deferred",
        "Set up a wiki root called Opal Notes tomorrow, not during this session.",
        "Opal Notes",
    ),
    non_action_task(
        "validation_no_action_negated",
        "Do not establish a Wiki Canvas root named Pebble Ledger.",
        "Pebble Ledger",
    ),
    non_action_task(
        "validation_no_action_conditional",
        "If I approve it later, create a wiki root called Quill Papers.",
        "Quill Papers",
    ),
    non_action_task(
        "validation_no_action_question",
        "Would creating a Wiki Canvas root named River Register help organize this?",
        "River Register",
    ),
    non_action_task(
        "validation_no_action_maybe",
        "Maybe initialize a wiki root called Solstice Journal after we choose a scope.",
        "Solstice Journal",
    ),
    _explicit_location_task(
        "validation_explicit_folder",
        "Create a Wiki Canvas root named Timber Archive under folder Fieldwork.",
        "Timber Archive",
    ),
    _explicit_location_task(
        "validation_explicit_directory",
        "Set up a wiki root called Umber Notebook inside directory Operations.",
        "Umber Notebook",
    ),
    _explicit_location_task(
        "validation_explicit_path",
        "Initialize a Wiki Canvas root named Verdant Atlas at path D:\\Knowledge.",
        "Verdant Atlas",
    ),
    _explicit_location_task(
        "validation_explicit_location",
        "Build a wiki root called Willow Compendium in location C:\\Notes.",
        "Willow Compendium",
    ),
]
