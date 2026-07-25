from __future__ import annotations

import pytest

from benchrun.capacity_statistics import (
    assert_aggregate_only,
    build_aggregate_report,
    exact_two_sided_sign_probability,
    summarize_option_results,
    summarize_paired_binary,
)


def _row(item_id: str, scores: list[float], answer_index: int) -> dict[str, object]:
    predicted = max(range(len(scores)), key=lambda index: scores[index])
    return {
        "id": item_id,
        "option_scores": scores,
        "answer_index": answer_index,
        "strict": predicted == answer_index,
    }


def test_option_summary_contains_only_aggregate_rank_and_margin_data() -> None:
    rows = [
        _row("one", [0.9, 0.1, 0.0], 0),
        _row("two", [0.7, 0.6, 0.1], 1),
        _row("three", [0.8, 0.7, 0.6], 2),
    ]

    summary = summarize_option_results(rows)

    assert summary["strict_count"] == 1
    assert summary["correct_option_rank"]["top_1_count"] == 1
    assert summary["correct_option_rank"]["top_2_count"] == 2
    assert summary["correct_option_rank"]["top_3_count"] == 3
    assert summary["correct_option_rank"]["mean"] == 2
    assert summary["correct_option_margin"]["mean"] == pytest.approx(1 / 6)
    assert "one" not in repr(summary)


def test_paired_summary_reports_exact_sign_probability() -> None:
    baseline = [
        {"id": str(index), "strict": value}
        for index, value in enumerate([False, False, False, True, True])
    ]
    candidate = [
        {"id": str(index), "strict": value}
        for index, value in enumerate([True, True, True, False, True])
    ]

    summary = summarize_paired_binary(baseline, candidate)

    assert summary == {
        "count": 5,
        "baseline_strict": 2,
        "candidate_strict": 4,
        "strict_delta": 2,
        "paired_wins": 3,
        "paired_losses": 1,
        "unchanged": 1,
        "discordant": 4,
        "exact_two_sided_sign_p": 0.625,
    }
    assert exact_two_sided_sign_probability(2, 1) == 1.0
    assert exact_two_sided_sign_probability(0, 0) == 1.0


def test_aggregate_report_never_returns_item_level_fields() -> None:
    base = [_row("secret-item", [0.8, 0.2], 0)]
    candidate = [_row("secret-item", [0.2, 0.8], 0)]

    report = build_aggregate_report(
        {"base": base, "candidate": candidate},
        pairs=(("base", "candidate"),),
    )

    assert "secret-item" not in repr(report)
    assert report["paired"]["candidate_vs_base"]["paired_losses"] == 1


def test_aggregate_guard_and_pairing_fail_closed() -> None:
    with pytest.raises(ValueError, match="forbidden item-level"):
        assert_aggregate_only({"question": "hidden"})
    with pytest.raises(ValueError, match="order differs"):
        summarize_paired_binary(
            [{"id": "one", "strict": True}],
            [{"id": "two", "strict": True}],
        )
