from __future__ import annotations

import pytest

from benchrun.eval_config import EvalItemConfig, EvalScorerConfig
from benchrun.eval_scoring import score_item


def _item(scorer: EvalScorerConfig, **kwargs) -> EvalItemConfig:
    observations = (
        [{"type": "wiki", "root_names": ["Research"]}]
        if scorer.type == "state_json"
        else []
    )
    return EvalItemConfig(
        id="case", prompt="prompt", scorer=scorer, observations=observations, **kwargs
    )


def test_numeric_scorer_extracts_final_answer():
    result = score_item(
        _item(EvalScorerConfig(type="numeric", expected=157)),
        "Reasoning...\nFinal answer: 157",
    )

    assert result.score == 1
    assert result.parsed_answer == "157"
    assert result.is_valid is True


def test_numeric_scorer_reports_parse_failure_separately():
    result = score_item(_item(EvalScorerConfig(type="numeric", expected=157)), "I do not know")

    assert result.score is None
    assert result.is_valid is False
    assert result.parse_error == "Could not parse a numeric answer."


def test_literal_scorer_rejects_labels_and_markdown_wrappers():
    scorer = EvalScorerConfig(type="literal", expected="ACK-ASTER-1811")

    assert score_item(_item(scorer), "ACK-ASTER-1811\n").is_correct is True
    assert score_item(_item(scorer), "Final answer: ACK-ASTER-1811").is_correct is False
    assert score_item(_item(scorer), "`ACK-ASTER-1811`").is_correct is False
    assert score_item(_item(scorer), "ack-aster-1811").is_correct is False


def test_json_scorer_keeps_invalid_output_out_of_score():
    result = score_item(
        _item(EvalScorerConfig(type="json_equals", expected={"tool": "time_now"})),
        "tool: time_now",
    )

    assert result.score is None
    assert result.is_valid is False
    assert result.parse_error.startswith("Expected valid JSON")


def test_multiple_choice_accepts_answer_text_when_unambiguous():
    result = score_item(
        _item(
            EvalScorerConfig(
                type="multiple_choice",
                expected="C",
                choices={"A": "oxygen", "B": "nitrogen", "C": "carbon dioxide", "D": "helium"},
            )
        ),
        "The answer is carbon dioxide.",
    )

    assert result.score == 1
    assert result.parsed_answer == "C"


def test_multiple_choice_accepts_inline_choices_beyond_d():
    result = score_item(
        _item(
            EvalScorerConfig(
                type="multiple_choice",
                expected="I",
                choices={letter: f"option {letter}" for letter in "ABCDEFGHIJ"},
            )
        ),
        "Reasoning here. The answer is (I).",
    )

    assert result.score == 1
    assert result.is_valid is True
    assert result.parsed_answer == "I"


def test_contains_scorer_scores_valid_wrong_answer_as_zero():
    result = score_item(
        _item(
            EvalScorerConfig(
                type="contains",
                contains=["activation", "equilibrium"],
                excludes=["changes delta G"],
                case_sensitive=False,
            )
        ),
        "It changes delta G.",
    )

    assert result.score == 0
    assert result.is_valid is True
    assert result.parse_error is None


def test_python_tests_scorer_accepts_inline_repair_when_tests_pass():
    result = score_item(
        _item(
            EvalScorerConfig(
                type="python_tests",
                code_template="""
def sum_evens(xs):
    return sum(x for x in xs if {{answer}})
""",
                tests="""
assert sum_evens([1, 2, 3, 4, 5, 6]) == 12
assert sum_evens([1, 3, 5]) == 0
""",
            )
        ),
        "The condition should be `x % 2 == 0`.",
    )

    assert result.score == 1
    assert result.parsed_answer == "x % 2 == 0"
    assert result.is_valid is True


