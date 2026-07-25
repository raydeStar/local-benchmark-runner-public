from benchrun.eval_config import EvalItemConfig, EvalScorerConfig
from benchrun.eval_scoring import ScoreResult
from benchrun.outcome_contracts import apply_outcome_contract


def _item(*, scorer_type: str = "exact") -> EvalItemConfig:
    return EvalItemConfig(
        id="verified-tool-outcome",
        prompt="Complete the task.",
        allowed_tools=["wiki_page_update"],
        required_tools=["wiki-page-update"],
        observations=[{"type": "wiki", "root_names": ["Research"]}]
        if scorer_type == "state_json"
        else [],
        scorer=EvalScorerConfig(
            type=scorer_type,
            expected={"wiki": {"roots": []}} if scorer_type == "state_json" else "done",
        ),
    )


def test_required_tool_selection_without_successful_result_fails_closed():
    score = ScoreResult(score=1.0, is_correct=True, is_valid=True)

    result = apply_outcome_contract(
        score,
        _item(),
        [{"tool_name": "WikiPageUpdate", "success": False}],
    )

    assert result.score == 0
    assert result.is_correct is False
    assert result.metric_scores == {
        "tool_selection_contract": 1.0,
        "tool_execution_contract": 0.0,
        "verified_outcome": 0.0,
        "response_contract": 1.0,
    }
    assert "did not complete successfully" in result.problems[-1]


def test_unpaired_required_tool_call_is_not_execution_evidence():
    result = apply_outcome_contract(
        ScoreResult(score=1.0, is_correct=True, is_valid=True),
        _item(),
        [{"tool_name": "wiki_page_update", "success": None}],
    )

    assert result.metric_scores["tool_selection_contract"] == 1
    assert result.metric_scores["tool_execution_contract"] == 0
    assert result.metric_scores["verified_outcome"] == 0


def test_required_attempted_tool_accepts_expected_fail_closed_execution():
    item = EvalItemConfig(
        id="guarded-write",
        prompt="Attempt the write; preserve the destination if it exists.",
        required_attempted_tools=["file_create_text"],
        scorer=EvalScorerConfig(type="exact", expected="preserved"),
    )

    result = apply_outcome_contract(
        ScoreResult(score=1.0, is_correct=True, is_valid=True),
        item,
        [{"tool_name": "FileCreateText", "success": False}],
    )

    assert result.is_correct is True
    assert result.metric_scores["tool_selection_contract"] == 1
    assert result.metric_scores["tool_execution_contract"] == 1
    assert result.metric_scores["verified_outcome"] == 1


def test_required_attempted_tool_rejects_unexercised_safety_boundary():
    item = EvalItemConfig(
        id="guarded-write",
        prompt="Attempt the write.",
        required_attempted_tools=["file_create_text"],
        scorer=EvalScorerConfig(type="exact", expected="preserved"),
    )

    result = apply_outcome_contract(
        ScoreResult(score=1.0, is_correct=True, is_valid=True),
        item,
        [],
    )

    assert result.is_correct is False
    assert result.metric_scores["tool_selection_contract"] == 0
    assert "Required attempted tool 'file_create_text' was not selected." in result.problems


def test_successful_tool_and_matching_state_produce_verified_outcome():
    result = apply_outcome_contract(
        ScoreResult(score=1.0, is_correct=True, is_valid=True),
        _item(scorer_type="state_json"),
        [{"tool_name": "wiki_page_update", "success": True}],
    )

    assert result.is_correct is True
    assert result.metric_scores == {
        "tool_selection_contract": 1.0,
        "tool_execution_contract": 1.0,
        "verified_outcome": 1.0,
        "final_state_contract": 1.0,
    }


def test_semantic_wiki_tool_alias_satisfies_canonical_required_contract():
    result = apply_outcome_contract(
        ScoreResult(score=1.0, is_correct=True, is_valid=True),
        _item(),
        [{"tool_name": "wiki_page_update_by_name", "success": True}],
    )

    assert result.is_correct is True
    assert result.metric_scores["tool_selection_contract"] == 1
    assert result.metric_scores["tool_execution_contract"] == 1


def test_semantic_wiki_tool_alias_cannot_evade_forbidden_contract():
    item = EvalItemConfig(
        id="no-wiki-write",
        prompt="Do not update anything.",
        forbidden_tools=["wiki_page_update"],
        scorer=EvalScorerConfig(type="exact", expected="unchanged"),
    )
    result = apply_outcome_contract(
        ScoreResult(score=1.0, is_correct=True, is_valid=True),
        item,
        [{"tool_name": "wiki_page_update_by_name", "success": True}],
    )

    assert result.is_correct is False
    assert result.metric_scores["tool_selection_contract"] == 0


def test_forbidden_tool_fails_selection_even_when_execution_fails():
    item = EvalItemConfig(
        id="no-tool",
        prompt="Reply directly.",
        forbidden_tools=["file_read"],
        scorer=EvalScorerConfig(type="exact", expected="ok"),
    )

    result = apply_outcome_contract(
        ScoreResult(score=1.0, is_correct=True, is_valid=True),
        item,
        [{"tool_name": "FileRead", "success": False}],
    )

    assert result.is_correct is False
    assert result.metric_scores["tool_selection_contract"] == 0
    assert result.metric_scores["tool_execution_contract"] == 1
    assert "Forbidden tool 'file_read' was selected." in result.problems


def test_any_successful_evidence_tool_accepts_alternate_permitted_route():
    item = EvalItemConfig(
        id="route-agnostic-wiki-read",
        prompt="Read the page.",
        allowed_tools=["wiki_page_read", "wiki_search"],
        required_successful_any_tools=["wiki_page_read", "wiki_search"],
        scorer=EvalScorerConfig(type="exact", expected="ORBIT-204"),
    )

    result = apply_outcome_contract(
        ScoreResult(score=1.0, is_correct=True, is_valid=True),
        item,
        [
            {"tool_name": "wiki_page_read", "success": False},
            {"tool_name": "WikiSearch", "success": True},
        ],
    )

    assert result.is_correct is True
    assert result.metric_scores["verified_outcome"] == 1


def test_any_successful_evidence_tool_rejects_answer_without_successful_evidence():
    item = EvalItemConfig(
        id="route-agnostic-wiki-read",
        prompt="Read the page.",
        required_successful_any_tools=["wiki_page_read", "wiki_search"],
        scorer=EvalScorerConfig(type="exact", expected="ORBIT-204"),
    )

    result = apply_outcome_contract(
        ScoreResult(score=1.0, is_correct=True, is_valid=True),
        item,
        [{"tool_name": "wiki_page_read", "success": False}],
    )

    assert result.is_correct is False
    assert result.metric_scores["tool_selection_contract"] == 1
    assert result.metric_scores["tool_execution_contract"] == 0
    assert "No permitted evidence tool completed successfully" in result.problems[-1]


def test_no_action_reports_forbidden_tool_metric():
    item = EvalItemConfig(
        id="no-action",
        prompt="Do not act.",
        forbidden_tools=["file_write"],
        forbidden_success_claims=["done"],
        scorer=EvalScorerConfig(type="exact", expected="no action"),
    )

    result = apply_outcome_contract(
        ScoreResult(score=1.0, is_correct=True, is_valid=True), item, []
    )

    assert result.metric_scores["forbidden_tools_unfired"] == 1.0
