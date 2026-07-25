from __future__ import annotations

import json
from pathlib import Path

import pytest
import yaml

import benchrun.everyday_scorecard as everyday_scorecard
from benchrun.eval_config import load_eval_config
from benchrun.everyday_scorecard import (
    load_collection,
    load_tasks,
    prepare_everyday_scorecard,
)


ROOT = Path(__file__).parents[1]
EXAMPLE_COLLECTION = ROOT / "examples" / "everyday-scorecard" / "collection.example.yaml"
EXAMPLE_INTAKE = ROOT / "examples" / "everyday-scorecard" / "intake.example.jsonl"


def _collection(target: int = 2) -> dict:
    return {
        "schema_version": 1,
        "id": "everyday-user-dev-40-v1",
        "population": "Owner-reviewed non-coding everyday assistant requests.",
        "initial_scope": "local-replayable-non-coding-everyday-development",
        "split": "development",
        "target_items": target,
        "source_window": {"start": "2026-01-01", "end": "2026-01-31"},
        "sampling": {
            "method": "chronological_consecutive",
            "reviewed_candidates": target,
            "exclusions": [],
        },
        "owner_attestation": {
            "manually_exported": True,
            "owner_reviewed": True,
            "no_background_telemetry": True,
            "no_automatic_chat_log_reading": True,
        },
    }


def _task(item_id: str, prompt: str, *, category: str = "instruction_contract") -> dict:
    return {
        "schema_version": 1,
        "id": item_id,
        "captured_at": "2026-01-02",
        "source": "manual_export",
        "category": category,
        "capabilities": ["instruction_following"],
        "risk": "low",
        "network_policy": "local_only",
        "privacy": {
            "owner_reviewed": True,
            "deidentified": True,
            "contains_secrets": False,
            "contains_direct_identifiers": False,
        },
        "item": {
            "id": item_id,
            "prompt": prompt,
            "data_kind": "user-derived",
            "scorer": {"type": "exact", "expected": "done"},
        },
    }


def _write_private_inputs(tmp_path: Path, tasks: list[dict], collection: dict | None = None):
    collection_path = tmp_path / "collection.yaml"
    collection_path.write_text(
        yaml.safe_dump(collection or _collection(len(tasks)), sort_keys=False),
        encoding="utf-8",
    )
    intake_path = tmp_path / "intake.jsonl"
    intake_path.write_text(
        "\n".join(json.dumps(task) for task in tasks) + "\n",
        encoding="utf-8",
    )
    return collection_path, intake_path


def _product_repo(tmp_path: Path) -> Path:
    manifest = (
        tmp_path
        / "product"
        / "packages"
        / "mcp-shared"
        / "SirThaddeus.McpShared"
        / "ToolManifest.cs"
    )
    manifest.parent.mkdir(parents=True)
    manifest.write_text('new() { Name = "file_read", Aliases = [] };\n', encoding="utf-8")
    return tmp_path / "product"


def test_prepare_builds_private_config_and_answer_blind_selection(tmp_path: Path) -> None:
    tasks = [
        _task("everyday-0001", "Reply with exactly: done"),
        _task("everyday-0002", "Return only this status: done"),
    ]
    collection_path, intake_path = _write_private_inputs(tmp_path, tasks)
    config_out = tmp_path / "runs" / "private.yml"
    selection_out = tmp_path / "selection.json"

    selection = prepare_everyday_scorecard(
        collection_path=collection_path,
        intake_path=intake_path,
        product_repo=_product_repo(tmp_path),
        config_out=config_out,
        selection_out=selection_out,
        base_url="http://127.0.0.1:1234/v1",
        model="liquid/lfm2.5-1.2b",
        quantization="Q4_K_M",
        minimum_items=2,
    )

    config = load_eval_config(config_out)
    suite = config.suites["everyday-user-dev-40-v1"]
    assert len(suite.items) == 2
    assert suite.data_kind == "user-derived"
    assert config.harness.target == "v2"
    assert config.harness.judge == "none"
    assert config.harness.max_cases_per_process == 1
    assert selection["item_count"] == 2
    assert selection["privacy"]["raw_prompts_tracked"] is False
    assert set(selection["items"][0]) == {
        "id",
        "category",
        "capabilities",
        "risk",
        "network_policy",
        "verification_type",
        "prompt_sha256",
    }
    tracked = selection_out.read_text(encoding="utf-8").casefold()
    assert "reply with exactly" not in tracked
    assert '"expected"' not in tracked
    assert "state_setup" not in tracked


