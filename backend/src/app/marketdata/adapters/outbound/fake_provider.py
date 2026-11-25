"""A canned market data provider for the end-to-end gate stack: no network, fake data only.

Selected with `MARKET_DATA_PROVIDER=fake` (default `yahoo`). It knows one clearly fake EUR
listing (`ZZTEST...` ISIN) that quotes and prices at a flat 100.0000, so journeys can add a
Symbol and see holdings with a value.
"""

from datetime import date, timedelta
from decimal import Decimal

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


class FakeMarketDataProvider:
    def __init__(self, clock: Clock) -> None:
        self._clock = clock

    async def search(self, query: str) -> list[Listing]:
        needle = query.casefold()
        item = FAKE_LISTING
        matches = (
            needle in item.name.casefold()
            or needle in item.ticker.casefold()
            or needle in item.isin.value.casefold()
        )
        return [item] if matches else []

    async def resolve(self, isin: ISIN, exchange: str, ticker: str) -> Listing:
        item = FAKE_LISTING
        if (isin, exchange, ticker) != (item.isin, item.exchange, item.ticker):
            raise ProviderError("unknown listing")
        return item

    async def daily_history(self, ticker: str, from_day: date) -> list[PriceBar]:
        if ticker != FAKE_LISTING.ticker:
            raise ProviderError("unknown ticker")
        today = self._clock.now().date()
        # Every weekday from `from_day` (floored at 1 January two years back) to today, so a journey
        # can price last year's 1 January without a 56-year history.
        from_day = max(from_day, date(today.year - 2, 1, 1))
        days = (from_day + timedelta(days=n) for n in range((today - from_day).days + 1))
        return [PriceBar(day, FAKE_PRICE) for day in days if day.weekday() < 5]

    async def quote(self, ticker: str) -> Quote:
        if ticker != FAKE_LISTING.ticker:
            raise ProviderError("unknown ticker")
        now = self._clock.now()
        return Quote(Money(FAKE_PRICE, FAKE_LISTING.currency), now, now)
