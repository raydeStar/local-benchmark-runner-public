from __future__ import annotations

import json
from pathlib import Path

import yaml


ROOT = Path(__file__).resolve().parents[1]
SUITE = ROOT / "experiments" / "suites" / "wiki-root-default-location-oracle-dev-8-v1.json"
MANIFEST = (
    ROOT / "experiments" / "manifests" / "wiki-root-default-location-oracle-v1.yaml"
)


def test_oracle_is_fresh_paired_and_answer_blind() -> None:
    suite = json.loads(SUITE.read_text(encoding="utf-8"))
    cases = suite["cases"]
    full = [case for case in cases if case["arm"] == "full_schema"]
    minimal = [case for case in cases if case["arm"] == "name_only_schema"]

    assert len(full) == len(minimal) == 8
    assert [case["prompt"] for case in full] == [case["prompt"] for case in minimal]
    assert all(case["exact_arguments"] is True for case in cases)
    assert all("expected_arguments" not in json.dumps(case["tool"]) for case in cases)


def test_oracle_changes_only_application_owned_path_surface() -> None:
    suite = json.loads(SUITE.read_text(encoding="utf-8"))
    cases = suite["cases"]
    for index in range(0, len(cases), 2):
        full = cases[index]
        minimal = cases[index + 1]
        assert full["prompt"] == minimal["prompt"]
        assert full["expected_arguments"] == minimal["expected_arguments"]
        full_properties = full["tool"]["function"]["parameters"]["properties"]
        minimal_properties = minimal["tool"]["function"]["parameters"]["properties"]
        assert set(full_properties) == {"name", "path"}
        assert set(minimal_properties) == {"name"}
        assert full["tool"]["function"]["parameters"]["required"] == ["name"]
        assert minimal["tool"]["function"]["parameters"]["required"] == ["name"]


def test_manifest_predeclares_a_reproducible_oracle_before_product_code() -> None:
    manifest = yaml.safe_load(MANIFEST.read_text(encoding="utf-8"))

    assert manifest["status"] == "oracle-passed-product-candidate-authorized"
    assert manifest["configuration"]["tools_executed"] is False
    assert manifest["evaluation"]["planned_case_evaluations_per_invocation"] == 16
    assert manifest["evaluation"]["planned_invocations_before_product_code"] == 2
    assert manifest["evaluation"]["holdout"]["consumed"] is False
    assert manifest["integrity"]["consumed_confirmation_validation_reused"] is False
    assert "at least 2/8" in manifest["evaluation"]["oracle_success_rule"]
    assert manifest["verdict"]["decision"] == "oracle-passed-product-candidate-authorized"
    assert manifest["results"]["development"]["paired_losses"] == 0
    assert manifest["results"]["exact_repeat"]["paired_losses"] == 0