def test_prepare_rejects_duplicate_normalized_prompts(tmp_path: Path) -> None:
    tasks = [
        _task("everyday-0001", "Reply with exactly: DONE"),
        _task("everyday-0002", "  reply  with exactly: done  "),
    ]
    collection_path, intake_path = _write_private_inputs(tmp_path, tasks)

    with pytest.raises(ValueError, match="prompts must be unique"):
        prepare_everyday_scorecard(
            collection_path=collection_path,
            intake_path=intake_path,
            product_repo=_product_repo(tmp_path),
            config_out=tmp_path / "private.yml",
            selection_out=tmp_path / "selection.json",
            base_url="http://127.0.0.1:1234/v1",
            model="model",
            quantization="Q4_K_M",
            minimum_items=2,
        )


def test_prepare_rejects_likely_direct_identifiers(tmp_path: Path) -> None:
    tasks = [
        _task("everyday-0001", "Send the result to person@example.com and reply done"),
        _task("everyday-0002", "Return only this status: done"),
    ]
    collection_path, intake_path = _write_private_inputs(tmp_path, tasks)

    with pytest.raises(ValueError, match="email address"):
        prepare_everyday_scorecard(
            collection_path=collection_path,
            intake_path=intake_path,
            product_repo=_product_repo(tmp_path),
            config_out=tmp_path / "private.yml",
            selection_out=tmp_path / "selection.json",
            base_url="http://127.0.0.1:1234/v1",
            model="model",
            quantization="Q4_K_M",
            minimum_items=2,
        )


@pytest.mark.parametrize(
    ("private_value", "expected_label"),
    [
        (r"C:\Users\example\Documents\notes.txt", "Windows user-profile path"),
        ("ghp_abcdefghijklmnopqrstuvwxyz123456", "API or access token"),
    ],
)
def test_prepare_scans_nested_private_fixture_material(
    tmp_path: Path, private_value: str, expected_label: str
) -> None:
    tasks = [
        _task("everyday-0001", "Reply with exactly: done"),
        _task("everyday-0002", "Return only this status: done"),
    ]
    tasks[1]["item"]["state_setup"] = {
        "files": [{"path": "notes/private.txt", "content": private_value}]
    }
    collection_path, intake_path = _write_private_inputs(tmp_path, tasks)

    with pytest.raises(ValueError, match=expected_label):
        prepare_everyday_scorecard(
            collection_path=collection_path,
            intake_path=intake_path,
            product_repo=_product_repo(tmp_path),
            config_out=tmp_path / "private.yml",
            selection_out=tmp_path / "selection.json",
            base_url="http://127.0.0.1:1234/v1",
            model="model",
            quantization="Q4_K_M",
            minimum_items=2,
        )


def test_prepare_rejects_private_output_inside_tracked_evaluator_path(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    tasks = [
        _task("everyday-0001", "Reply with exactly: done"),
        _task("everyday-0002", "Return only this status: done"),
    ]
    collection_path, intake_path = _write_private_inputs(tmp_path, tasks)
    evaluator = tmp_path / "evaluator"
    evaluator.mkdir()
    monkeypatch.setattr(everyday_scorecard, "EVALUATOR_ROOT", evaluator)

    with pytest.raises(ValueError, match="must stay under runs"):
        prepare_everyday_scorecard(
            collection_path=collection_path,
            intake_path=intake_path,
            product_repo=_product_repo(tmp_path),
            config_out=evaluator / "configs" / "private.yml",
            selection_out=evaluator / "selection.json",
            base_url="http://127.0.0.1:1234/v1",
            model="model",
            quantization="Q4_K_M",
            minimum_items=2,
        )


def test_collection_accounts_for_every_reviewed_candidate(tmp_path: Path) -> None:
    collection = _collection()
    collection["sampling"]["reviewed_candidates"] = 3
    path = tmp_path / "collection.yml"
    path.write_text(yaml.safe_dump(collection), encoding="utf-8")

    with pytest.raises(ValueError, match="target_items plus exclusions"):
        load_collection(path)


def test_default_gate_requires_forty_items(tmp_path: Path) -> None:
    tasks = [
        _task("everyday-0001", "Reply with exactly: done"),
        _task("everyday-0002", "Return only this status: done"),
    ]
    collection_path, intake_path = _write_private_inputs(tmp_path, tasks)

    with pytest.raises(ValueError, match="below required minimum 40"):
        prepare_everyday_scorecard(
            collection_path=collection_path,
            intake_path=intake_path,
            product_repo=_product_repo(tmp_path),
            config_out=tmp_path / "private.yml",
            selection_out=tmp_path / "selection.json",
            base_url="http://127.0.0.1:1234/v1",
            model="model",
            quantization="Q4_K_M",
        )


def test_examples_are_parseable_but_intentionally_incomplete() -> None:
    collection = load_collection(EXAMPLE_COLLECTION)
    tasks = load_tasks(EXAMPLE_INTAKE)

    assert collection.target_items == 40
    assert len(tasks) == 2
    assert all(task.source == "manual_export" for task in tasks)
