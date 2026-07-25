from __future__ import annotations

from pathlib import Path

import yaml


ROOT = Path(__file__).parents[1]
MANIFEST = ROOT / "experiments" / "redirect" / "RESEARCH_RETIREMENT_MANIFEST.yaml"


def test_retirement_manifest_preserves_core_evidence_and_closes_behavior_lanes() -> None:
    manifest = yaml.safe_load(MANIFEST.read_text(encoding="utf-8"))
    preserved = {
        row["path"]
        for group in manifest["preserve_permanently"].values()
        for row in group
    }

    assert manifest["status"] == "retirement_complete"
    assert "src/benchrun/eval_scoring.py" in preserved
    assert "src/benchrun/answer_blind_attribution.py" in preserved
    assert "src/benchrun/qlora_smoke.py" in preserved
    assert manifest["current_findings"]["active_product_behavior_changes_authorized"] is False
    assert manifest["current_findings"]["external_benchmark_integration_authorized"] is False
    assert manifest["current_findings"]["rationale_or_mmlu_candidate_authorized"] is False
    assert manifest["current_findings"]["remaining_retirement_action"] == "none"
    execution = manifest["retirement_execution"]
    assert execution["external_archive_verified"] is True
    assert execution["historical_local_branches_removed"] is True
    assert execution["historical_remote_branches_removed"] is True
    assert execution["permanent_product_branches"] == ["master", "dev"]
    assert execution["permanent_evaluator_branches"] == ["master"]


def test_retirement_manifest_does_not_delete_without_captured_evidence() -> None:
    manifest = yaml.safe_load(MANIFEST.read_text(encoding="utf-8"))
    evaluator_rows = manifest["archive_or_remove_after_capture"]["evaluator_code"]

    for row in evaluator_rows:
        if row["disposition"] == "remove_from_active_evaluator":
            assert row.get("evidence")
            assert row["execution_status"] == "removed_on_redirect_branch"
            for path in row["paths"]:
                assert not (ROOT / path).exists()
