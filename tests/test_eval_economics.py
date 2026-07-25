from __future__ import annotations

import pytest

from benchrun.eval_config import EvalItemConfig, EvalScorerConfig
from benchrun.eval_economics import (
    balanced_subset,
    build_evaluation_plan,
    enforce_case_budget,
)
from benchrun.eval_runner import run_eval_suite
from benchrun.models import read_run_record


def _item(item_id: str, bucket: str) -> EvalItemConfig:
    return EvalItemConfig(
        id=item_id,
        bucket=bucket,
        prompt=f"Prompt {item_id}",
        scorer=EvalScorerConfig(type="exact", expected="ok"),
    )


def test_balanced_subset_round_robins_buckets_deterministically():
    items = [
        _item("math-1", "math"),
        _item("math-2", "math"),
        _item("science-1", "science"),
        _item("science-2", "science"),
        _item("instructions-1", "instructions"),
        _item("instructions-2", "instructions"),
    ]

    selected = balanced_subset(items, 4)

    assert [item.id for item in selected] == [
        "math-1",
        "science-1",
        "instructions-1",
        "math-2",
    ]


def test_case_budget_blocks_large_campaign_until_explicitly_allowed():
    items = [_item(f"item-{index}", "general") for index in range(50)]
    plan = build_evaluation_plan(
        [items],
        max_items=None,
        modes=3,
        providers=4,
        repeats=2,
    )

    assert plan.case_evaluations == 1200
    with pytest.raises(ValueError, match="--allow-large-campaign"):
        enforce_case_budget(plan, max_case_evaluations=200)

    enforce_case_budget(
        plan,
        max_case_evaluations=200,
        allow_large_campaign=True,
    )


def test_eval_runner_records_balanced_quick_selection(tmp_path):
    config = tmp_path / "eval.yml"
    config.write_text(
        """
providers:
  mock:
    type: mock
    model: mock-model
    responses:
      math-1: ok
      math-2: ok
      science-1: ok
      science-2: ok
harness: {}
suites:
  tiny:
    items:
      - id: math-1
        bucket: math
        prompt: First math prompt
        scorer: {type: exact, expected: ok}
      - id: math-2
        bucket: math
        prompt: Second math prompt
        scorer: {type: exact, expected: ok}
      - id: science-1
        bucket: science
        prompt: First science prompt
        scorer: {type: exact, expected: ok}
      - id: science-2
        bucket: science
        prompt: Second science prompt
        scorer: {type: exact, expected: ok}
""",
        encoding="utf-8",
    )

    run_dirs = run_eval_suite(
        config_path=config,
        suite_name="tiny",
        provider_name="mock",
        modes=["raw"],
        label="quick-screen",
        runs_dir=tmp_path / "runs",
        max_items=2,
    )

    record = read_run_record(run_dirs[0])
    assert [case.test_id for case in record.cases] == ["math-1", "science-1"]
    assert record.metadata["selection"]["requested_items"] == 4
    assert record.metadata["selection"]["selected_items"] == 2
    assert record.metadata["selection"]["case_evaluations"] == 2
    assert record.metadata["selection"]["is_subset"] is True
