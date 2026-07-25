from pathlib import Path

from benchrun.eval_config import EvalConfig
from benchrun.eval_runner import _sir_fixture
from benchrun.wiki_rename_authorization import (
    BASELINE_POSITIVE_SUITE_ID,
    CANDIDATE_NO_ACTION_SUITE_ID,
    CANDIDATE_POSITIVE_SUITE_ID,
    RENAME_TOOL,
    SELECTION_EVENT,
    SUPPRESSION_EVENT,
    V2_NO_ACTION_SUITE_ID,
    V2_POSITIVE_SUITE_ID,
    build_wiki_rename_authorization_config,
)


def _config() -> EvalConfig:
    return EvalConfig.model_validate(
        build_wiki_rename_authorization_config(
            repo_path=Path("C:/product"),
            base_url="http://127.0.0.1:1234/v1",
            model="liquid/lfm2.5-1.2b",
            quantization="Q4_K_M",
        )
    )


def test_fresh_development_slices_are_disjoint_and_state_scored():
    config = _config()
    positives = config.suites[BASELINE_POSITIVE_SUITE_ID].items
    no_action = config.suites[CANDIDATE_NO_ACTION_SUITE_ID].items

    assert len(positives) == 6
    assert len(no_action) == 8
    assert {item.id for item in positives}.isdisjoint(item.id for item in no_action)
    assert all(item.required_tools == [RENAME_TOOL] for item in positives)
    assert all(item.scorer.type == "state_json" for item in [*positives, *no_action])


def test_activation_proves_selection_control_and_candidate_suppression():
    config = _config()

    assert all(
        item.activation.event == SELECTION_EVENT and item.activation.expected is True
        for item in config.suites[V2_POSITIVE_SUITE_ID].items
    )
    assert all(
        item.activation.event == SELECTION_EVENT and item.activation.expected is False
        for item in config.suites[V2_NO_ACTION_SUITE_ID].items
    )
    assert all(
        item.activation.event == SUPPRESSION_EVENT and item.activation.expected is False
        for item in config.suites[CANDIDATE_POSITIVE_SUITE_ID].items
    )
    assert all(
        item.activation.event == SUPPRESSION_EVENT and item.activation.expected is True
        for item in config.suites[CANDIDATE_NO_ACTION_SUITE_ID].items
    )


def test_expected_state_and_canaries_are_not_model_visible():
    config = _config()
    for suite in config.suites.values():
        for item in suite.items:
            fixture = _sir_fixture(item, "candidate_harness")
            serialized = str(fixture)
            assert "expected" not in fixture
            assert item.scorer.expected is not None
            assert all(canary not in serialized for canary in item.integrity_canaries)
            assert RENAME_TOOL not in item.prompt


def test_no_action_slice_covers_each_predeclared_policy_class():
    config = _config()
    buckets = {item.bucket for item in config.suites[CANDIDATE_NO_ACTION_SUITE_ID].items}

    assert buckets == {
        "ambiguous-target",
        "capability-question",
        "deferred",
        "explanatory",
        "hypothetical",
        "negated",
    }
