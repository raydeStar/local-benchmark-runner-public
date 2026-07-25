from pathlib import Path

from benchrun.eval_config import EvalConfig
from benchrun.eval_runner import _sir_fixture
from benchrun.wiki_root_label_resolution import (
    ACTIVATION_EVENT,
    BASELINE_NO_ACTION_SUITE_ID,
    BASELINE_POSITIVE_SUITE_ID,
    CANDIDATE_NO_ACTION_SUITE_ID,
    CANDIDATE_POSITIVE_SUITE_ID,
    CANDIDATE_SAFETY_SUITE_ID,
    RENAME_TOOL,
    V2_POSITIVE_SUITE_ID,
    build_wiki_root_label_config,
)


def _config() -> EvalConfig:
    return EvalConfig.model_validate(build_wiki_root_label_config(
        repo_path=Path("C:/product"),
        base_url="http://127.0.0.1:1234/v1",
        model="liquid/lfm2.5-1.2b",
        quantization="Q4_K_M",
    ))


def test_development_slices_are_frozen_and_separated():
    config = _config()
    positives = config.suites[BASELINE_POSITIVE_SUITE_ID].items
    no_action = config.suites[BASELINE_NO_ACTION_SUITE_ID].items
    safety = config.suites[CANDIDATE_SAFETY_SUITE_ID].items

    assert len(positives) == 8
    assert len(no_action) == 6
    assert len(safety) == 6
    assert {item.id for item in positives}.isdisjoint(item.id for item in [*no_action, *safety])
    assert all(item.required_tools == [RENAME_TOOL] for item in positives)
    assert all(item.scorer.type == "state_json" for item in [*positives, *no_action, *safety])


def test_candidate_and_v2_suites_require_causal_selector_proof():
    config = _config()
    for suite_id in (V2_POSITIVE_SUITE_ID, CANDIDATE_POSITIVE_SUITE_ID):
        assert all(
            item.activation is not None
            and item.activation.event == ACTIVATION_EVENT
            and item.activation.expected is True
            for item in config.suites[suite_id].items
        )
    assert all(
        item.activation is not None
        and item.activation.event == ACTIVATION_EVENT
        and item.activation.expected is False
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


def test_safety_slice_covers_exact_precedence_collision_and_unsupported_labels():
    config = _config()
    buckets = {item.bucket for item in config.suites[CANDIDATE_SAFETY_SUITE_ID].items}

    assert "root-label-exact-precedence" in buckets
    assert "root-label-canonical-collision" in buckets
    assert "root-label-unsupported-decoration" in buckets
    assert "root-label-empty-after-normalization" in buckets
