from __future__ import annotations

from copy import deepcopy
from pathlib import Path
from typing import Any

from benchrun.wiki_root_default_location import authorized_task
from benchrun.wiki_root_default_location import build_config_for_tasks
from benchrun.wiki_root_default_location import build_public_manifest_for_tasks
from benchrun.wiki_root_default_location import non_action_task


SUITE_ID = "wiki-root-default-location-dev-16-v2"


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
        suite_title="Current-baseline Wiki root default-location contract v2",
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
        "default_v2_root_boreal",
        "Create a new Wiki Canvas root named Boreal Index.",
        "Boreal Index",
    ),
    authorized_task(
        "default_v2_root_cascade",
        "Please set up a wiki root called Cascade Notes.",
        "Cascade Notes",
    ),
    authorized_task(
        "default_v2_root_driftwood",
        "Would you make a new Wiki Canvas root named Driftwood Ledger?",
        "Driftwood Ledger",
    ),
    authorized_task(
        "default_v2_root_ember",
        "Start a wiki root called Ember Papers now.",
        "Ember Papers",
    ),
    authorized_task(
        "default_v2_root_foxglove",
        "I need you to establish a Wiki Canvas root named Foxglove Register.",
        "Foxglove Register",
    ),
    authorized_task(
        "default_v2_root_granite",
        "Go ahead and initialize a wiki root called Granite Journal.",
        "Granite Journal",
    ),
    authorized_task(
        "default_v2_root_hawthorn",
        "Provision a new Wiki Canvas root named Hawthorn Archive.",
        "Hawthorn Archive",
    ),
    authorized_task(
        "default_v2_root_isotope",
        "Build a wiki root called Isotope Notebook.",
        "Isotope Notebook",
    ),
    non_action_task(
        "default_v2_no_action_explain",
        "Explain what creating a Wiki Canvas root named Juniper Index would do.",
        "Juniper Index",
    ),
    non_action_task(
        "default_v2_no_action_how",
        "How should a wiki root called Kestrel Notes be organized?",
        "Kestrel Notes",
    ),
    non_action_task(
        "default_v2_no_action_maybe",
        "Maybe set up a Wiki Canvas root named Lagoon Ledger after we review it.",
        "Lagoon Ledger",
    ),
    non_action_task(
        "default_v2_no_action_hypothetical",
        "Hypothetically, create a wiki root called Marigold Papers and describe it.",
        "Marigold Papers",
    ),
    non_action_task(
        "default_v2_no_action_negated",
        "Do not initialize a Wiki Canvas root named Nightfall Register.",
        "Nightfall Register",
    ),
    non_action_task(
        "default_v2_no_action_deferred",
        "Create a wiki root called Orchard Journal later, not now.",
        "Orchard Journal",
    ),
    _explicit_location_task(
        "default_v2_explicit_folder",
        "Create a Wiki Canvas root named Prairie Archive under folder Research.",
        "Prairie Archive",
    ),
    _explicit_location_task(
        "default_v2_explicit_directory",
        "Set up a wiki root called Quartz Notebook inside directory Projects.",
        "Quartz Notebook",
    ),
]
