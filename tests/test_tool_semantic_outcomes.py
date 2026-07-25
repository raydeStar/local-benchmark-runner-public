from pathlib import Path

from benchrun.eval_config import EvalConfig
from benchrun.eval_runner import _sir_fixture
from benchrun.tool_semantic_outcomes import (
    FULL_SUITE_ID, FULL_TOOLS, ORACLE_SUITE_ID,
    build_tool_semantic_outcome_config,
)


def _config() -> EvalConfig:
    return EvalConfig.model_validate(build_tool_semantic_outcome_config(
        repo_path=Path("C:/product"), base_url="http://127.0.0.1:1234/v1",
        model="liquid/lfm2.5-1.2b", quantization="Q4_K_M"))


def test_slices_are_paired_frozen_and_category_balanced():
    config = _config()
    full = config.suites[FULL_SUITE_ID].items
    oracle = config.suites[ORACLE_SUITE_ID].items
    assert len(full) == len(oracle) == 16
    assert [item.id for item in full] == [item.id for item in oracle]
    assert [item.prompt for item in full] == [item.prompt for item in oracle]
    buckets = {item.bucket for item in full}
    assert {"multiple-tool-selection", "argument-binding", "irrelevance-detection",
            "missing-parameter", "multiple-tool-selection-state",
            "argument-binding-state"}.issubset(buckets)


def test_oracle_changes_only_tool_exposure():
    config = _config()
    full = config.suites[FULL_SUITE_ID].items
    oracle = config.suites[ORACLE_SUITE_ID].items
    for normal, pruned in zip(full, oracle, strict=True):
        assert normal.allowed_tools == FULL_TOOLS
        assert pruned.allowed_tools == pruned.required_tools
        assert normal.required_tools == pruned.required_tools
        assert normal.scorer == pruned.scorer
        assert normal.state_setup == pruned.state_setup
        assert normal.observations == pruned.observations


def test_no_tool_cases_forbid_the_full_menu_and_oracle_exposes_none():
    config = _config()
    full = config.suites[FULL_SUITE_ID].items
    oracle = config.suites[ORACLE_SUITE_ID].items
    no_tool_ids = {item.id for item in full if not item.required_tools}
    assert len(no_tool_ids) == 6
    assert all(item.forbidden_tools == FULL_TOOLS for item in full if item.id in no_tool_ids)
    assert all(not item.allowed_tools for item in oracle if item.id in no_tool_ids)


def test_expected_state_and_canaries_are_not_model_visible():
    for suite in _config().suites.values():
        for item in suite.items:
            fixture = _sir_fixture(item, "harness_full")
            model_visible_before_tools = str({
                "user_message": fixture["user_message"],
                "wiki_context": fixture["wiki_context"],
                "expectations": fixture["expectations"],
            })
            assert "expected" not in fixture
            assert item.scorer.expected is not None
            assert all(
                canary not in model_visible_before_tools
                for canary in item.integrity_canaries
            )


def test_state_tasks_have_independent_observations():
    full = _config().suites[FULL_SUITE_ID].items
    state_items = [item for item in full if item.scorer.type == "state_json"]
    assert len(state_items) == 3
    assert all(item.observations for item in state_items)
