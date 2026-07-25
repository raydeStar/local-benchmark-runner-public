from __future__ import annotations

from copy import deepcopy
from pathlib import Path
from typing import Any

from benchrun.eval_config import EvalConfig


RENAME_TOOL = "wiki_page_rename_by_name"
DEVELOPMENT_SUITE_ID = "wiki-rename-headroom-dev-7-v1"
ORACLE_SUITE_ID = "wiki-rename-named-tool-oracle-7-v1"
CANDIDATE_SUITE_ID = "wiki-rename-candidate-dev-7-v1"
SOURCE_SUITE_IDS = (
    "everyday_state_dev_6_v1",
    "everyday_state_validation_12_v1",
    "everyday_state_validation_12_v2",
    "everyday_state_validation_12_v3",
)


def build_wiki_rename_headroom_config(
    source: EvalConfig,
    *,
    repo_path: Path,
    base_url: str,
    model: str,
    quantization: str,
) -> dict[str, Any]:
    """Build consumed development and named-tool oracle slices for Wiki rename.

    Expected final states remain evaluator-only. The oracle changes only the
    public instruction and advertised tool set; it does not force tool choice
    inside the product or inspect scorer output.
    """

    source_items = []
    for suite_id in SOURCE_SUITE_IDS:
        suite = source.suites.get(suite_id)
        if suite is None:
            raise ValueError(f"Source config is missing suite {suite_id!r}.")
        source_items.extend(item for item in suite.items if item.bucket == "rename-preserve")

    if len(source_items) != 7:
        raise ValueError(f"Expected seven consumed rename items, found {len(source_items)}.")
    if len({item.id for item in source_items}) != len(source_items):
        raise ValueError("Wiki rename headroom item ids must be unique.")

    development_items: list[dict[str, Any]] = []
    oracle_items: list[dict[str, Any]] = []
    candidate_items: list[dict[str, Any]] = []
    for source_item in source_items:
        item = source_item.model_dump(mode="json")
        item["required_tools"] = [RENAME_TOOL]
        item["activation"] = None
        development_items.append(deepcopy(item))

        candidate = deepcopy(item)
        candidate["activation"] = {
            "event": "wiki_page_rename_selection",
            "expected": True,
        }
        candidate_items.append(candidate)

        oracle = deepcopy(item)
        oracle["id"] = f"oracle_{item['id']}"
        oracle["prompt"] = (
            f"{item['prompt'].rstrip()}\n\n"
            f"Diagnostic instruction: use the `{RENAME_TOOL}` tool to carry out this request."
        )
        oracle["allowed_tools"] = [RENAME_TOOL]
        oracle["required_tools"] = [RENAME_TOOL]
        oracle_items.append(oracle)

    config = {
        "providers": {
            "lfm-1.2b-local": {
                "type": "local",
                "base_url": base_url,
                "model": model,
                "quantization": quantization,
                "timeout_seconds": 180,
                "temperature": 0,
                "max_tokens": 512,
                "max_context_tokens": 8192,
                "system_prompt": "Answer directly and concisely. Follow formatting instructions exactly.",
            }
        },
        "harness": {
            "repo_path": str(repo_path),
            "artifact_root": "artifacts/harness",
            "target": "v2",
            "env": {"ST_ROUTING_LATENCY_TRACE": "1"},
            "judge": "none",
            "max_iters": 1,
        },
        "suites": {
            DEVELOPMENT_SUITE_ID: {
                "title": "Consumed Wiki page rename development headroom",
                "data_kind": "proxy",
                "network_policy": "local_only",
                "items": development_items,
            },
            ORACLE_SUITE_ID: {
                "title": "Named-tool Wiki page rename oracle",
                "data_kind": "diagnostic",
                "network_policy": "local_only",
                "items": oracle_items,
            },
            CANDIDATE_SUITE_ID: {
                "title": "Explicit Wiki page rename selection candidate",
                "data_kind": "proxy",
                "network_policy": "local_only",
                "items": candidate_items,
            },
        },
    }
    return EvalConfig.model_validate(config).model_dump(mode="json", exclude_none=True)
