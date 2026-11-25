"""Price series: adjusted daily closes as floats, the models' input.

Built at the use-case boundary from marketdata's Decimal rows (the one Decimal -> float point
on the way in).
"""

from __future__ import annotations

from bisect import bisect_left, bisect_right
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date
from itertools import pairwise

import numpy as np
from numpy.typing import NDArray

from app.shared_kernel.date_range import DateRange
from app.shared_kernel.errors import InvalidValueError

type Closes = NDArray[np.float64]


@dataclass(frozen=True, slots=True, eq=False)
class PriceSeries:
    """Non-empty, dates strictly increasing, closes finite and > 0; closes are read-only."""

    dates: tuple[date, ...]
    closes: Closes

    def __post_init__(self) -> None:
        closes = np.array(self.closes, dtype=np.float64)
        if closes.ndim != 1 or len(closes) != len(self.dates) or len(closes) == 0:
            raise InvalidValueError("a price series needs one close per date, at least one")
        if any(a >= b for a, b in pairwise(self.dates)):
            raise InvalidValueError("price series dates must be strictly increasing")
        if not bool(np.all(np.isfinite(closes))) or not bool(np.all(closes > 0)):
            raise InvalidValueError("price series closes must be finite and > 0")
        closes.setflags(write=False)
        object.__setattr__(self, "closes", closes)

    @classmethod
    def of(cls, dates: Sequence[date], closes: Sequence[float] | Closes) -> PriceSeries:
        return cls(tuple(dates), np.asarray(closes, dtype=np.float64))

    def __len__(self) -> int:
        return len(self.dates)

    @property
    def last_date(self) -> date:
        return self.dates[-1]

    @property
    def last_close(self) -> float:
        return float(self.closes[-1])

    def slice(self, period: DateRange) -> PriceSeries | None:
        """The closes dated inside `period`, or None when there are none."""
        start = bisect_left(self.dates, period.start)
        stop = bisect_right(self.dates, period.end)
        if start >= stop:
            return None
        return PriceSeries(self.dates[start:stop], self.closes[start:stop])
