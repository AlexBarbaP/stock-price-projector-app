"""Splits Yahoo reports on a day without a price still undo the split adjustment (ADR 0055).

Own file, same approach as `test_yahoo_provider.py`: the chart call is replaced, so no network.
"""

import math
from datetime import UTC, date, datetime
from decimal import Decimal
from typing import Any

import pytest

from app.marketdata.adapters.outbound import yahoo as yahoo_module
from app.marketdata.adapters.outbound.yahoo import YahooMarketDataProvider
from app.marketdata.domain.price import PriceBar
from tests.marketdata.test_yahoo_provider import _provider  # pyright: ignore[reportPrivateUsage]

NAN = math.nan


def _day(d: int) -> datetime:
    return datetime(2026, 3, d, tzinfo=UTC)


def _history(monkeypatch: pytest.MonkeyPatch, frame: dict[str, Any]) -> YahooMarketDataProvider:
    def chart(_ticker: str, **_kw: Any) -> tuple[dict[str, Any], dict[str, Any]]:
        return frame, {"currency": "EUR"}

    monkeypatch.setattr(yahoo_module, "_chart", chart)
    return _provider()


async def test_a_split_after_the_last_priced_day_still_undoes_for_every_earlier_day(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # Yahoo adds the split day as a row with no price: Close is already divided by 10.
    frame = {
        "Close": {_day(2): 2.0, _day(3): 2.5, _day(4): NAN},
        "Adj Close": {_day(2): 2.0, _day(3): 2.5, _day(4): NAN},
        "Stock Splits": {_day(2): 0.0, _day(3): 0.0, _day(4): 10.0},
    }

    bars = await _history(monkeypatch, frame).daily_history("X.DE", date(2026, 3, 2))

    assert bars == [
        PriceBar(date(2026, 3, 2), Decimal("2.0000"), Decimal("20.0000")),
        PriceBar(date(2026, 3, 3), Decimal("2.5000"), Decimal("25.0000")),
    ]


async def test_a_split_on_a_day_between_priced_days_with_no_price_still_undoes(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    frame = {
        "Close": {_day(2): 2.0, _day(3): NAN, _day(4): 0.3},
        "Adj Close": {_day(2): 2.0, _day(3): NAN, _day(4): 0.3},
        "Stock Splits": {_day(2): 0.0, _day(3): 5.0, _day(4): 0.0},
    }

    bars = await _history(monkeypatch, frame).daily_history("X.DE", date(2026, 3, 2))

    assert bars == [
        PriceBar(date(2026, 3, 2), Decimal("2.0000"), Decimal("10.0000")),
        PriceBar(date(2026, 3, 4), Decimal("0.3000"), Decimal("0.3000")),
    ]
