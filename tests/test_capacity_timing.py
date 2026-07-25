from __future__ import annotations

from benchrun.capacity_timing import estimate_phase_b_invocations


def test_phase_b_dry_timing_sentinel_keeps_each_invocation_below_ten_minutes() -> None:
    estimate = estimate_phase_b_invocations()

    assert estimate["model_calls"] == 0
    assert estimate["hot_benchmark_calls"] == 0
    assert estimate["planned_counts"]["training_steps"] == 1024
    assert estimate["planned_counts"]["scoring_forwards"] == 444
    assert estimate["passes"] is True
    assert all(row["estimated_seconds"] < 600 for row in estimate["invocations"])


def test_phase_b_dry_timing_sentinel_fails_when_budget_is_too_small() -> None:
    estimate = estimate_phase_b_invocations(maximum_seconds=100)

    assert estimate["passes"] is False
    assert all(row["passes"] is False for row in estimate["invocations"])