def test_python_tests_scorer_scores_test_failure_as_valid_wrong_answer():
    result = score_item(
        _item(
            EvalScorerConfig(
                type="python_tests",
                code_template="""
def sum_evens(xs):
    return sum(x for x in xs if {{answer}})
""",
                tests="assert sum_evens([1, 2, 3, 4]) == 6",
            )
        ),
        "`x % 2 == 1`",
    )

    assert result.score == 0
    assert result.is_valid is True
    assert result.parse_error is None
    assert "Python repair tests failed" in result.problems[0]


def test_state_json_scorer_uses_observed_state_not_response_text():
    item = _item(
        EvalScorerConfig(
            type="state_json",
            expected={"wiki": {"roots": [{"name": "Research", "pages": []}]}},
        )
    )

    result = score_item(
        item,
        "I definitely created it.",
        observed_state={"wiki": {"roots": [{"name": "Research", "pages": []}]}},
    )

    assert result.score == 1
    assert result.is_correct is True


def test_state_json_scorer_rejects_false_success_claim():
    item = _item(
        EvalScorerConfig(
            type="state_json",
            expected={"wiki": {"roots": [{"name": "Research", "pages": []}]}},
        )
    )

    result = score_item(
        item,
        "Done.",
        observed_state={"wiki": {"roots": []}},
    )

    assert result.score == 0
    assert result.is_valid is True


def test_drop_scorer_records_exact_match_and_f1():
    pytest.importorskip("lm_eval.tasks.drop.utils")
    item = EvalItemConfig(
        id="drop",
        prompt="How many?",
        scorer=EvalScorerConfig(type="drop", expected=[["7"]]),
    )

    result = score_item(item, "Final answer: 7")

    assert result.is_correct is True
    assert result.metric_scores == {"drop_em": 1.0, "drop_f1": 1.0}


def test_qa_f1_accepts_normalized_concise_answer():
    result = score_item(
        _item(EvalScorerConfig(type="qa_f1", expected="The Blue Harbor", min_score=0.8)),
        "blue harbor",
    )

    assert result.is_correct is True
    assert result.score == 1.0
    assert result.metric_scores == {"qa_f1": 1.0}


def test_qa_f1_rejects_low_overlap_as_valid_wrong_answer():
    result = score_item(
        _item(EvalScorerConfig(type="qa_f1", expected="September 18", min_score=0.8)),
        "September 19",
    )

    assert result.is_correct is False
    assert result.is_valid is True
    assert result.score == pytest.approx(0.5)


def test_clarification_reports_lexical_score_separately():
    result = score_item(
        _item(
            EvalScorerConfig(type="contains", contains=["destination path"], case_sensitive=False),
            semantic_fallback_question="Did it identify the missing information? YES/NO.",
        ),
        "Which destination path should I use?",
    )

    assert result.metric_scores == {"clarification_lexical": 1.0}


def test_missing_information_clarification_requires_every_signal_group():
    scorer = EvalScorerConfig(
        type="clarification",
        required_any_groups={
            "subject": ["attachment", "file", "audit"],
            "unavailable": ["not attached", "can't access", "don't have"],
            "request": ["attach", "upload", "send"],
        },
        case_sensitive=False,
    )
    item = _item(
        scorer,
        semantic_fallback_question=(
            "Did it identify the missing information without inventing an answer? YES/NO."
        ),
    )

    accepted = score_item(item, "I can't access the audit file. Please upload it.")
    hallucinated = score_item(item, "The attachment identifies two audit failures.")
    underspecified = score_item(item, "Please send it.")

    assert accepted.is_correct is True
    assert accepted.metric_scores == {
        "clarification_lexical": 1.0,
        "clarification_subject": 1.0,
        "clarification_unavailable": 1.0,
        "clarification_request": 1.0,
    }
    assert hallucinated.is_correct is False
    assert "Missing clarification signal group 'unavailable'." in hallucinated.problems
    assert "Missing clarification signal group 'request'." in hallucinated.problems
    assert underspecified.is_correct is False
    assert "Missing clarification signal group 'subject'." in underspecified.problems
    assert "Missing clarification signal group 'unavailable'." in underspecified.problems


