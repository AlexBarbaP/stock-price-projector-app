"""The provider's listings of an ISIN, as the published interface answers them (fake provider)."""

import pytest

from app.marketdata.application.api import ListingSummary, ListingsUnavailableError
from app.marketdata.application.errors import ProviderError, ProviderUnavailableError
from app.marketdata.application.queries.listings_of_isin import ListingsOfIsin
from app.shared_kernel.currency import Currency
from app.shared_kernel.isin import ISIN
from tests.marketdata.fakes import (
    FAKE_ISIN,
    OTHER_FAKE_ISIN,
    FakeMarketDataProvider,
    listing,
)


def fake_provider() -> FakeMarketDataProvider:
    return FakeMarketDataProvider(
        listing(),
        listing(exchange="XLON", ticker="FAKE.L", currency=Currency("USD")),
        listing(isin=OTHER_FAKE_ISIN, ticker="OTHER.DE", name="Other Fake Fund"),
    )


async def test_every_listing_of_the_isin_is_answered_and_no_other():
    found = await ListingsOfIsin(fake_provider())(ISIN(FAKE_ISIN))

    assert list(found) == [
        ListingSummary(ISIN(FAKE_ISIN), "XETR", "FAKE.DE", "Fake World Fund", Currency("EUR")),
        ListingSummary(ISIN(FAKE_ISIN), "XLON", "FAKE.L", "Fake World Fund", Currency("USD")),
    ]


@pytest.mark.parametrize("error", [ProviderUnavailableError(), ProviderError("bad response")])
async def test_a_provider_that_cannot_answer_is_unavailable(error: ProviderError):
    provider = fake_provider()
    provider.search_error = error

    with pytest.raises(ListingsUnavailableError):
        await ListingsOfIsin(provider)(ISIN(FAKE_ISIN))


async def test_no_configured_provider_is_unavailable():
    with pytest.raises(ListingsUnavailableError):
        await ListingsOfIsin(None)(ISIN(FAKE_ISIN))
