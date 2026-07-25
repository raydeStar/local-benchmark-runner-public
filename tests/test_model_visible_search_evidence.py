from pathlib import Path

import pytest

from benchrun.model_visible_search_evidence import (
    CASES,
    SUITE_ID,
    build_eval_config,
    build_selection_manifest,
    validate_selection_manifest,
)


def test_selection_manifest_hides_plaintext_answers() -> None:
    manifest = build_selection_manifest()

    assert manifest["suite_id"] == SUITE_ID
    assert manifest["contains_expected_answers"] is False
    assert manifest["item_count"] == 6
    assert all(case.expected not in str(manifest) for case in CASES)


def test_config_requires_web_search_and_strict_response_contract() -> None:
    config = build_eval_config(
        repo_path=Path("product"),
        base_url="http://127.0.0.1:1234/v1",
        model="model",
        quantization="Q4",
        max_tokens=2048,
        context_tokens=8192,
    )

    items = config["suites"][SUITE_ID]["items"]
    assert len(items) == 6
    assert all(item["required_tools"] == ["web_search"] for item in items)
    assert all("Reply with only" in item["prompt"] for item in items)


def test_selection_manifest_detects_drift() -> None:
    frozen = build_selection_manifest()
    drifted = {**frozen, "item_count": 7}

    with pytest.raises(ValueError, match="drifted"):
        validate_selection_manifest(frozen, drifted)
