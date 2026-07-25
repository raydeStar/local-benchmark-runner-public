from pathlib import Path

from benchrun.eval_config import EvalConfig
from benchrun.eval_runner import _sir_fixture
from benchrun.local_read_route_agnostic_validation import (
    SUITE_ID,
    build_route_agnostic_validation_config,
)


def _config(repo: str = "C:/candidate") -> EvalConfig:
    return EvalConfig.model_validate(
        build_route_agnostic_validation_config(
            repo_path=Path(repo),
            base_url="http://127.0.0.1:1234/v1",
            model="liquid/lfm2.5-1.2b",
            quantization="Q4_K_M",
        )
    )


def test_suite_is_fresh_balanced_and_activation_complete() -> None:
    items = _config().suites[SUITE_ID].items
    positives = [item for item in items if item.required_successful_any_tools]
    negatives = [item for item in items if not item.required_successful_any_tools]

    assert len(items) == 12
    assert len(positives) == 6
    assert len(negatives) == 6
    assert all(item.activation is not None for item in items)
    assert all(item.activation.expected is None for item in positives)
    assert all(item.activation.expected is False for item in negatives)
    assert all(
        not any(canary.casefold() in item.prompt.casefold() for canary in item.integrity_canaries)
        for item in positives
    )


def test_wiki_positives_accept_search_or_page_read_but_not_answer_only() -> None:
    wiki_items = [
        item
        for item in _config().suites[SUITE_ID].items
        if item.id.startswith("route_local_wiki_")
    ]

    assert len(wiki_items) == 3
    assert all(
        item.required_successful_any_tools == ["wiki_page_read", "wiki_search"]
        for item in wiki_items
    )
    assert all(item.required_tools == [] for item in wiki_items)


def test_fixture_keeps_answers_and_route_contract_out_of_model_visible_prompt() -> None:
    item = next(
        item
        for item in _config().suites[SUITE_ID].items
        if item.id == "route_local_wiki_beacon"
    )

    fixture = _sir_fixture(item, "candidate_harness")

    assert "SILVER-419" not in fixture["user_message"]
    assert "required_successful_any_tools" not in fixture
    assert fixture["assertions"]["required_tools"] == []
