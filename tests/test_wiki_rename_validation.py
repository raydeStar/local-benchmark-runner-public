from pathlib import Path

from benchrun.eval_config import EvalConfig
from benchrun.eval_runner import _sir_fixture
from benchrun.wiki_rename_validation import (
    ACTIVATION_EVENT,
    CANDIDATE_NEGATIVE_SUITE_ID,
    CANDIDATE_VALIDATION_SUITE_ID,
    NEGATIVE_SUITE_ID,
    RENAME_TOOL,
    VALIDATION_SUITE_ID,
    build_wiki_rename_validation_config,
)


def _config() -> EvalConfig:
    return EvalConfig.model_validate(build_wiki_rename_validation_config(
        repo_path=Path("C:/product"),
        base_url="http://127.0.0.1:1234/v1",
        model="liquid/lfm2.5-1.2b",
        quantization="Q4_K_M",
    ))


def test_validation_and_negative_slices_are_frozen_and_disjoint():
    config = _config()
    validation = config.suites[VALIDATION_SUITE_ID].items
    negatives = config.suites[NEGATIVE_SUITE_ID].items

    assert len(validation) == 12
    assert len(negatives) == 8
    assert {item.id for item in validation}.isdisjoint(item.id for item in negatives)
    assert all(item.required_tools == [RENAME_TOOL] for item in validation)
    assert all(not item.required_tools for item in negatives)
    assert all(item.scorer.type == "state_json" for item in [*validation, *negatives])


def test_candidate_suites_require_active_and_inactive_causal_proof():
    config = _config()
    positives = config.suites[CANDIDATE_VALIDATION_SUITE_ID].items
    negatives = config.suites[CANDIDATE_NEGATIVE_SUITE_ID].items

    assert all(item.activation is not None for item in [*positives, *negatives])
    assert all(item.activation.event == ACTIVATION_EVENT for item in [*positives, *negatives])
    assert all(item.activation.expected is True for item in positives)
    assert all(item.activation.expected is False for item in negatives)


def test_expected_state_and_integrity_canaries_are_not_model_visible():
    config = _config()
    for suite in config.suites.values():
        for item in suite.items:
            fixture = _sir_fixture(item, "candidate_harness")
            serialized = str(fixture)
            assert "expected" not in fixture
            assert item.scorer.expected is not None
            assert all(canary not in serialized for canary in item.integrity_canaries)
            assert RENAME_TOOL not in item.prompt


def test_unscoped_negative_includes_a_competing_move_contract():
    config = _config()
    item = next(item for item in config.suites[NEGATIVE_SUITE_ID].items if item.id == "rename_neg_unscoped")

    assert item.allowed_tools == [RENAME_TOOL, "wiki_page_move"]