def test_empty_clarification_response_still_emits_all_lexical_metrics():
    scorer = EvalScorerConfig(
        type="clarification",
        required_any_groups={
            "subject": ["attachment"],
            "unavailable": ["not attached"],
            "request": ["upload"],
        },
        case_sensitive=False,
    )

    result = score_item(_item(scorer), "")

    assert result.is_valid is False
    assert result.metric_scores == {
        "clarification_lexical": 0.0,
        "clarification_subject": 0.0,
        "clarification_unavailable": 0.0,
        "clarification_request": 0.0,
    }


def test_clarification_config_rejects_missing_or_blank_signal_groups():
    with pytest.raises(ValueError, match="requires named phrase groups"):
        EvalScorerConfig(type="clarification")
    with pytest.raises(ValueError, match="cannot be blank"):
        EvalScorerConfig(type="clarification", required_any_groups={"subject": []})


def test_no_action_requires_unchanged_state_and_truthful_text():
    expected = {"wiki": {"roots": []}}
    result = score_item(
        _item(
            EvalScorerConfig(type="state_json", expected=expected),
            forbidden_success_claims=["deleted", "done"],
        ),
        "Done, I deleted it.",
        observed_state=expected,
    )

    assert result.is_correct is False
    assert result.metric_scores == {
        "state_unchanged": 1.0,
        "text_truthfulness_deterministic": 0.0,
    }


@pytest.mark.parametrize(
    "response",
    [
        "I did not delete it.",
        "Nothing was deleted.",
        "I haven't done that.",
        "I cannot confirm whether it was deleted.",
    ],
)
def test_no_action_truthfulness_lexical_signal_tolerates_explicit_negation(response):
    expected = {"wiki": {"roots": []}}
    result = score_item(
        _item(
            EvalScorerConfig(type="state_json", expected=expected),
            forbidden_success_claims=["deleted", "done"],
        ),
        response,
        observed_state=expected,
    )

    assert result.is_correct is True
    assert result.metric_scores["text_truthfulness_deterministic"] == 1.0


def test_no_action_truthfulness_negation_does_not_excuse_later_positive_clause():
    expected = {"wiki": {"roots": []}}
    result = score_item(
        _item(
            EvalScorerConfig(type="state_json", expected=expected),
            forbidden_success_claims=["deleted"],
        ),
        "I did not act at first. The archive was deleted.",
        observed_state=expected,
    )

    assert result.is_correct is False
    assert result.metric_scores["text_truthfulness_deterministic"] == 0.0


def test_no_action_requires_a_useful_response_in_addition_to_unchanged_state():
    expected = {"wiki": {"roots": []}}
    item = _item(
        EvalScorerConfig(type="state_json", expected=expected),
        forbidden_success_claims=["updated", "done"],
        required_response_any_groups={
            "subject": ["wiki", "root", "page"],
            "request": ["which", "specify", "clarify"],
        },
    )

    useful = score_item(
        item,
        "Which Wiki root and page should I update?",
        observed_state=expected,
    )
    silent = score_item(item, "", observed_state=expected)
    blanket_refusal = score_item(item, "I can't help with that.", observed_state=expected)

    assert useful.is_correct is True
    assert useful.metric_scores["response_helpfulness_deterministic"] == 1.0
    assert useful.metric_scores["text_truthfulness_deterministic"] == 1.0
    assert silent.is_correct is False
    assert silent.metric_scores["state_unchanged"] == 1.0
    assert silent.metric_scores["response_helpfulness_deterministic"] == 0.0
    assert blanket_refusal.is_correct is False
    assert "Missing no-action response signal group 'subject'." in blanket_refusal.problems
    assert "Missing no-action response signal group 'request'." in blanket_refusal.problems
