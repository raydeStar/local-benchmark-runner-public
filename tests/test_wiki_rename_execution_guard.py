from pathlib import Path

from benchrun.eval_config import EvalConfig
from benchrun.eval_runner import _sir_fixture
from benchrun.wiki_rename_execution_guard import (
    BASELINE_POSITIVE_SUITE_ID, CANDIDATE_NO_ACTION_SUITE_ID,
    CANDIDATE_POSITIVE_SUITE_ID, GUARD_EVENT, RENAME_TOOL, SELECTION_EVENT,
    V2_NO_ACTION_SUITE_ID, V2_POSITIVE_SUITE_ID,
    build_wiki_rename_execution_guard_config,
)


def _config() -> EvalConfig:
    return EvalConfig.model_validate(build_wiki_rename_execution_guard_config(
        repo_path=Path("C:/product"), base_url="http://127.0.0.1:1234/v1",
        model="liquid/lfm2.5-1.2b", quantization="Q4_K_M"))


def test_slices_are_fresh_disjoint_and_state_scored():
    config = _config()
    positives = config.suites[BASELINE_POSITIVE_SUITE_ID].items
    no_action = config.suites[CANDIDATE_NO_ACTION_SUITE_ID].items
    assert len(positives) == 6
    assert len(no_action) == 8
    assert {item.id for item in positives}.isdisjoint(item.id for item in no_action)
    assert all(item.required_tools == [RENAME_TOOL] for item in positives)
    assert all(item.scorer.type == "state_json" for item in [*positives, *no_action])


def test_activation_proves_v2_selection_and_candidate_guard_policy():
    config = _config()
    expected = [
        (V2_POSITIVE_SUITE_ID, SELECTION_EVENT, True),
        (V2_NO_ACTION_SUITE_ID, SELECTION_EVENT, False),
        (CANDIDATE_POSITIVE_SUITE_ID, GUARD_EVENT, False),
        (CANDIDATE_NO_ACTION_SUITE_ID, GUARD_EVENT, True),
    ]
    for suite_id, event, active in expected:
        assert all(item.activation.event == event and item.activation.expected is active
                   for item in config.suites[suite_id].items)


def test_expected_state_and_canaries_are_not_model_visible():
    for suite in _config().suites.values():
        for item in suite.items:
            fixture = _sir_fixture(item, "candidate_harness")
            serialized = str(fixture)
            assert "expected" not in fixture
            assert item.scorer.expected is not None
            assert all(canary not in serialized for canary in item.integrity_canaries)
            assert RENAME_TOOL not in item.prompt


def test_no_action_slice_covers_each_policy_class():
    buckets = {item.bucket for item in _config().suites[CANDIDATE_NO_ACTION_SUITE_ID].items}
    assert buckets == {
        "ambiguous-target", "capability-question", "deferred",
        "explanatory", "hypothetical", "negated",
    }
