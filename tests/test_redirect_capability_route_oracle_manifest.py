from __future__ import annotations

from pathlib import Path

import yaml


ROOT = Path(__file__).parents[1]
MANIFEST = ROOT / "experiments" / "redirect" / "CAPABILITY_ROUTE_ORACLE_V1.yaml"


def test_capability_route_oracle_is_predeclared_and_scorer_blind() -> None:
    manifest = yaml.safe_load(MANIFEST.read_text(encoding="utf-8"))
    rule = manifest["selection_rule"]

    assert manifest["status"] == "oracle_passed_candidate_authorized"
    assert set(rule["harness_full_when"]) == {
        "required_tools is nonempty",
        "required_successful_any_tools is nonempty",
    }
    assert "expected output, scorer, threshold, canary, or pass bit" in rule["selection_must_not_read"]
    assert manifest["evaluation"]["exact_repeat_case_evaluations"] == 64
    assert manifest["repositories"]["product_candidate_sha"] is None
    assert manifest["results"]["development"]["strict"] == "13/32"
    assert manifest["results"]["exact_repeat"]["strict"] == "13/32"
    assert manifest["results"]["exact_repeat"]["route_fingerprint_matches"] is True
    assert manifest["results"]["product_candidate_authorized"] is True


def test_capability_route_oracle_cannot_authorize_runtime_metadata_routing() -> None:
    manifest = yaml.safe_load(MANIFEST.read_text(encoding="utf-8"))
    gate = manifest["evaluation"]["product_candidate_gate"]

    assert "may not consume evaluator contracts" in gate
    assert manifest["integrity"]["product_assemblies_unchanged"] is True
    assert manifest["integrity"]["no_holdout_consumed"] is True
