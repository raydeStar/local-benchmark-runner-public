from __future__ import annotations

from benchrun.capability_route_oracle import capability_route
from benchrun.eval_config import EvalItemConfig


def _item(**updates) -> EvalItemConfig:
    data = {
        "id": "case",
        "prompt": "Public task text.",
        "scorer": {"type": "exact", "expected": "secret"},
    }
    data.update(updates)
    return EvalItemConfig.model_validate(data)


def test_capability_route_uses_only_declared_required_capabilities() -> None:
    assert capability_route(_item()) == "raw"
    assert capability_route(_item(required_tools=["file_read"])) == "harness_full"
    assert (
        capability_route(_item(required_successful_any_tools=["wiki_search"]))
        == "harness_full"
    )


def test_capability_route_is_invariant_to_prompt_scorer_and_expected_output() -> None:
    first = _item(prompt="One", scorer={"type": "exact", "expected": "alpha"})
    second = _item(prompt="Completely different", scorer={"type": "numeric", "expected": 42})

    assert capability_route(first) == capability_route(second) == "raw"
