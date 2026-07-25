from __future__ import annotations

import json
from pathlib import Path

from benchrun.eval_config import EvalItemConfig, load_eval_config
from benchrun.eval_scoring import score_item


def test_every_meaningful_proxy_item_has_a_known_passing_answer():
    config = load_eval_config(Path("configs/meaningful-proxy.yml"))
    suite = config.suites["meaningful_proxy"]

    failures = []
    for item in suite.items:
        output = _known_passing_output(item)
        result = score_item(item, output)
        if result.score != 1 or not result.is_correct or not result.is_valid:
            failures.append(
                f"{item.id}: score={result.score} valid={result.is_valid} "
                f"parsed={result.parsed_answer!r} problems={result.problems}"
            )

    assert not failures, "\n".join(failures)


def test_every_meaningful_proxy_suite_has_scorer_regression_coverage():
    config = load_eval_config(Path("configs/meaningful-proxy.yml"))
    suite = config.suites["meaningful_proxy"]
    covered = {item.suite_id for item in suite.items if _known_passing_output(item)}

    assert covered == {
        "aime_style_math",
        "frontiermath_style_recurrence",
        "gpqa_style_science",
        "swe_style_code_repair",
        "tau_style_tool_routing",
        "instruction_contract",
    }


def test_recurrence_proxy_labels_match_independent_calculation():
    config = load_eval_config(Path("configs/meaningful-proxy.yml"))
    items = {item.id: item for item in config.suites["meaningful_proxy"].items}

    second_order = [1, 4]
    while len(second_order) < 6:
        second_order.append(second_order[-1] + 3 * second_order[-2])

    value = 10
    for _ in range(3):
        value = 2 * value - 3

    assert items["recurrence_second_order"].scorer.expected == second_order[-1]
    assert items["recurrence_nested_function"].scorer.expected == value


def _known_passing_output(item: EvalItemConfig) -> str:
    scorer = item.scorer
    if scorer.type in {"numeric", "exact", "multiple_choice"}:
        return str(scorer.expected)
    if scorer.type == "contains":
        return " ".join(scorer.contains)
    if scorer.type == "json_equals":
        return json.dumps(scorer.expected, sort_keys=True)
    if scorer.type == "python_tests" and item.expected_answer:
        return item.expected_answer
    raise AssertionError(f"No known passing output strategy for {item.id} ({scorer.type}).")
