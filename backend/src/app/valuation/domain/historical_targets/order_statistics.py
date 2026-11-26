"""Order statistics of standard normal samples, drawn directly instead of sorting the samples.

The k-th smallest of n uniforms is Beta(k, n - k + 1). Given the j-th smallest is u, the k-th
(k > j) is u + (1 - u) x Beta(k - j, n - k + 1). So several order statistics of the same sample
are drawn in rank order, exactly, and mapped through the normal quantile: the joint
distribution is that of the sorted sample, at a fixed number of draws per row whatever n is.
"""

from __future__ import annotations

import numpy as np
from numpy.typing import NDArray

type Values = NDArray[np.float64]

# Wichura's algorithm AS 241 (PPND16), good to about 1e-16: the one the standard library's
# NormalDist.inv_cdf uses. Coefficients lowest power first.
_CENTRAL_NUM = (
    3.387132872796366608,
    133.14166789178437745,
    1971.5909503065514427,
    13731.693765509461125,
    45921.953931549871457,
    67265.770927008700853,
    33430.575583588128105,
    2509.0809287301226727,
)
_CENTRAL_DEN = (
    1.0,
    42.313330701600911252,
    687.1870074920579083,
    5394.1960214247511077,
    21213.794301586595867,
    39307.89580009271061,
    28729.085735721942674,
    5226.495278852854561,
)
_NEAR_NUM = (
    1.42343711074968357734,
    4.6303378461565452959,
    5.7694972214606914055,
    3.64784832476320460504,
    1.27045825245236838258,
    0.24178072517745061177,
    0.0227238449892691845833,
    7.7454501427834140764e-4,
)
_NEAR_DEN = (
    1.0,
    2.05319162663775882187,
    1.6763848301838038494,
    0.68976733498510000455,
    0.14810397642748007459,
    0.0151986665636164571966,
    5.475938084995344946e-4,
    1.05075007164441684324e-9,
)
_FAR_NUM = (
    6.6579046435011037772,
    5.4637849111641143699,
    1.7848265399172913358,
    0.29656057182850489123,
    0.026532189526576123093,
    0.0012426609473880784386,
    2.71155556874348757815e-5,
    2.01033439929228813265e-7,
)
_FAR_DEN = (
    1.0,
    0.59983220655588793769,
    0.13692988092273580531,
    0.0148753612908506148525,
    7.868691311456132591e-4,
    1.8463183175100546818e-5,
    1.4215117583164458887e-7,
    2.04426310338993978564e-15,
)


def _ratio(x: Values, numerator: tuple[float, ...], denominator: tuple[float, ...]) -> Values:
    return np.polynomial.polynomial.polyval(x, numerator) / np.polynomial.polynomial.polyval(
        x, denominator
    )


def normal_quantile(p: Values) -> Values:
    """The standard normal quantile of each p in (0, 1)."""
    q = p - 0.5
    central = np.abs(q) <= 0.425
    r_central = 0.180625 - q * q
    with np.errstate(divide="ignore", invalid="ignore"):
        r = np.sqrt(-np.log(np.minimum(p, 1.0 - p)))
        tail = np.where(
            r <= 5.0, _ratio(r - 1.6, _NEAR_NUM, _NEAR_DEN), _ratio(r - 5.0, _FAR_NUM, _FAR_DEN)
        )
    tail = np.where(q < 0, -tail, tail)
    return np.where(central, q * _ratio(r_central, _CENTRAL_NUM, _CENTRAL_DEN), tail)


def normal_order_statistics(
    rng: np.random.Generator, rows: int, n: int, ranks: NDArray[np.int64]
) -> Values:
    """Per row: the given 1-based ranks (ascending, distinct) of n standard normal draws.

    Draws one Beta column per rank, in rank order, each for all rows at once.
    """
    uniforms = np.empty((rows, len(ranks)), dtype=np.float64)
    below = np.zeros(rows, dtype=np.float64)
    previous = 0
    for column, rank in enumerate(int(k) for k in ranks):
        step = rng.beta(rank - previous, n - rank + 1, size=rows)
        below = below + (1.0 - below) * step
        uniforms[:, column] = below
        previous = rank
    return normal_quantile(uniforms)
