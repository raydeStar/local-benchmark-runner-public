"""End-to-end coverage for the demo bank and the quickstart command.

The pipeline is exercised with the `mock` provider, so these tests run the real
compile -> run -> cluster path without making a single inference call.
"""

from __future__ import annotations

from pathlib import Path

import pytest
import yaml

from benchrun.bank import load_bank_cases, load_bank_spec, validate_bank
from benchrun.quickstart import (
    QuickstartRefused,
    is_infrastructure_failure,
    render_report,
    run_quickstart,
)

REPO = Path(__file__).resolve().parents[1]
DEMO = REPO / "banks" / "demo"

# What a perfect model would answer. Derived from the bank, not hard-coded, for
# everything except the state families, which cannot pass without tool calls.
EXPECTED_TOKENS = {
    "demo_contract_token_a": "ACK-BOREALIS-3301",
    "demo_contract_token_b": "ACK-KESTREL-4417",
    "demo_contract_token_c": "ACK-MERIDIAN-5529",
    "demo_contract_token_d": "ACK-SABLEPORT-6642",
}


def _perfect_responses() -> dict[str, str]:
    """Correct answers for every case the `raw` arm can possibly satisfy."""

    spec = load_bank_spec(DEMO)
    responses = dict(EXPECTED_TOKENS)
    for _path, case in load_bank_cases(DEMO, spec):
        if case.expected.type == "numeric":
            responses[case.id] = f"{case.expected.value:.2f}"
    return responses


# --------------------------------------------------------------------------
# The bank itself
# --------------------------------------------------------------------------


def test_demo_bank_is_three_families_of_four_and_validates() -> None:
    report = validate_bank(DEMO)

    assert report.valid is True
    assert report.case_count == 12
    assert report.family_count == 3
    assert set(report.family_counts.values()) == {4}
    assert report.bank_sha256


def test_demo_bank_is_not_sealed_and_never_a_judge() -> None:
    spec = load_bank_spec(DEMO)

    assert spec.trust_tier == "dev"
    assert spec.lifecycle == "draft"
    assert spec.retired_on is None
    # No sealed manifest, so nothing claims this bank ever judged anything.
    assert not (DEMO / "MANIFEST.json").exists()


def test_demo_bank_covers_the_three_required_contract_types() -> None:
    spec = load_bank_spec(DEMO)
    cases = [case for _path, case in load_bank_cases(DEMO, spec)]
    categories = {case.category for case in cases}

    assert categories == {
        "instruction_contract",
        "local_file_extraction",
        "verified_state_change",
    }
    scorers = {case.category: case.scorer for case in cases}
    assert scorers["instruction_contract"] == "literal_text_v1"
    assert scorers["local_file_extraction"] == "numeric_tolerance_v1"
    assert scorers["verified_state_change"] == "final_state_json_v1"


def test_demo_bank_entities_are_fabricated_and_canaries_are_in_fixtures() -> None:
    spec = load_bank_spec(DEMO)
    for _path, case in load_bank_cases(DEMO, spec):
        assert case.fabricated_evidence is True
        # The canary must never be reachable from the prompt or the answer.
        assert case.canary.casefold() not in case.prompt.casefold()
        assert case.canary.casefold() not in str(case.expected.value).casefold()
        for fixture_name in case.fixtures:
            text = (DEMO / spec.fixture_root / fixture_name).read_text(encoding="utf-8")
            assert case.canary in text


def test_demo_file_totals_recompute_from_their_fixtures() -> None:
    """The expected answer must be derivable from the fixture, by hand."""

    spec = load_bank_spec(DEMO)
    checked = 0
    for _path, case in load_bank_cases(DEMO, spec):
        if case.category != "local_file_extraction":
            continue
        text = (DEMO / spec.fixture_root / case.fixtures[0]).read_text(encoding="utf-8")
        values = {}
        for line in text.splitlines():
            if ":" in line:
                key, _, raw = line.partition(":")
                try:
                    values[key.strip()] = float(raw.strip())
                except ValueError:
                    continue
        assert values["subtotal"] + values["freight"] == pytest.approx(case.expected.value)
        # The distractor must not equal the answer.
        assert values["quoted_total"] != pytest.approx(case.expected.value)
        checked += 1
    assert checked == 4


# --------------------------------------------------------------------------
# quickstart end to end
# --------------------------------------------------------------------------


