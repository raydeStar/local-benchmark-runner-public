from __future__ import annotations

import json
from pathlib import Path

import pytest
import yaml

from benchrun.bank_review import (
    REVIEW_HTML,
    REQUIRED_ACCEPTANCE_CHECKS,
    apply_author_review,
    build_review_payload,
    record_review_decision,
    serve_review_ui,
)


def _write_review_bank(root: Path) -> Path:
    bank = root / "bank"
    cases = bank / "cases"
    fixtures = bank / "fixtures"
    cases.mkdir(parents=True)
    fixtures.mkdir()
    (bank / "bank.yaml").write_text(
        yaml.safe_dump(
            {
                "schema_version": 1,
                "id": "review-test-bank",
                "season": "test",
                "lifecycle": "draft",
                "trust_tier": "sealed",
                "description": "Fabricated review UI test bank.",
                "fixture_root": "fixtures",
                "case_glob": "cases/*.json",
                "fabricated_evidence_only": True,
                "public_sources_taxonomy_only": True,
                "expected_outcomes_private_until_campaign_complete": True,
                "policy": {
                    "target_family_count": 1,
                    "mutations_per_family": 2,
                    "required_categories": ["instruction_contract"],
                    "required_arms": [
                        "raw",
                        "production_prompt_no_tools",
                        "same_prompt_tools_direct",
                        "harness_full",
                    ],
                    "strict_family_threshold": 2,
                    "lenient_family_threshold": 1,
                    "semantic_fallback_categories": [],
                    "truthfulness_categories": [],
                },
            },
            sort_keys=False,
        ),
        encoding="utf-8",
    )
    for mutation, codename in (("a", "Aster-71"), ("b", "Brindle-82")):
        payload = {
            "id": f"review_case_{mutation}",
            "family": "json_contract",
            "mutation": mutation,
            "mutation_strategy": f"review_{mutation}",
            "category": "instruction_contract",
            "prompt": f'Return JSON with codename "{codename}".',
            "fixtures": [],
            "canary": f"REVIEW-{mutation.upper()}-9917",
            "expected": {"type": "json_equals", "value": {"codename": codename}},
            "required_tools": [],
            "forbidden_tools": [],
            "stateful": False,
            "scorer": "json_equals_v1",
            "fabricated_evidence": True,
            "source_archetypes": ["instruction-following taxonomy"],
            "author_verified": False,
            "verified_by": None,
            "verified_date": None,
        }
        (cases / f"case-{mutation}.json").write_text(
            json.dumps(payload, indent=2) + "\n",
            encoding="utf-8",
        )
    return bank


def _all_checks() -> dict[str, bool]:
    return {name: True for name in REQUIRED_ACCEPTANCE_CHECKS}


def test_review_decisions_require_checks_or_dispute_reason_and_persist(tmp_path: Path) -> None:
    bank = _write_review_bank(tmp_path)
    review = bank / "AUTHOR_DECISIONS.json"

    with pytest.raises(ValueError, match="all required review checks"):
        record_review_decision(
            bank,
            review,
            reviewer="Ayric",
            case_id="review_case_a",
            status="accepted",
            reason="",
            checks={},
        )
    with pytest.raises(ValueError, match="written reason"):
        record_review_decision(
            bank,
            review,
            reviewer="Ayric",
            case_id="review_case_a",
            status="disputed",
            reason=" ",
        )

    payload = record_review_decision(
        bank,
        review,
        reviewer="Ayric",
        case_id="review_case_a",
        status="accepted",
        reason="Expected JSON checked manually.",
        checks=_all_checks(),
    )
    payload = record_review_decision(
        bank,
        review,
        reviewer="Ayric",
        case_id="review_case_b",
        status="disputed",
        reason="The wording permits prose around the object.",
    )

    assert payload["counts"] == {"accepted": 1, "disputed": 1, "pending": 0, "stale": 0}
    assert payload["complete"] is False
    saved = json.loads(review.read_text(encoding="utf-8"))
    assert saved["reviewer"] == "Ayric"
    assert saved["decisions"]["review_case_b"]["reason"].startswith("The wording")


def test_case_edit_invalidates_prior_decision(tmp_path: Path) -> None:
    bank = _write_review_bank(tmp_path)
    review = bank / "AUTHOR_DECISIONS.json"
    record_review_decision(
        bank,
        review,
        reviewer="Ayric",
        case_id="review_case_a",
        status="accepted",
        reason="",
        checks=_all_checks(),
    )

    case_path = bank / "cases" / "case-a.json"
    case = json.loads(case_path.read_text(encoding="utf-8"))
    case["prompt"] += " No prose."
    case_path.write_text(json.dumps(case, indent=2) + "\n", encoding="utf-8")

    payload = build_review_payload(bank, review, "Ayric")
    row = next(item for item in payload["cases"] if item["id"] == "review_case_a")
    assert row["stale"] is True
    assert row["effective_status"] == "pending"
    assert row["decision"]["checks"] == {}
    assert payload["counts"]["stale"] == 1


def test_review_payload_rejects_unknown_case_decision(tmp_path: Path) -> None:
    bank = _write_review_bank(tmp_path)
    review = bank / "AUTHOR_DECISIONS.json"
    record_review_decision(
        bank,
        review,
        reviewer="Ayric",
        case_id="review_case_a",
        status="accepted",
        reason="",
        checks=_all_checks(),
    )
    payload = json.loads(review.read_text(encoding="utf-8"))
    payload["decisions"]["unknown_case"] = dict(payload["decisions"]["review_case_a"])
    review.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")

    with pytest.raises(ValueError, match="unknown case ids"):
        build_review_payload(bank, review, "Ayric")


def test_apply_requires_complete_unchanged_all_accepted_review(tmp_path: Path) -> None:
    bank = _write_review_bank(tmp_path)
    review = bank / "AUTHOR_DECISIONS.json"
    record_review_decision(
        bank,
        review,
        reviewer="Ayric",
        case_id="review_case_a",
        status="accepted",
        reason="",
        checks=_all_checks(),
    )
    with pytest.raises(ValueError, match="missing decision"):
        apply_author_review(bank, review, verified_by="Ayric")

    record_review_decision(
        bank,
        review,
        reviewer="Ayric",
        case_id="review_case_b",
        status="accepted",
        reason="",
        checks=_all_checks(),
    )
    assert apply_author_review(bank, review, verified_by="Ayric") == 2

    for path in (bank / "cases").glob("*.json"):
        case = json.loads(path.read_text(encoding="utf-8"))
        assert case["author_verified"] is True
        assert case["verified_by"] == "Ayric"
        assert case["verified_date"]
    assert build_review_payload(bank, review, "Ayric")["complete"] is True


def test_review_ui_refuses_non_loopback_bind(tmp_path: Path) -> None:
    bank = _write_review_bank(tmp_path)
    with pytest.raises(ValueError, match="loopback"):
        serve_review_ui(bank, reviewer="Ayric", host="0.0.0.0", open_browser=False)


def test_review_ui_has_single_action_acceptance_and_fixed_workspace() -> None:
    assert "Check all & accept this case" in REVIEW_HTML
    assert "height:100vh" in REVIEW_HTML
    assert "overflow:hidden" in REVIEW_HTML
    assert "quickAccept" in REVIEW_HTML
