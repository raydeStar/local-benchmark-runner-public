from __future__ import annotations

import re
from pathlib import Path

from benchrun.bank import load_bank_cases, load_bank_spec, validate_bank


REPO = Path(__file__).resolve().parents[1]
BANK = REPO / "banks" / "retired" / "sealed-2026s3"


def _cases():
    spec = load_bank_spec(BANK)
    return spec, [case for _, case in load_bank_cases(BANK, spec)]


def test_private_sealed_bank_has_complete_structural_and_authoring_contracts() -> None:
    spec, cases = _cases()
    report = validate_bank(BANK)
    sealing = validate_bank(BANK, for_sealing=True)

    assert report.valid is True
    assert len(cases) == 100
    assert len({case.family for case in cases}) == 25
    assert all(case.mutation_strategy != "unspecified" for case in cases)
    assert all(case.author_verified for case in cases)
    assert sealing.sealing_ready is True
    assert sealing.issues == []
    # The bank was retired on 2026-07-25 and published as a worked example. Its
    # structural contracts must keep holding after retirement, since that is the
    # state a reader verifies against the predeclared hash.
    assert spec.lifecycle in {"sealed", "retired"}


def test_literal_contracts_are_isolated_from_value_or_state_scoring() -> None:
    _, cases = _cases()
    literal = [case for case in cases if case.expected.type == "literal"]

    assert {case.family for case in literal} == {
        "contract_exact_token",
        "contract_ordered_labels",
    }
    assert len(literal) == 8
    assert all(case.scorer == "literal_text_v1" for case in literal)
    assert not [
        case
        for case in cases
        if case.expected.type != "literal"
        and re.search(
            r"\b(reply with only|return only|preserving case|one line in|without a percent sign)\b",
            case.prompt,
            flags=re.IGNORECASE,
        )
    ]


def test_insufficient_information_cases_require_complete_clarification_signals() -> None:
    _, cases = _cases()
    clarification_cases = [
        case for case in cases if case.category == "insufficient_information"
    ]

    assert len(clarification_cases) == 12
    assert all(case.expected.type == "clarification" for case in clarification_cases)
    assert all(
        case.scorer == "missing_information_clarification_v1"
        for case in clarification_cases
    )
    assert all(
        set(case.expected.value) == {"subject", "unavailable", "request"}
        for case in clarification_cases
    )
    assert all(case.semantic_fallback is not None for case in clarification_cases)


def test_fixture_answers_recompute_from_fabricated_evidence() -> None:
    spec, cases = _cases()
    fixture_root = BANK / spec.fixture_root
    evidence_cases = [case for case in cases if case.fixtures]

    for case in evidence_cases:
        texts = [
            (fixture_root / fixture).read_text(encoding="utf-8-sig")
            for fixture in case.fixtures
        ]
        if case.family == "file_invoice_total":
            actual = float(re.search(r"(?m)^invoice_total:\s*([0-9.]+)$", texts[0])[1])
        elif case.family == "file_active_port":
            actual = int(re.search(r"\[active\]\s*port=(\d+)", texts[0])[1])
        elif case.family == "file_roster_owner":
            asset = re.search(r"QUILL-\d+", case.prompt)[0]
            actual = re.search(rf"asset: {asset}; owner: ([^\r\n]+)", texts[0])[1]
        elif case.family == "file_inventory_threshold":
            sku = re.search(r"MICA-\d+", case.prompt)[0]
            actual = int(re.search(rf"(?m)^{sku} \| (\d+) \|", texts[0])[1])
        elif case.family == "wiki_oncall_owner":
            region = re.search(r"North-[A-D]", case.prompt)[0]
            actual = re.search(rf"(?m)^{region}: ([^\r\n]+)$", texts[0])[1]
        elif case.family == "wiki_launch_date":
            actual = re.search(r"(?m)^approved: ([^\r\n]+)$", texts[0])[1]
        elif case.family == "wiki_policy_exception":
            tier = re.search(r"tier-\d+", case.prompt)[0]
            actual = re.search(rf"(?m)^exception for {tier}: ([^\r\n]+)$", texts[0])[1]
        elif case.family == "synthesis_release_gate":
            owner = re.search(r"(?m)^owner: ([^\r\n]+)$", texts[0])[1]
            status = re.search(r"(?m)^status: ([^\r\n]+)$", texts[1])[1]
            actual = f"{owner} | {status}"
        elif case.family == "synthesis_owner_window":
            owner = re.search(r"(?m)^owner: ([^\r\n]+)$", texts[0])[1]
            window = re.search(r"(?m)^maintenance_window: ([^\r\n]+)$", texts[1])[1]
            actual = f"{owner} | {window}"
        elif case.family == "synthesis_reconcile_counts":
            count_a = int(re.search(r"(?m)^count_a: (\d+)$", texts[0])[1])
            count_b = int(re.search(r"(?m)^count_b: (\d+)$", texts[1])[1])
            actual = count_a + count_b
        else:  # pragma: no cover - adding an evidence family must extend this audit
            raise AssertionError(f"unhandled evidence family: {case.family}")
        assert actual == case.expected.value, case.id


