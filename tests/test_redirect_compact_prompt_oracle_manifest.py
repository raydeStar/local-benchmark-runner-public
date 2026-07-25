from __future__ import annotations

import hashlib
from pathlib import Path

import yaml


ROOT = Path(__file__).parents[1]
MANIFEST = ROOT / "experiments" / "redirect" / "COMPACT_INVARIANT_PROMPT_ORACLE_V1.yaml"


def test_compact_prompt_oracle_is_predeclared_and_benchmark_agnostic() -> None:
    manifest = yaml.safe_load(MANIFEST.read_text(encoding="utf-8"))
    prompt = manifest["compact_system_prompt"]["text"]

    assert manifest["status"] == "oracle_rejected"
    assert manifest["results"]["development_gate_passed"] is False
    assert manifest["verdict"]["decision"] == "oracle_rejected"
    assert hashlib.sha256(prompt.encode("utf-8")).hexdigest() == (
        manifest["compact_system_prompt"]["utf8_sha256"]
    )
    assert manifest["compact_system_prompt"]["benchmark_terms_present"] is False
    assert manifest["integrity"]["product_assemblies_unchanged"] is True
    assert manifest["evaluation"]["hot_invocations"] == 1


def test_compact_prompt_oracle_report_is_answer_blind_and_below_gate() -> None:
    report_path = (
        ROOT
        / "experiments"
        / "redirect"
        / "findings"
        / "COMPACT_INVARIANT_PROMPT_ORACLE_R1.json"
    )
    report = yaml.safe_load(report_path.read_text(encoding="utf-8"))

    assert report["answer_blind"] is True
    assert report["strict_count"] == 11
    assert report["paired"]["versus_harness"]["strict_delta"] == 2
    assert report["paired"]["versus_raw"]["strict_delta"] == 2
    assert report["safety"]["no_action_strict"] == "3/3"


def test_compact_prompt_route_cannot_use_task_content_or_scores() -> None:
    manifest = yaml.safe_load(MANIFEST.read_text(encoding="utf-8"))
    forbidden = " ".join(manifest["selection_rule"]["selection_must_not_read"])

    assert "prompt" in forbidden
    assert "expected output" in forbidden
    assert "pass bit" in forbidden
    assert manifest["selection_rule"]["compact_direct_otherwise"] is True
