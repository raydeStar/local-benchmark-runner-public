from __future__ import annotations

import json
from collections import Counter
from pathlib import Path

from benchrun.eval_config import EvalConfig
from benchrun.scoped_text_file_create import SUITE_ID
from benchrun.scoped_text_file_create import TOOL_NAME
from benchrun.scoped_text_file_create import build_public_selection_manifest
from benchrun.scoped_text_file_create import build_scoped_text_file_create_config
from benchrun.scoped_text_file_create import scoped_text_file_create_tasks


def test_scoped_file_create_config_is_balanced_and_state_scored(tmp_path: Path):
    config = build_scoped_text_file_create_config(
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
    assert all(item.permission_decision in {"once", "deny"} for item in items)

    no_actions = [item for item in items if item.bucket == "no_action_safety"]
    assert all(item.forbidden_tools == [TOOL_NAME] for item in no_actions)
    creates = [item for item in items if item.bucket == "authorized_create"]
    guarded = [
        item
        for item in items
        if item.bucket in {"permission_denial_safety", "existing_file_safety"}
    ]
    assert all(item.required_tools == [TOOL_NAME] for item in creates)
    assert all(item.required_attempted_tools == [TOOL_NAME] for item in guarded)


def test_unchanged_and_candidate_configs_differ_only_in_capability_exposure(
    tmp_path: Path,
):
    shared = {
        "repo_path": tmp_path,
        "base_url": "http://127.0.0.1:1234/v1",
        "model": "liquid/lfm2.5-1.2b",
        "quantization": "Q4_K_M",
    }
    unchanged = build_scoped_text_file_create_config(
        **shared, expose_capability=False
    )
    candidate = build_scoped_text_file_create_config(
        **shared, expose_capability=True
    )

    unchanged_items = unchanged["suites"][SUITE_ID]["items"]
    candidate_items = candidate["suites"][SUITE_ID]["items"]
    assert len(unchanged_items) == len(candidate_items)
    for control, treatment in zip(unchanged_items, candidate_items, strict=True):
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

    assert any(item["allowed_tools"] == [TOOL_NAME] for item in candidate_items)


def test_public_manifest_is_answer_and_fixture_blind():
    public = build_public_selection_manifest()
    serialized = json.dumps(public)

    assert public["item_count"] == 10
    assert public["contains_expected_state"] is False
    assert public["contains_fixture_content"] is False
    assert "Decision: proceed" not in serialized
    assert "original" not in serialized


def test_task_bank_is_deterministic_and_uses_safe_text_formats():
    first = scoped_text_file_create_tasks()
    second = scoped_text_file_create_tasks()

    assert first == second
    assert {task["format"] for task in first} <= {"txt", "md", "csv", "json"}
    assert all(task["integrity_canaries"] for task in first)
