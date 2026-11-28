"""Suggesting the missing listing of an imported product, with in-memory fakes (seam b).

The fake listing finder stands in for Market Data's published interface: no live network.
"""

from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager
from datetime import timedelta
from uuid import UUID

import pytest

from app.platform.clock import FixedClock
from app.platform.ids import SequentialIdGenerator
from app.portfolio.application.commands.import_session import CreateImport
from app.portfolio.application.import_review import ImportReviewer
from app.portfolio.application.ports.outbound.suggest_units import SuggestScope
from app.portfolio.application.product_matcher import ProductMatcher
from app.portfolio.application.suggest_listings import SuggestListings
from app.portfolio.domain.errors import ImportExpiredError
from app.portfolio.domain.imports import ImportFormat, ParsedRow, ParseResult
from app.portfolio.domain.product_matching import Listing
from app.shared_kernel import Currency
from tests.portfolio.fakes import (
    FakeListingFinder,
    FakeLookup,
    FakeParser,
    InMemoryImportedReferences,
    InMemoryImports,
    InMemoryLedgers,
    InMemoryMappings,
    tracked,
)
from tests.portfolio.import_builders import START, row

ISIN_A = "ZZTEST000004"
ISIN_B = "ZZTEST000012"


def listing(
    isin: str = ISIN_A, exchange: str = "XETR", ticker: str = "FAKE.DE", currency: str = "EUR"
) -> Listing:
    return Listing(isin, exchange, ticker, "Fake World Fund", Currency(currency))


class InMemorySuggestUnits:
    def __init__(self, imports: InMemoryImports, matcher: ProductMatcher) -> None:
        self._scope = SuggestScope(imports, matcher)

    @asynccontextmanager
    async def begin(self) -> AsyncGenerator[SuggestScope]:
        yield self._scope


class Rig:
    def __init__(
        self, *rows: ParsedRow, finder: FakeListingFinder, lookup: FakeLookup | None = None
    ) -> None:
        parser = FakeParser(
            ImportFormat.DEGIRO_TRANSACTIONS, "FAKE", ParseResult(tuple(rows), (), ())
        )
        self.clock = FixedClock(START)
        self.imports = InMemoryImports()
        self.finder = finder
        matcher = ProductMatcher([parser], lookup or FakeLookup(), InMemoryMappings())
        self.create = CreateImport(
            [parser],
            self.imports,
            self.clock,
            SequentialIdGenerator(),
            ImportReviewer(matcher, InMemoryImportedReferences(InMemoryLedgers())),
        )
        self.suggest = SuggestListings(
            InMemorySuggestUnits(self.imports, matcher), self.clock, [parser], finder
        )

    async def import_id(self) -> UUID:
        return (await self.create("a.csv", "FAKE")).import_id


async def test_the_one_eur_listing_on_the_products_exchange_is_suggested():
    finder = FakeListingFinder(
        listing(exchange="XLON", ticker="FAKE.L", currency="USD"),
        listing(),
        listing(exchange="XAMS", ticker="FAKE.AS"),
    )
    rig = Rig(row(ISIN_A, code="XET"), finder=finder)

    (suggestion,) = await rig.suggest(await rig.import_id())

    assert suggestion.product_key == f"{ISIN_A}:XET"
    assert suggestion.listing == listing()
    assert suggestion.reason is None


async def test_no_listing_on_the_exchange_gives_no_suggestion_and_a_reason():
    rig = Rig(row(ISIN_A), finder=FakeListingFinder(listing(exchange="XAMS", ticker="FAKE.AS")))

    (suggestion,) = await rig.suggest(await rig.import_id())

    assert suggestion.listing is None
    assert suggestion.reason == "No EUR listing found on XETR"


async def test_a_listing_on_the_exchange_in_another_currency_is_not_suggested():
    rig = Rig(row(ISIN_A), finder=FakeListingFinder(listing(currency="USD")))

    (suggestion,) = await rig.suggest(await rig.import_id())

    assert suggestion.listing is None
    assert suggestion.reason == "No EUR listing found on XETR"


async def test_several_eur_listings_on_the_exchange_give_no_suggestion():
    finder = FakeListingFinder(listing(), listing(ticker="FAKE2.DE"))
    rig = Rig(row(ISIN_A), finder=finder)

    (suggestion,) = await rig.suggest(await rig.import_id())

    assert suggestion.listing is None
    assert suggestion.reason == "Several EUR listings found on XETR"


async def test_an_unknown_broker_exchange_gives_no_suggestion_and_asks_nothing():
    finder = FakeListingFinder(listing())
    rig = Rig(row(ISIN_A, code="ZZZ"), finder=finder)

    (suggestion,) = await rig.suggest(await rig.import_id())

    assert suggestion.listing is None
    assert suggestion.reason == "The broker exchange ZZZ is not known"
    assert finder.calls == []


async def test_an_unavailable_provider_gives_no_suggestion_and_says_so():
    finder = FakeListingFinder(listing())
    finder.unavailable = True
    rig = Rig(row(ISIN_A), finder=finder)

    (suggestion,) = await rig.suggest(await rig.import_id())

    assert suggestion.listing is None
    assert suggestion.reason == "Market data is unavailable right now"


async def test_only_missing_products_are_looked_up_once_per_isin():
    finder = FakeListingFinder(listing(), listing(ISIN_B, exchange="XAMS", ticker="FAKEB.AS"))
    rig = Rig(
        row(ISIN_A, code="XET"),
        row(ISIN_A, code="EAM", fp="fp2"),
        row(ISIN_B, code="EAM", fp="fp3"),
        row("ZZTEST000020", fp="fp4"),
        row("ZZTEST000038", currency="USD", fp="fp5"),
        finder=finder,
        lookup=FakeLookup(tracked("ZZTEST000020", "XETR")),
    )

    suggestions = await rig.suggest(await rig.import_id())

    assert [(s.product_key, s.listing) for s in suggestions] == [
        (f"{ISIN_A}:XET", listing()),
        (f"{ISIN_A}:EAM", None),
        (f"{ISIN_B}:EAM", listing(ISIN_B, exchange="XAMS", ticker="FAKEB.AS")),
    ]
    assert sorted(finder.calls) == [ISIN_A, ISIN_B]


async def test_an_expired_import_is_refused():
    rig = Rig(row(ISIN_A), finder=FakeListingFinder(listing()))
    import_id = await rig.import_id()
    rig.clock.advance(timedelta(hours=24))

    with pytest.raises(ImportExpiredError):
        await rig.suggest(import_id)
