"""Exact sampling of normal order statistics for the Monte Carlo backtest (spec 09, GD2)."""

from statistics import NormalDist

import numpy as np
import pytest

from app.valuation.domain.historical_targets.order_statistics import (
    normal_order_statistics,
    normal_quantile,
)


@pytest.mark.parametrize(
    "p",
    [1e-300, 1e-20, 1e-9, 0.001, 0.02425, 0.075, 0.0749, 0.3, 0.5, 0.6, 0.925, 0.999, 1 - 1e-12],
)
def test_the_normal_quantile_equals_the_standard_librarys(p: float) -> None:
    expected = NormalDist().inv_cdf(p)

    assert normal_quantile(np.array([p]))[0] == pytest.approx(expected, rel=1e-15, abs=1e-15)


def test_order_statistics_have_the_distribution_of_sorted_normal_draws() -> None:
    # 4,000 replicas of 1,000 normals, sorted, against 4,000 direct draws of the same ranks.
    ranks = np.array([100, 101, 500, 501, 900, 901])
    sorted_draws = np.sort(np.random.default_rng(1).standard_normal((4_000, 1_000)), axis=1)
    reference = sorted_draws[:, ranks - 1]

    direct = normal_order_statistics(np.random.default_rng(2), 4_000, 1_000, ranks)

    assert direct.shape == (4_000, 6)
    assert np.all(np.diff(direct, axis=1) > 0)
    # Means agree to a few standard errors of a 4,000-replica mean; spreads to 5 %.
    se = reference.std(axis=0) / np.sqrt(4_000)
    assert np.all(np.abs(direct.mean(axis=0) - reference.mean(axis=0)) < 4 * np.sqrt(2) * se)
    np.testing.assert_allclose(direct.std(axis=0), reference.std(axis=0), rtol=0.05)
    # The gap between neighbouring ranks (what percentile interpolation reads) agrees too.
    gaps = (direct[:, 1::2] - direct[:, ::2]).mean(axis=0)
    reference_gaps = (reference[:, 1::2] - reference[:, ::2]).mean(axis=0)
    np.testing.assert_allclose(gaps, reference_gaps, rtol=0.1)


def test_the_same_generator_state_gives_the_same_order_statistics() -> None:
    ranks = np.array([100, 500, 900])

    first = normal_order_statistics(np.random.default_rng(5), 300, 1_000, ranks)
    second = normal_order_statistics(np.random.default_rng(5), 300, 1_000, ranks)

    assert np.array_equal(first, second)
