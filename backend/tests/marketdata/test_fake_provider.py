"""The canned provider of the e2e stack: two fake EUR listings, no network."""

from datetime import UTC, date, datetime
from decimal import Decimal

import pytest

from app.marketdata.adapters.outbound.fake_provider import (
    FAKE_GROWTH_LISTING,
    FAKE_LISTING,
    FAKE_STEADY_LISTING,
    FakeMarketDataProvider,
)
from app.marketdata.adapters.outbound.yahoo import YahooMarketDataProvider
from app.marketdata.application.errors import ProviderError
from app.platform.app_factory import create_production_app
from app.platform.settings import Settings


class _Clock:
    def now(self) -> datetime:
        return datetime(2026, 11, 25, 9, 30, tzinfo=UTC)  # a Wednesday

    def today(self) -> date:
        return self.now().date()


async def test_search_resolve_and_quote_the_fake_listing() -> None:
    provider = FakeMarketDataProvider(_Clock())
    assert await provider.search("fake world") == [FAKE_LISTING]
    assert await provider.search("nothing") == []
    listing = FAKE_LISTING
    assert await provider.resolve(listing.isin, listing.exchange, listing.ticker) == listing
    quote = await provider.quote(listing.ticker)
    assert quote.price.amount == Decimal("100.0000")
    assert quote.price.currency == listing.currency


async def test_history_is_weekdays_up_to_today_and_honours_from_day() -> None:
    provider = FakeMarketDataProvider(_Clock())
    bars = await provider.daily_history(FAKE_LISTING.ticker, date(2026, 11, 20))
    assert [bar.day.isoformat() for bar in bars] == [
        "2026-11-20",
        "2026-11-23",
        "2026-11-24",
        "2026-11-25",
    ]


async def test_history_reaches_last_years_first_of_january_and_is_floored_two_years_back() -> None:
    provider = FakeMarketDataProvider(_Clock())
    bars = await provider.daily_history(FAKE_LISTING.ticker, date(1970, 1, 1))
    assert bars[0].day == date(2024, 1, 1)  # a Monday: 1 January two years back
    assert date(2025, 12, 31) in {bar.day for bar in bars}
    assert bars[-1].day == date(2026, 11, 25)


async def test_unknown_listing_or_ticker_is_a_provider_error() -> None:
    provider = FakeMarketDataProvider(_Clock())
    with pytest.raises(ProviderError):
        await provider.resolve(FAKE_LISTING.isin, "XNAS", "OTHER")
    with pytest.raises(ProviderError):
        await provider.quote("OTHER")
    with pytest.raises(ProviderError):
        await provider.daily_history("OTHER", date(2026, 11, 1))


def test_production_app_defaults_to_yahoo_and_switches_to_fake() -> None:
    yahoo = create_production_app(Settings(db_password="x", market_data_provider="yahoo"))  # pyright: ignore[reportCallIssue]
    assert isinstance(yahoo.state.market_data_provider, YahooMarketDataProvider)
    fake_settings = Settings(db_password="x", market_data_provider="fake")  # pyright: ignore[reportCallIssue]
    fake = create_production_app(fake_settings)
    assert isinstance(fake.state.market_data_provider, FakeMarketDataProvider)


class _LaterClock:
    def now(self) -> datetime:
        return datetime(2027, 3, 3, 9, 30, tzinfo=UTC)

    def today(self) -> date:
        return self.now().date()


async def test_the_growth_listing_is_found_on_its_own_name_and_resolves() -> None:
    provider = FakeMarketDataProvider(_Clock())
    assert await provider.search("fake growth") == [FAKE_GROWTH_LISTING]
    assert await provider.search("fake world") == [FAKE_LISTING]
    growth = FAKE_GROWTH_LISTING
    assert await provider.resolve(growth.isin, growth.exchange, growth.ticker) == growth


async def test_growth_history_is_long_and_moving_for_the_valuation_journey() -> None:
    provider = FakeMarketDataProvider(_Clock())
    bars = await provider.daily_history(FAKE_GROWTH_LISTING.ticker, date(1970, 1, 1))
    assert bars[0].day == date(2012, 1, 2)  # a fixed start, whatever today is
    assert bars[-1].day == date(2026, 11, 25)
    assert all(bar.day.weekday() < 5 for bar in bars)
    closes = {bar.adjusted_close for bar in bars}
    assert len(closes) > len(bars) // 2  # not flat: the models have something to learn
    assert all(close > 0 and close == close.quantize(Decimal("0.0001")) for close in closes)


async def test_growth_history_does_not_change_as_the_calendar_moves_on() -> None:
    now = await FakeMarketDataProvider(_Clock()).daily_history(
        FAKE_GROWTH_LISTING.ticker, date(2026, 11, 2)
    )
    later = await FakeMarketDataProvider(_LaterClock()).daily_history(
        FAKE_GROWTH_LISTING.ticker, date(2026, 11, 2)
    )
    assert now == later[: len(now)]
    assert len(later) > len(now)


async def test_growth_quote_is_the_last_close() -> None:
    provider = FakeMarketDataProvider(_Clock())
    bars = await provider.daily_history(FAKE_GROWTH_LISTING.ticker, date(2026, 11, 25))
    quote = await provider.quote(FAKE_GROWTH_LISTING.ticker)
    assert quote.price.amount == bars[-1].adjusted_close
    assert quote.price.currency == FAKE_GROWTH_LISTING.currency


async def test_every_fake_bar_is_quoted_at_its_adjusted_close() -> None:
    # The fake funds never distribute or split, so their two closes are equal.
    provider = FakeMarketDataProvider(_Clock())
    for listing in (FAKE_LISTING, FAKE_GROWTH_LISTING, FAKE_STEADY_LISTING):
        bars = await provider.daily_history(listing.ticker, date(2026, 11, 2))
        assert bars
        assert all(bar.quoted_close == bar.adjusted_close for bar in bars)
