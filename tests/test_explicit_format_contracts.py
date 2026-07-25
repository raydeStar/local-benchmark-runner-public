from __future__ import annotations

import pytest

from benchrun.explicit_format_contracts import (
    detect_explicit_format_contracts,
    evaluate_explicit_format_contracts,
)


@pytest.mark.parametrize(
    ("prompt", "kind"),
    [
        ("Make the entire response less than 30 words.", "maximum_words_exclusive"),
        ("Write 600 to 700 words.", "word_range"),
        ("Use exactly 4 bullet points.", "exact_bullets"),
        ("LIST EXACTLY TEN NAMES. Put them into bullet points.", "exact_bullets"),
        ("Write in all capital letters.", "all_uppercase"),
        ("Wrap your entire response with double quotation marks.", "double_quote_wrapper"),
        ("Give it a title wrapped in double angular brackets.", "double_angle_title"),
        ("Use no commas.", "forbid_comma"),
        ("Add a postscript starting with P.P.S.", "require_pps"),
        ("Include at least 6 highlighted sections like *this*.", "minimum_italic_spans"),
        ("Have five sections and mark each with Section X.", "exact_numbered_sections"),
        ("Use less than 13 sentences.", "maximum_sentences_exclusive"),
    ],
)
def test_detects_general_contract_paraphrases(prompt: str, kind: str) -> None:
    assert kind in {contract["kind"] for contract in detect_explicit_format_contracts(prompt)}


@pytest.mark.parametrize(
    "prompt",
    [
        "Explain why clear writing matters.",
        "The article contains five sections.",
        "A title can use angle brackets in HTML.",
        "Discuss commas and sentence structure.",
    ],
)
def test_does_not_infer_contracts_from_descriptive_prose(prompt: str) -> None:
    assert detect_explicit_format_contracts(prompt) == []


def test_evaluates_multiple_mechanical_constraints() -> None:
    prompt = (
        "Use exactly 2 bullet points. Write in all capital letters. "
        "Use no commas. Add a postscript starting with P.P.S."
    )
    contracts = detect_explicit_format_contracts(prompt)
    passed = evaluate_explicit_format_contracts(contracts, "- FIRST\n- SECOND\nP.P.S. DONE")
    failed = evaluate_explicit_format_contracts(contracts, "- First, item\n- Second item")

    assert all(result["passed"] for result in passed)
    assert {result["kind"] for result in failed if not result["passed"]} == {
        "all_uppercase",
        "forbid_comma",
        "require_pps",
    }


def test_word_range_and_wrappers_are_boundary_sensitive() -> None:
    prompt = "Write 3 to 5 words. Wrap your entire response with double quotation marks."
    contracts = detect_explicit_format_contracts(prompt)

    passed = evaluate_explicit_format_contracts(contracts, '"THREE SMALL WORDS"')
    failed = evaluate_explicit_format_contracts(contracts, "two words")

    assert all(result["passed"] for result in passed)
    assert {result["kind"] for result in failed if not result["passed"]} == {
        "word_range",
        "double_quote_wrapper",
    }

