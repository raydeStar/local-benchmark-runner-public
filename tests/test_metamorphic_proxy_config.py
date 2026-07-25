from __future__ import annotations

import importlib.util
import json
from collections import Counter
from pathlib import Path
from typing import Any

from benchrun.eval_config import EvalItemConfig, EvalConfig
from benchrun.eval_scoring import score_item


GENERATOR = Path("scripts/generate_metamorphic_proxy_config.py")
SEED = 20260624


def test_metamorphic_proxy_suite_has_expected_shape():
    config = _build_config(SEED)
    suite = config.suites[f"meaningful_proxy_metamorphic_seed{SEED}"]
    suite_counts = Counter(item.suite_id for item in suite.items)

    assert len(suite.items) == 62
    assert len({item.id for item in suite.items}) == len(suite.items)
    assert suite_counts == {
        "aime_style_math": 20,
        "gpqa_style_science": 12,
        "swe_style_code_repair": 12,
        "tau_style_tool_routing": 10,
        "instruction_contract": 8,
    }
    assert all(item.data_kind == "proxy" for item in suite.items)


def test_metamorphic_proxy_generation_is_seeded_and_changes_by_seed():
    first = _raw_config(SEED)
    second = _raw_config(SEED)
    different = _raw_config(SEED + 1)

    assert first == second
    assert first != different


def test_metamorphic_proxy_known_answers_score_cleanly():
    config = _build_config(SEED)
    suite = config.suites[f"meaningful_proxy_metamorphic_seed{SEED}"]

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


def _module():
    spec = importlib.util.spec_from_file_location("generate_metamorphic_proxy_config", GENERATOR)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _raw_config(seed: int) -> dict[str, Any]:
    return _module().build_config(seed)


def _build_config(seed: int) -> EvalConfig:
    return EvalConfig.model_validate(_raw_config(seed))


def _known_passing_output(item: EvalItemConfig) -> str:
    scorer = item.scorer
    if scorer.type in {"numeric", "exact", "multiple_choice"}:
        return str(scorer.expected)
    if scorer.type == "contains":
        return " ".join([*scorer.contains, "clear"])
    if scorer.type == "json_equals":
        return json.dumps(scorer.expected, sort_keys=True)
    if scorer.type == "python_tests" and item.expected_answer:
        return item.expected_answer
    raise AssertionError(f"No known passing output strategy for {item.id} ({scorer.type}).")
