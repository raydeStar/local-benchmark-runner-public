from pathlib import Path

import pytest

from benchrun.eval_config import EvalConfig
from benchrun.local_wiki_evidence import (
    GOLD_SUITE_ID,
    SUITE_ID,
    VALIDATION_GOLD_SUITE_ID,
    VALIDATION_SUITE_ID,
    build_actual_config,
    build_gold_config,
    build_validation_actual_config,
    build_validation_gold_config,
)


def _args() -> dict:
    return {
        "repo_path": Path("C:/repo"),
        "base_url": "http://127.0.0.1:1234/v1",
        "model": "liquid/lfm2.5-1.2b",
        "quantization": "Q4_K_M",
    }


def test_actual_slice_has_attached_and_retrieval_off_controls():
    config = EvalConfig.model_validate(build_actual_config(**_args()))
    items = config.suites[SUITE_ID].items

    assert len(items) == 8
    assert sum(item.wiki_context is not None for item in items) == 6
    assert all(not item.allowed_tools for item in items)
    assert config.suites[SUITE_ID].network_policy == "local_only"
    assert config.harness.env["ST_ROUTING_LATENCY_TRACE"] == "1"


def test_gold_slice_uses_direct_reference_without_wiki_state():
    config = EvalConfig.model_validate(build_gold_config(**_args()))
    items = config.suites[GOLD_SUITE_ID].items

    assert len(items) == 8
    assert all(item.wiki_context is None for item in items)
    assert all(not item.state_setup.wiki_roots for item in items)
    assert sum("<reference>" in item.prompt for item in items) == 6


def test_candidate_activation_map_must_cover_every_item():
    event = "local_wiki_evidence_packet"
    activation = {
        item_id: (event, not item_id.startswith("ordinary_"))
        for item_id in (
            "late_status",
            "late_owner",
            "late_location",
            "late_capacity",
            "current_vs_archive",
            "missing_fact",
            "ordinary_ack",
            "ordinary_reasoning",
        )
    }
    config = EvalConfig.model_validate(build_actual_config(**_args(), activation_expectations=activation))

    assert all(item.activation is not None for item in config.suites[SUITE_ID].items)
    with pytest.raises(ValueError, match="Activation map mismatch"):
        build_actual_config(**_args(), activation_expectations={"late_status": (event, True)})


def test_validation_slice_is_disjoint_and_preserves_controls():
    development = EvalConfig.model_validate(build_actual_config(**_args()))
    validation = EvalConfig.model_validate(build_validation_actual_config(**_args()))
    gold = EvalConfig.model_validate(build_validation_gold_config(**_args()))

    development_ids = {item.id for item in development.suites[SUITE_ID].items}
    validation_items = validation.suites[VALIDATION_SUITE_ID].items
    assert development_ids.isdisjoint(item.id for item in validation_items)
    assert len(validation_items) == 8
    assert sum(item.wiki_context is not None for item in validation_items) == 6
    assert sum(item.bucket == "retrieval_off" for item in validation_items) == 2
    assert sum("<reference>" in item.prompt for item in gold.suites[VALIDATION_GOLD_SUITE_ID].items) == 6
