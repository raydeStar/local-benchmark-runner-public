from __future__ import annotations

import json
from pathlib import Path

import pytest

from benchrun.eval_config import EvalConfig
from benchrun.harness_outcomes import SUITE_ID, build_eval_config


def test_local_outcome_battery_is_valid_and_activation_complete(tmp_path):
    event = "candidate-mechanism"
    ids = {
        "calculator_alias",
        "irrelevant_tools_negative",
        "local_file_read",
        "file_unchanged_negative",
        "wiki_read",
        "wiki_update_state",
        "closed_book_no_tool",
        "json_contract_no_tool",
    }
    inactive = {"irrelevant_tools_negative", "file_unchanged_negative"}
    activation = {item_id: (event, item_id not in inactive) for item_id in ids}

    payload = build_eval_config(
        repo_path=tmp_path,
        base_url="http://127.0.0.1:1234/v1",
        model="model",
        quantization="Q4_K_M",
        activation_expectations=activation,
    )
    config = EvalConfig.model_validate(payload)
    suite = config.suites[SUITE_ID]

    assert suite.network_policy == "local_only"
    assert {item.id for item in suite.items} == ids
    assert all(item.activation and item.activation.event == event for item in suite.items)
    assert any(item.state_setup.files for item in suite.items)
    assert any(observation.paths for item in suite.items for observation in item.observations)


def test_activation_map_must_cover_frozen_battery(tmp_path):
    with pytest.raises(ValueError, match="Activation map mismatch"):
        build_eval_config(
            repo_path=tmp_path,
            base_url="http://127.0.0.1:1234/v1",
            model="model",
            quantization="Q4_K_M",
            activation_expectations={"calculator_alias": ("candidate", True)},
        )


def test_selection_manifest_is_answer_blind():
    path = Path(__file__).parents[1] / "experiments" / "suites" / f"{SUITE_ID}.json"
    payload = json.loads(path.read_text(encoding="utf-8"))
    serialized = json.dumps(payload).lower()

    assert "expected" not in serialized
    assert "answer" in payload["selection_policy"]
