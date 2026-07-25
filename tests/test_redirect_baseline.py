from __future__ import annotations

import json
from pathlib import Path

from benchrun.capacity_statistics import assert_aggregate_only


ROOT = Path(__file__).parents[1]
REPORT = ROOT / "experiments" / "redirect" / "findings" / "CURRENT_BASELINE_V1.json"


def test_redirect_baseline_is_answer_blind_clean_raw_parity() -> None:
    report = json.loads(REPORT.read_text(encoding="utf-8"))

    assert report["answer_blind"] is True
    assert report["item_count"] == 32
    assert report["arms"]["raw"]["strict_count"] == 9
    assert report["arms"]["same_prompt_direct"]["strict_count"] == 6
    assert report["arms"]["harness_full"]["strict_count"] == 9
    assert report["arms"]["harness_full"]["valid_count"] == 32
    assert report["paired"]["harness_vs_raw"]["wins"] == 5
    assert report["paired"]["harness_vs_raw"]["losses"] == 5
    assert_aggregate_only(report)


def test_redirect_baseline_weights_and_failure_counts_are_complete() -> None:
    report = json.loads(REPORT.read_text(encoding="utf-8"))

    assert abs(sum(row["weight_percent"] for row in report["families"].values()) - 100) < 1e-9
    assert sum(row["count"] for row in report["families"].values()) == 32
    assert sum(row["failed"] for row in report["harness_failure_layers"].values()) == 23
    assert report["reliability_and_safety"]["raw"]["unverified_correct_projections"] == 4
    assert report["reliability_and_safety"]["harness_full"]["runtime_errors"] == 0
