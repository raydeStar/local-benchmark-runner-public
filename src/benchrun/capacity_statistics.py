from __future__ import annotations

import math
import statistics
from collections.abc import Iterable, Mapping, Sequence
from typing import Any


FORBIDDEN_AGGREGATE_KEYS = frozenset(
    {
        "id",
        "item_id",
        "source_id",
        "question",
        "options",
        "answer",
        "answer_index",
        "expected",
        "expected_answer",
        "predicted",
        "predicted_index",
        "predicted_option",
        "prompt",
        "response",
    }
)


def summarize_option_results(rows: Sequence[Mapping[str, Any]]) -> dict[str, Any]:
    """Return answer-aware statistics without returning any item-level data."""

    if not rows:
        raise ValueError("At least one scored row is required")

    strict_count = 0
    ranks: list[int] = []
    margins: list[float] = []
    for row in rows:
        scores = _option_scores(row)
        answer_index = _answer_index(row, len(scores))
        answer_score = scores[answer_index]
        competing_scores = scores[:answer_index] + scores[answer_index + 1 :]
        rank = 1 + sum(score > answer_score for score in scores)
        margin = answer_score - max(competing_scores)
        ranks.append(rank)
        margins.append(margin)
        strict_count += bool(row.get("strict"))

    count = len(rows)
    result = {
        "count": count,
        "strict_count": strict_count,
        "strict_rate": strict_count / count,
        "correct_option_rank": {
            "top_1_count": sum(rank <= 1 for rank in ranks),
            "top_2_count": sum(rank <= 2 for rank in ranks),
            "top_3_count": sum(rank <= 3 for rank in ranks),
            "top_1_rate": sum(rank <= 1 for rank in ranks) / count,
            "top_2_rate": sum(rank <= 2 for rank in ranks) / count,
            "top_3_rate": sum(rank <= 3 for rank in ranks) / count,
            "mean": statistics.fmean(ranks),
            "median": statistics.median(ranks),
        },
        "correct_option_margin": {
            "mean": statistics.fmean(margins),
            "median": statistics.median(margins),
        },
    }
    assert_aggregate_only(result)
    return result


def summarize_paired_binary(
    baseline_rows: Sequence[Mapping[str, Any]],
    candidate_rows: Sequence[Mapping[str, Any]],
) -> dict[str, Any]:
    """Return paired strict counts and an exact two-sided sign-test probability."""

    _assert_paired_rows(baseline_rows, candidate_rows)
    baseline_strict = [bool(row.get("strict")) for row in baseline_rows]
    candidate_strict = [bool(row.get("strict")) for row in candidate_rows]
    wins = sum(
        not baseline and candidate
        for baseline, candidate in zip(baseline_strict, candidate_strict, strict=True)
    )
    losses = sum(
        baseline and not candidate
        for baseline, candidate in zip(baseline_strict, candidate_strict, strict=True)
    )
    unchanged = len(baseline_rows) - wins - losses
    result = {
        "count": len(baseline_rows),
        "baseline_strict": sum(baseline_strict),
        "candidate_strict": sum(candidate_strict),
        "strict_delta": sum(candidate_strict) - sum(baseline_strict),
        "paired_wins": wins,
        "paired_losses": losses,
        "unchanged": unchanged,
        "discordant": wins + losses,
        "exact_two_sided_sign_p": exact_two_sided_sign_probability(wins, losses),
    }
    assert_aggregate_only(result)
    return result


def exact_two_sided_sign_probability(wins: int, losses: int) -> float:
    if wins < 0 or losses < 0:
        raise ValueError("wins and losses cannot be negative")
    trials = wins + losses
    if trials == 0:
        return 1.0
    lower_tail = sum(math.comb(trials, index) for index in range(min(wins, losses) + 1))
    return min(1.0, 2.0 * lower_tail / (2**trials))


def build_aggregate_report(
    arms: Mapping[str, Sequence[Mapping[str, Any]]],
    pairs: Iterable[tuple[str, str]],
) -> dict[str, Any]:
    if not arms:
        raise ValueError("At least one arm is required")
    summaries = {name: summarize_option_results(rows) for name, rows in arms.items()}
    paired: dict[str, Any] = {}
    for baseline_name, candidate_name in pairs:
        if baseline_name not in arms or candidate_name not in arms:
            raise ValueError(f"Unknown paired arm: {baseline_name} -> {candidate_name}")
        paired[f"{candidate_name}_vs_{baseline_name}"] = summarize_paired_binary(
            arms[baseline_name], arms[candidate_name]
        )
    report = {
        "schema_version": 1,
        "scope": "aggregate-only-consumed-development",
        "arms": summaries,
        "paired": paired,
    }
    assert_aggregate_only(report)
    return report


def assert_aggregate_only(value: Any) -> None:
    """Fail if a report contains a key capable of exposing item-level evidence."""

    if isinstance(value, Mapping):
        forbidden = FORBIDDEN_AGGREGATE_KEYS.intersection(str(key).lower() for key in value)
        if forbidden:
            raise ValueError(
                "Aggregate report contains forbidden item-level key(s): "
                + ", ".join(sorted(forbidden))
            )
        for nested in value.values():
            assert_aggregate_only(nested)
    elif isinstance(value, list | tuple):
        for nested in value:
            assert_aggregate_only(nested)


def _option_scores(row: Mapping[str, Any]) -> list[float]:
    values = row.get("option_scores")
    if not isinstance(values, list) or len(values) < 2:
        raise ValueError("Scored row must contain at least two option_scores")
    scores = [float(value) for value in values]
    if not all(math.isfinite(score) for score in scores):
        raise ValueError("option_scores must be finite")
    return scores


def _answer_index(row: Mapping[str, Any], option_count: int) -> int:
    value = row.get("answer_index")
    if not isinstance(value, int) or isinstance(value, bool) or not 0 <= value < option_count:
        raise ValueError("Scored row has an invalid answer_index")
    return value


def _assert_paired_rows(
    baseline_rows: Sequence[Mapping[str, Any]],
    candidate_rows: Sequence[Mapping[str, Any]],
) -> None:
    if not baseline_rows or len(baseline_rows) != len(candidate_rows):
        raise ValueError("Paired rows must be non-empty and have equal length")
    baseline_ids = [str(row.get("id") or "") for row in baseline_rows]
    candidate_ids = [str(row.get("id") or "") for row in candidate_rows]
    if any(not value for value in baseline_ids + candidate_ids):
        raise ValueError("Paired rows must have item identifiers")
    if baseline_ids != candidate_ids:
        raise ValueError("Paired row order differs between arms")
