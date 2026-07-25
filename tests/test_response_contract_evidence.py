from pathlib import Path

import pytest

from benchrun.response_contract_evidence import (
    SUITE_ID,
    build_eval_config,
    build_selection_manifest,
    load_source_cases,
    validate_selection_manifest,
)


def _write_fixture(root: Path, filename: str, source_id: str, answer: str) -> None:
    path = root / "tools" / "SirThaddeus.Harness" / "Suites" / "knowledge-probe-open" / filename
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        "\n".join(
            [
                f"id: {source_id}",
                f'user_message: "Use the web_search tool to find this. Question for {source_id}. Reply with only the answer."',
                "expectations:",
                "  required_keywords:",
                f'    - "{answer}"',
            ]
        ),
        encoding="utf-8",
    )


def _repo(tmp_path: Path) -> Path:
    fixtures = (
        ("09_oscars_2025_best_picture.yaml", "case_09", "alpha"),
        ("10_grand_egyptian_museum_opening_year.yaml", "case_10", "beta"),
        ("11_third_interstellar_object.yaml", "case_11", "gamma"),
        ("12_pope_leo_xiv_regnal_name.yaml", "case_12", "delta"),
    )
    for fixture in fixtures:
        _write_fixture(tmp_path, *fixture)
    return tmp_path


def test_selection_manifest_excludes_plaintext_answers(tmp_path: Path) -> None:
    cases = load_source_cases(_repo(tmp_path))
    manifest = build_selection_manifest(cases)

    assert manifest["suite_id"] == SUITE_ID
    assert manifest["contains_expected_answers"] is False
    assert manifest["item_count"] == 4
    assert "alpha" not in str(manifest)


def test_config_requires_search_and_preserves_strict_contract(tmp_path: Path) -> None:
    repo = _repo(tmp_path)
    config = build_eval_config(
        load_source_cases(repo),
        repo_path=repo,
        base_url="http://127.0.0.1:1234/v1",
        model="model",
        quantization="Q4",
        max_tokens=2048,
        context_tokens=8192,
    )

    items = config["suites"][SUITE_ID]["items"]
    assert len(items) == 4
    assert all(item["required_tools"] == ["web_search"] for item in items)
    assert all("Reply with only" in item["prompt"] for item in items)


def test_selection_manifest_detects_fixture_drift(tmp_path: Path) -> None:
    cases = load_source_cases(_repo(tmp_path))
    frozen = build_selection_manifest(cases)
    drifted = {**frozen, "fingerprint_sha256": "changed"}

    with pytest.raises(ValueError, match="drifted"):
        validate_selection_manifest(frozen, drifted)
