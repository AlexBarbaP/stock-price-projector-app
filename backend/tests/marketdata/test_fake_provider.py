"""The canned provider of the e2e stack: one fake EUR listing, no network."""

from datetime import UTC, date, datetime
from decimal import Decimal

import pytest

from app.marketdata.adapters.outbound.fake_provider import FAKE_LISTING, FakeMarketDataProvider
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
