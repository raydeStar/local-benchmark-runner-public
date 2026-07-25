from __future__ import annotations

import json

import pytest

from benchrun.tool_verification_suite import (
    build_eval_config,
    build_selection_manifest,
    load_excluded_prompt_hashes,
    prompt_sha256,
    render_prompt,
    select_rows,
    validate_selection_manifest,
)


def _rows(count: int = 14) -> list[dict[str, str]]:
    return [
        {
            "question": f"A generalized arithmetic story with value {index}.",
            "answer": f"Work. #### {index + 1}",
        }
        for index in range(count)
    ]


def test_selection_excludes_consumed_prompt_hashes() -> None:
    rows = _rows()
    excluded = {prompt_sha256(rows[0]["question"]), prompt_sha256(rows[1]["question"])[:16]}

    selected = select_rows(rows, excluded_prompt_hashes=excluded, count=10)

    selected_hashes = {prompt_sha256(row["question"]) for row in selected}
    assert prompt_sha256(rows[0]["question"]) not in selected_hashes
    assert prompt_sha256(rows[1]["question"]) not in selected_hashes


def test_selection_seed_and_suite_id_are_parameterized() -> None:
    rows = _rows(30)
    first = select_rows(
        rows,
        excluded_prompt_hashes=set(),
        count=10,
        selection_seed="first-campaign",
    )
    second = select_rows(
        rows,
        excluded_prompt_hashes=set(),
        count=10,
        selection_seed="second-campaign",
    )

    assert [row["question"] for row in first] != [row["question"] for row in second]

    manifest = build_selection_manifest(
        first,
        dataset_fingerprint="fixture",
        suite_id="fresh-suite-v2",
        selection_seed="first-campaign",
    )
    assert manifest["suite_id"] == "fresh-suite-v2"
    assert manifest["selection_seed"] == "first-campaign"


def test_public_manifest_contains_no_answers() -> None:
    selected = select_rows(_rows(), excluded_prompt_hashes=set(), count=10)

    manifest = build_selection_manifest(selected, dataset_fingerprint="fixture")
    serialized = json.dumps(manifest).lower()

    assert manifest["contains_expected_answers"] is False
    assert all("expected_answer" not in item for item in manifest["items"])
    assert "####" not in serialized


def test_generated_config_exposes_python_only_and_uses_same_generic_prompt(tmp_path) -> None:
    selected = select_rows(_rows(), excluded_prompt_hashes=set(), count=10)

    config = build_eval_config(
        selected,
        repo_path=tmp_path,
        base_url="http://127.0.0.1:1234/v1",
        model="fixture-model",
        quantization="Q4",
        max_tokens=128,
        context_tokens=1024,
    )

    items = config["suites"]["tool-integrated-verification-dev-10-v1"]["items"]
    assert len(items) == 10
    assert all(item["allowed_tools"] == ["python_eval"] for item in items)
    assert all(item["required_tools"] == [] for item in items)
    assert all(item["prompt"] == render_prompt(row) for item, row in zip(items, selected))
    assert all("benchmark" not in item["prompt"].lower() for item in items)


def test_generated_config_accepts_direct_numeric_dataset_answers(tmp_path) -> None:
    selected = select_rows(_rows(), excluded_prompt_hashes=set(), count=10)
    selected[0]["answer"] = "1,234"

    config = build_eval_config(
        selected,
        repo_path=tmp_path,
        base_url="http://127.0.0.1:1234/v1",
        model="fixture-model",
        quantization="Q4",
        max_tokens=128,
        context_tokens=1024,
    )

    first = config["suites"]["tool-integrated-verification-dev-10-v1"]["items"][0]
    assert first["expected_answer"] == "1234"


def test_generated_config_uses_requested_suite_id(tmp_path) -> None:
    selected = select_rows(_rows(), excluded_prompt_hashes=set(), count=10)

    config = build_eval_config(
        selected,
        repo_path=tmp_path,
        base_url="http://127.0.0.1:1234/v1",
        model="fixture-model",
        quantization="Q4",
        max_tokens=128,
        context_tokens=1024,
        suite_id="fresh-suite-v2",
    )

    assert list(config["suites"]) == ["fresh-suite-v2"]


def test_loads_exclusions_from_full_and_truncated_hashes(tmp_path) -> None:
    full = "a" * 64
    truncated = "b" * 16
    (tmp_path / "suite.json").write_text(
        json.dumps(
            {
                "items": [
                    {"category": "gsm1k", "prompt_sha256": full},
                    {"category": "gsm1k", "id": f"gsm1k_{truncated}"},
                    {"category": "mmlu_pro", "prompt_sha256": "c" * 64},
                ]
            }
        ),
        encoding="utf-8",
    )

    assert load_excluded_prompt_hashes(tmp_path) == {full, truncated}


def test_frozen_manifest_mismatch_is_rejected() -> None:
    selected = select_rows(_rows(), excluded_prompt_hashes=set(), count=10)
    generated = build_selection_manifest(selected, dataset_fingerprint="fixture")
    frozen = json.loads(json.dumps(generated))
    frozen["selection_seed"] = "changed"

    with pytest.raises(ValueError, match="differs"):
        validate_selection_manifest(generated, frozen)
