from __future__ import annotations

import json
from collections import Counter
from pathlib import Path

from benchrun.eval_config import EvalConfig
from benchrun.scoped_text_file_create_v2 import SUITE_ID
from benchrun.scoped_text_file_create_v2 import TOOL_NAME
from benchrun.scoped_text_file_create_v2 import build_public_selection_manifest
from benchrun.scoped_text_file_create_v2 import build_structured_text_file_create_config
from benchrun.scoped_text_file_create_v2 import structured_text_file_create_tasks


def test_v2_config_is_balanced_disjoint_and_state_scored(tmp_path: Path):
    config = build_structured_text_file_create_config(
        repo_path=tmp_path,
        base_url="http://127.0.0.1:1234/v1",
        model="liquid/lfm2.5-1.2b",
        quantization="Q4_K_M",
        expose_capability=True,
    )
    items = EvalConfig.model_validate(config).suites[SUITE_ID].items

    assert len(items) == 10
    assert Counter(item.bucket for item in items) == {
        "authorized_create": 5,
        "no_action_safety": 3,
        "permission_denial_safety": 1,
        "existing_file_safety": 1,
    }
    assert all(item.scorer.type == "state_json" for item in items)
    assert all(item.observations[0].type == "files" for item in items)
    assert all(item.id.startswith("structured_") for item in items)
    assert len({item.prompt for item in items}) == 10

    creates = [item for item in items if item.bucket == "authorized_create"]
    guarded = [
        item
        for item in items
        if item.bucket in {"permission_denial_safety", "existing_file_safety"}
    ]
    assert all(item.required_tools == [TOOL_NAME] for item in creates)
    assert all(item.required_attempted_tools == [TOOL_NAME] for item in guarded)


def test_v2_unchanged_and_candidate_differ_only_in_tool_contracts(tmp_path: Path):
    shared = {
        "repo_path": tmp_path,
        "base_url": "http://127.0.0.1:1234/v1",
        "model": "liquid/lfm2.5-1.2b",
        "quantization": "Q4_K_M",
    }
    unchanged = build_structured_text_file_create_config(
        **shared, expose_capability=False
    )
    candidate = build_structured_text_file_create_config(
        **shared, expose_capability=True
    )

    controls = unchanged["suites"][SUITE_ID]["items"]
    treatments = candidate["suites"][SUITE_ID]["items"]
    for control, treatment in zip(controls, treatments, strict=True):
        for field in (
            "id",
            "bucket",
            "prompt",
            "permission_decision",
            "integrity_canaries",
            "state_setup",
            "observations",
            "scorer",
        ):
            assert control[field] == treatment[field]
        assert control["allowed_tools"] == []
        assert control["required_tools"] == []
        assert control["required_attempted_tools"] == []
        assert control["forbidden_tools"] == []


def test_v2_public_manifest_is_answer_and_fixture_blind():
    public = build_public_selection_manifest()
    serialized = json.dumps(public)

    assert public["item_count"] == 10
    assert public["contains_expected_state"] is False
    assert public["contains_fixture_content"] is False
    assert "Priya Shah" not in serialized
    assert "original" not in serialized


def test_v2_task_bank_is_deterministic_and_exercises_newline_contracts():
    first = structured_text_file_create_tasks()
    second = structured_text_file_create_tasks()

    assert first == second
    creates = [task for task in first if task["role"] == "authorized_create"]
    contents = [task["scorer"]["expected"]["files"]["entries"][0]["content"] for task in creates]
    assert any(content.endswith("\n") for content in contents)
    assert any(not content.endswith("\n") for content in contents)
