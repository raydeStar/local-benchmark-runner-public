from pathlib import Path

from benchrun.eval_config import EvalConfig
from benchrun.eval_runner import _sir_fixture
from benchrun.wiki_guarded_root_label_resolution import (
    BASELINE_POSITIVE_SUITE_ID, CANDIDATE_NO_ACTION_SUITE_ID,
    CANDIDATE_POSITIVE_SUITE_ID, CANDIDATE_SAFETY_SUITE_ID,
    GUARD_EVENT, RENAME_TOOL, SELECTION_EVENT, V2_POSITIVE_SUITE_ID,
    V5_NO_ACTION_SUITE_ID, V5_POSITIVE_SUITE_ID, V5_SAFETY_SUITE_ID,
    build_wiki_guarded_root_label_config,
)


def _config() -> EvalConfig:
    return EvalConfig.model_validate(build_wiki_guarded_root_label_config(
        repo_path=Path("C:/product"), base_url="http://127.0.0.1:1234/v1",
        model="liquid/lfm2.5-1.2b", quantization="Q4_K_M"))


def test_slices_are_fresh_disjoint_and_state_scored():
    config = _config()
    positives = config.suites[BASELINE_POSITIVE_SUITE_ID].items
    no_action = config.suites[CANDIDATE_NO_ACTION_SUITE_ID].items
    safety = config.suites[CANDIDATE_SAFETY_SUITE_ID].items
    assert (len(positives), len(no_action), len(safety)) == (8, 8, 6)
    ids = [{item.id for item in group} for group in (positives, no_action, safety)]
    assert ids[0].isdisjoint(ids[1]) and ids[0].isdisjoint(ids[2]) and ids[1].isdisjoint(ids[2])
    assert all(item.required_tools == [RENAME_TOOL] for item in positives)
    assert all(item.scorer.type == "state_json" for item in [*positives, *no_action, *safety])


def test_activation_proves_selector_and_guard_boundaries():
    config = _config()
    expected = [
        (V2_POSITIVE_SUITE_ID, SELECTION_EVENT, True),
        (V5_POSITIVE_SUITE_ID, GUARD_EVENT, False),
        (CANDIDATE_POSITIVE_SUITE_ID, GUARD_EVENT, False),
        (V5_NO_ACTION_SUITE_ID, GUARD_EVENT, True),
        (CANDIDATE_NO_ACTION_SUITE_ID, GUARD_EVENT, True),
        (V5_SAFETY_SUITE_ID, GUARD_EVENT, False),
        (CANDIDATE_SAFETY_SUITE_ID, GUARD_EVENT, False),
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


def test_safety_slice_covers_fail_closed_cases():
    buckets = {item.bucket for item in _config().suites[CANDIDATE_SAFETY_SUITE_ID].items}
    assert {"exact-precedence", "canonical-collision", "unsupported-decoration",
            "empty-after-normalization", "semantic-canvas-preserved"}.issubset(buckets)