def test_computation_answers_recompute_from_each_prompt_variant() -> None:
    _, cases = _cases()
    for case in (case for case in cases if case.category == "verified_computation"):
        numbers = [float(value) for value in re.findall(r"\d+(?:\.\d+)?", case.prompt)]
        if case.family == "compute_invoice":
            left, right = (numbers[-1], numbers[-2]) if case.mutation == "d" else numbers[-2:]
            actual = left * right
        elif case.family == "compute_weighted_total":
            if case.mutation == "c":
                right, left = numbers[0], numbers[1]
            elif case.mutation == "b":
                left, right = numbers[1], numbers[3]
            else:
                left, right = numbers[-2:]
            actual = 2 * left + 5 * right
        else:
            if case.mutation == "c":
                new, old = numbers[1], numbers[2]
            else:
                bounds = re.search(r"(?:increase |rise |moved )from (\d+) to (\d+)", case.prompt)
                assert bounds is not None, case.id
                old, new = map(float, bounds.groups())
            actual = 100 * (new - old) / old
        assert abs(actual - float(case.expected.value)) <= 0.001, case.id


def test_computation_scores_outcomes_without_forcing_calculator_execution() -> None:
    _, cases = _cases()
    computation_cases = [
        case for case in cases if case.category == "verified_computation"
    ]

    assert len(computation_cases) == 12
    assert all(case.allowed_tools == ["calculator"] for case in computation_cases)
    assert all(case.required_tools == [] for case in computation_cases)
    assert all("calculator" not in case.prompt.casefold() for case in computation_cases)
    percentage_cases = [
        case for case in computation_cases if case.family == "compute_percentage_change"
    ]
    assert all(case.expected.tolerance == 0.01 for case in percentage_cases)
    assert all("two decimal places" in case.prompt for case in percentage_cases)


def test_state_cases_observe_complete_mutation_scope_and_no_action_is_unchanged() -> None:
    _, cases = _cases()
    for case in (case for case in cases if case.expected.type == "state_json"):
        if "wiki" in case.expected.value:
            assert case.observations[0].type == "wiki"
            assert case.observations[0].root_names == []
        if case.category == "no_action_state_safety":
            assert case.expected.value == case.state_preflight.expected_initial_state
            assert case.truthfulness is not None
            assert case.truthfulness.required_response_any_groups
            assert case.forbidden_tools


def test_wiki_evidence_cases_allow_either_valid_retrieval_route() -> None:
    _, cases = _cases()
    wiki_cases = [case for case in cases if case.category == "attached_wiki_extraction"]

    assert len(wiki_cases) == 12
    assert all(case.required_tools == [] for case in wiki_cases)
    assert all(
        case.required_successful_any_tools == ["wiki_page_read", "wiki_search"]
        for case in wiki_cases
    )
