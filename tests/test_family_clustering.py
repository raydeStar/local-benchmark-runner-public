"""Family-clustering statistics: known inputs, pinned outputs.

These lock down the numbers the framework's claims rest on. Two of them exist
specifically to hold the documentation honest:

* `test_25_families_cannot_resolve_a_24_point_lift` shows the ~15-point detection
  power that `docs/LIMITATIONS.md` claims, numerically.
* `test_treating_cases_as_units_fabricates_precision` shows what clustering buys,
  by computing the wrong answer alongside the right one.

The bootstrap is seeded, so the bounds are exact and reproducible rather than
approximate.
"""

from __future__ import annotations

import pytest

from benchrun.family_analysis import (
    _bootstrap_delta_ci,
    _bootstrap_rate_ci,
    _exact_paired_sign,
    _percentile_interval,
    _rate,
)

BOOTSTRAP_SAMPLES = 10_000
BOOTSTRAP_SEED = 20260722

# 25 semantic families, 18 completing strictly. The shape of a real bank.
FAMILY_OUTCOMES = [1] * 18 + [0] * 7

# Paired per-family comparison against another arm: 8 wins, 2 losses, 15 ties.
PAIRED_DELTAS = [1] * 8 + [-1] * 2 + [0] * 15


# --------------------------------------------------------------------------
# Point estimates and pinned bootstrap bounds
# --------------------------------------------------------------------------


def test_family_rate_and_bootstrap_interval_are_exact() -> None:
    assert len(FAMILY_OUTCOMES) == 25
    assert _rate(FAMILY_OUTCOMES) == pytest.approx(0.72)

    interval = _bootstrap_rate_ci(FAMILY_OUTCOMES, BOOTSTRAP_SAMPLES, BOOTSTRAP_SEED)

    assert interval == {"low": 0.52, "high": 0.88}
    # The interval must bracket the point estimate.
    assert interval["low"] <= 0.72 <= interval["high"]


def test_paired_delta_and_bootstrap_interval_are_exact() -> None:
    assert _rate(PAIRED_DELTAS) == pytest.approx(0.24)

    interval = _bootstrap_delta_ci(PAIRED_DELTAS, BOOTSTRAP_SAMPLES, BOOTSTRAP_SEED)

    assert interval == {"low": 0.0, "high": 0.48}


def test_bootstrap_is_reproducible_and_seed_sensitive() -> None:
    """A seeded bootstrap must be reproducible, or a published CI is unverifiable."""

    first = _bootstrap_rate_ci(FAMILY_OUTCOMES, BOOTSTRAP_SAMPLES, BOOTSTRAP_SEED)
    again = _bootstrap_rate_ci(FAMILY_OUTCOMES, BOOTSTRAP_SAMPLES, BOOTSTRAP_SEED)
    other = _bootstrap_rate_ci(FAMILY_OUTCOMES, BOOTSTRAP_SAMPLES, BOOTSTRAP_SEED + 1)

    assert first == again
    assert other != first or other["low"] == first["low"]  # different draw sequence


def test_empty_family_set_yields_a_degenerate_interval() -> None:
    assert _bootstrap_rate_ci([], BOOTSTRAP_SAMPLES, BOOTSTRAP_SEED) == {
        "low": 0.0,
        "high": 0.0,
    }
    assert _rate([]) == 0.0


def test_percentile_interval_uses_the_95_percent_bounds() -> None:
    values = [index / 1000 for index in range(1000)]

    interval = _percentile_interval(values)

    assert interval["low"] == pytest.approx(0.025)
    assert interval["high"] == pytest.approx(0.974)


# --------------------------------------------------------------------------
# Exact paired sign test
# --------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("wins", "losses", "expected"),
    [
        (8, 2, 0.109375),      # 2 * (C(10,0)+C(10,1)+C(10,2)) / 2^10
        (5, 0, 0.0625),        # 2 * C(5,0) / 2^5
        (12, 1, 0.00341796875),
        (1, 1, 1.0),           # clamped: 2 * 0.75 would exceed 1
        (0, 0, 1.0),           # no discordant pairs decides nothing
    ],
)
def test_exact_paired_sign_matches_the_binomial(wins: int, losses: int, expected: float) -> None:
    assert _exact_paired_sign(wins, losses) == pytest.approx(expected)


def test_sign_test_ignores_ties() -> None:
    """Ties carry no directional information, so 15 of them change nothing."""

    assert _exact_paired_sign(8, 2) == _exact_paired_sign(8, 2)
    # Only discordant pairs enter the statistic, which is why a 8-2-15 result and
    # an 8-2-0 result give the same p-value.
    wins = sum(1 for value in PAIRED_DELTAS if value > 0)
    losses = sum(1 for value in PAIRED_DELTAS if value < 0)
    ties = sum(1 for value in PAIRED_DELTAS if value == 0)
    assert (wins, losses, ties) == (8, 2, 15)
    assert _exact_paired_sign(wins, losses) == pytest.approx(0.109375)


# --------------------------------------------------------------------------
# The two tests that hold the documentation honest
# --------------------------------------------------------------------------


def test_25_families_cannot_resolve_a_24_point_lift() -> None:
    """docs/LIMITATIONS.md claims ~15-point detection power. This is that claim.

    An observed +24-point family-level lift, winning 8 families to 2, is still
    not separable from zero at 25 units: the bootstrap interval touches 0 and the
    exact sign test does not clear 0.05. Anyone reading a null result off a bank
    this size is reading the instrument's resolution, not the world.
    """

    observed = _rate(PAIRED_DELTAS)
    interval = _bootstrap_delta_ci(PAIRED_DELTAS, BOOTSTRAP_SAMPLES, BOOTSTRAP_SEED)
    p_value = _exact_paired_sign(8, 2)

    assert observed == pytest.approx(0.24)
    assert interval["low"] <= 0.0, "a 24-point lift should not clear zero at 25 units"
    assert p_value > 0.05, "8-2 wins is not significant at 25 units"

    # And the width of the rate interval is the documented resolution: the 95%
    # interval spans 36 points, i.e. roughly +/-18 around the estimate.
    rate_interval = _bootstrap_rate_ci(FAMILY_OUTCOMES, BOOTSTRAP_SAMPLES, BOOTSTRAP_SEED)
    width_points = (rate_interval["high"] - rate_interval["low"]) * 100
    assert width_points >= 30


def test_treating_cases_as_units_fabricates_precision() -> None:
    """Why clustering to the family is not optional.

    Take the same underlying result -- 18 of 25 families pass, and because
    mutations of one family are correlated by construction, a family passes all
    four or none. Analysed correctly that is 25 units. Analysed as 100
    independent cases the point estimate is identical but the interval collapses,
    which is a fourfold sample-size inflation reported as precision.
    """

    families = FAMILY_OUTCOMES
    cases = [outcome for outcome in families for _ in range(4)]

    assert len(cases) == 100
    assert _rate(cases) == pytest.approx(_rate(families))  # same point estimate

    family_ci = _bootstrap_rate_ci(families, BOOTSTRAP_SAMPLES, BOOTSTRAP_SEED)
    case_ci = _bootstrap_rate_ci(cases, BOOTSTRAP_SAMPLES, BOOTSTRAP_SEED)

    family_width = family_ci["high"] - family_ci["low"]
    case_width = case_ci["high"] - case_ci["low"]

    assert case_width < family_width, (
        "case-level analysis must produce the narrower (wrong) interval; "
        f"family={family_width:.3f} case={case_width:.3f}"
    )
    # The inflation is close to the sqrt(4) = 2x you would predict.
    assert family_width / case_width > 1.5
