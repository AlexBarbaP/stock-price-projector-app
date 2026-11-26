"""A canned market data provider for the end-to-end gate stack: no network, fake data only.

Selected with `MARKET_DATA_PROVIDER=fake` (default `yahoo`). It knows two clearly fake EUR
listings (`ZZTEST...` ISINs):

- `Fake World Fund` quotes and prices at a flat 100.0000, so journeys can add a Symbol and see
  holdings with a value.
- `Fake Growth Fund` has a long, moving history (a seeded random walk on every weekday since a
  fixed start), so the valuation journey sees models with something to learn. A day's close
  depends only on the day, never on today, so reruns on later days see the same past.
"""

import math
from datetime import date, timedelta
from decimal import Decimal

import numpy as np

from app.marketdata.application.errors import ProviderError
from app.marketdata.domain.listing import Listing
from app.marketdata.domain.price import PriceBar
from app.marketdata.domain.quote import Quote
from app.shared_kernel.clock import Clock
from app.shared_kernel.currency import Currency
from app.shared_kernel.isin import ISIN
from app.shared_kernel.money import Money

FAKE_LISTING = Listing(ISIN("ZZTEST000004"), "XETR", "FAKE.DE", "Fake World Fund", Currency("EUR"))
FAKE_PRICE = Decimal("100.0000")
FAKE_GROWTH_LISTING = Listing(
    ISIN("ZZTEST000012"), "XETR", "FAKEG.DE", "Fake Growth Fund", Currency("EUR")
)
GROWTH_START = date(2012, 1, 2)  # a Monday
_GROWTH_SEED = 8_14
_LISTINGS = (FAKE_LISTING, FAKE_GROWTH_LISTING)


def _weekdays(start: date, end: date) -> list[date]:
    days = (start + timedelta(days=n) for n in range((end - start).days + 1))
    return [day for day in days if day.weekday() < 5]


def _growth_bars(today: date) -> list[PriceBar]:
    """Seeded walk from 50: about 7 % a year drift, 20 % volatility, one close per weekday."""
    days = _weekdays(GROWTH_START, today)
    steps = np.random.default_rng(_GROWTH_SEED).normal(0.07 / 252, 0.20 / math.sqrt(252), len(days))
    closes = 50.0 * np.exp(np.cumsum(steps))
    return [PriceBar(day, Decimal(f"{close:.4f}")) for day, close in zip(days, closes, strict=True)]


class FakeMarketDataProvider:
    def __init__(self, clock: Clock) -> None:
        self._clock = clock

    async def search(self, query: str) -> list[Listing]:
        needle = query.casefold()
        return [
            item
            for item in _LISTINGS
            if needle in item.name.casefold()
            or needle in item.ticker.casefold()
            or needle in item.isin.value.casefold()
        ]

    async def resolve(self, isin: ISIN, exchange: str, ticker: str) -> Listing:
        for item in _LISTINGS:
            if (isin, exchange, ticker) == (item.isin, item.exchange, item.ticker):
                return item
        raise ProviderError("unknown listing")

    async def daily_history(self, ticker: str, from_day: date) -> list[PriceBar]:
        today = self._clock.now().date()
        if ticker == FAKE_GROWTH_LISTING.ticker:
            return [bar for bar in _growth_bars(today) if bar.day >= from_day]
        if ticker != FAKE_LISTING.ticker:
            raise ProviderError("unknown ticker")
        # Every weekday from `from_day` (floored at 1 January two years back) to today, so a journey
        # can price last year's 1 January without a 56-year history.
        from_day = max(from_day, date(today.year - 2, 1, 1))
        return [PriceBar(day, FAKE_PRICE) for day in _weekdays(from_day, today)]

    async def quote(self, ticker: str) -> Quote:
        now = self._clock.now()
        if ticker == FAKE_GROWTH_LISTING.ticker:
            close = _growth_bars(now.date())[-1].adjusted_close
            return Quote(Money(close, FAKE_GROWTH_LISTING.currency), now, now)
        if ticker != FAKE_LISTING.ticker:
            raise ProviderError("unknown ticker")
        return Quote(Money(FAKE_PRICE, FAKE_LISTING.currency), now, now)