def test_quickstart_runs_end_to_end_and_clusters_by_family(tmp_path: Path) -> None:
    report = run_quickstart(
        DEMO,
        model="mock-model",
        modes=["raw"],
        runs_dir=tmp_path / "runs",
        work_dir=tmp_path / "cfg",
        provider_type="mock",
        mock_responses=_perfect_responses(),
    )

    assert report.bank_id == "demo"
    assert report.run_dirs and report.run_dirs[0].is_dir()
    rows = report.mode_results["raw"]
    assert [row.family for row in rows] == [
        "demo_contract_token",
        "demo_file_total",
        "demo_state_page",
    ]
    assert all(row.total == 4 for row in rows)

    by_family = {row.family: row for row in rows}
    # The contract family needs no evidence, so a correct answer is enough.
    assert by_family["demo_contract_token"].passed == 4
    assert by_family["demo_contract_token"].strict is True

    # The file and state families cannot pass in the `raw` arm even when the
    # answer string is exactly right, because they require a successful
    # `file_read` / `wiki_page_create` and the raw arm has no tools. This is the
    # "verified" in verified task completion: a lucky-looking answer with no
    # evidence behind it does not count. It is also precisely what the four-arm
    # design is for -- see docs/METHODOLOGY.md.
    assert by_family["demo_file_total"].passed == 0
    assert by_family["demo_file_total"].strict is False
    assert by_family["demo_state_page"].strict is False
    # And none of that is an infrastructure problem.
    assert all(row.infrastructure_failures == 0 for row in rows)

    payload = report.as_dict()
    assert payload["modes"]["raw"]["strict_family_completion"] == 1
    assert payload["modes"]["raw"]["families"] == 3
    assert payload["modes"]["raw"]["cases_total"] == 12


def test_quickstart_report_renders_family_clusters(tmp_path: Path) -> None:
    report = run_quickstart(
        DEMO,
        model="mock-model",
        modes=["raw"],
        runs_dir=tmp_path / "runs",
        work_dir=tmp_path / "cfg",
        provider_type="mock",
        mock_responses=_perfect_responses(),
    )

    text = render_report(report)

    assert "strict family completion : 1/3" in text
    assert "demo_contract_token" in text
    assert "demo_file_total" in text
    assert "demo_state_page" in text
    assert "Families, not cases, are the unit of analysis" in text


def test_quickstart_counts_wrong_answers_as_model_failure(tmp_path: Path) -> None:
    responses = _perfect_responses()
    responses["demo_contract_token_a"] = "Sure! Here you go: ACK-BOREALIS-3301"

    report = run_quickstart(
        DEMO,
        model="mock-model",
        modes=["raw"],
        runs_dir=tmp_path / "runs",
        work_dir=tmp_path / "cfg",
        provider_type="mock",
        mock_responses=responses,
    )

    contract = {row.family: row for row in report.mode_results["raw"]}["demo_contract_token"]
    # A literal contract means literal: surrounding prose is a failure.
    assert contract.passed == 3
    assert contract.strict is False
    assert contract.lenient is True
    assert contract.infrastructure_failures == 0


# --------------------------------------------------------------------------
# Refusals and failure classification
# --------------------------------------------------------------------------


def test_quickstart_refuses_a_sealed_unretired_bank(tmp_path: Path) -> None:
    """A judge must not be spent on a smoke test."""

    bank = tmp_path / "sealed-bank"
    (bank / "cases").mkdir(parents=True)
    (bank / "fixtures").mkdir()
    (bank / "bank.yaml").write_text(
        yaml.safe_dump(
            {
                "schema_version": 1,
                "id": "sealed-fake-s9",
                "season": "s9",
                "lifecycle": "sealed",
                "trust_tier": "sealed",
                "description": "Synthetic protected bank.",
                "fixture_root": "fixtures",
                "fabricated_evidence_only": True,
                "public_sources_taxonomy_only": True,
                "expected_outcomes_private_until_campaign_complete": True,
                "policy": {
                    "target_family_count": 1,
                    "mutations_per_family": 1,
                    "strict_family_threshold": 1,
                    "lenient_family_threshold": 1,
                },
            }
        ),
        encoding="utf-8",
    )

    with pytest.raises(QuickstartRefused, match="sealed, unretired bank"):
        run_quickstart(bank, model="mock-model", runs_dir=tmp_path / "runs")


def test_infrastructure_failure_is_not_model_failure() -> None:
    """Transport and harness errors must never be scored as wrong answers."""

    assert is_infrastructure_failure({"runtime_error": "connection refused"}) is True
    assert is_infrastructure_failure({"failure_kind": "infrastructure_failure"}) is True
    assert is_infrastructure_failure({"status": "infrastructure_failure"}) is True
    assert is_infrastructure_failure({"passed": False}) is False
    assert is_infrastructure_failure({"passed": True}) is False


def test_infrastructure_failures_are_counted_separately_from_wrong_answers(
    tmp_path: Path,
) -> None:
    """An unreachable endpoint must report as infrastructure, not as a bad model."""

    report = run_quickstart(
        DEMO,
        model="unreachable-model",
        # Port 1 is reserved and nothing listens there, so every call errors.
        base_url="http://127.0.0.1:1/v1",
        modes=["raw"],
        runs_dir=tmp_path / "runs",
        work_dir=tmp_path / "cfg",
        timeout_seconds=2,
    )

    rows = report.mode_results["raw"]
    total_infra = sum(row.infrastructure_failures for row in rows)
    total_passed = sum(row.passed for row in rows)

    assert total_infra == 12, "every call should be classified as infrastructure"
    assert total_passed == 0
    assert all(row.clean is False for row in rows)
    assert "NOT model failures" in render_report(report)
