"""Product matching and remembered mappings with in-memory fakes (seam b)."""

from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from uuid import UUID

import pytest

from app.platform.clock import FixedClock
from app.platform.ids import SequentialIdGenerator
from app.portfolio.application.commands.import_session import (
    CreateImport,
    ImportPreview,
    ShowImport,
)
from app.portfolio.application.commands.match_product import SetProductMatch
from app.portfolio.application.errors import (
    ProductMatchRefusedError,
    ProductNotFoundError,
    SymbolNotTrackedError,
)
from app.portfolio.application.import_review import ImportReviewer
from app.portfolio.application.product_matcher import ProductMatcher
from app.portfolio.domain.errors import ImportExpiredError
from app.portfolio.domain.imports import (
    ImportFormat,
    ParsedProduct,
    ParsedRow,
    ParseResult,
    RowKind,
)
from app.portfolio.domain.product_matching import MatchState
from app.portfolio.domain.transaction import TransactionSource
from app.shared_kernel import Currency, Money, SymbolId
from tests.portfolio.fakes import (
    FakeLookup,
    FakeParser,
    InMemoryImportedReferences,
    InMemoryImports,
    InMemoryLedgers,
    InMemoryMappings,
    tracked,
)

START = datetime(2026, 11, 25, 9, 0, tzinfo=UTC)
ISIN_A = "ZZTEST000004"
ISIN_B = "ZZTEST000012"


LINE = 2


def row(isin: str, code: str = "XET", currency: str = "EUR", fp: str = "fp") -> ParsedRow:
    eur = Currency(currency)
    return ParsedRow(
        kind=RowKind.BUY,
        trade_date=date(2026, 11, 20),
        product=ParsedProduct(f"Fake {isin}", isin, code, eur),
        quantity=Decimal("1"),
        price=Money(Decimal("10"), eur),
        amount=Money(Decimal("10"), eur),
        fees=Money(Decimal("0"), eur),
        fingerprint=fp,
        source=TransactionSource.DEGIRO_IMPORT,
        line=LINE,
    )


class Rig:
    def __init__(self, *rows: ParsedRow, lookup: FakeLookup) -> None:
        parser = FakeParser(
            ImportFormat.DEGIRO_TRANSACTIONS, "FAKE", ParseResult(tuple(rows), (), ())
        )
        self.clock = FixedClock(START)
        self.imports = InMemoryImports()
        self.mappings = InMemoryMappings()
        self.lookup = lookup
        matcher = ImportReviewer(
            ProductMatcher([parser], lookup, self.mappings),
            InMemoryImportedReferences(InMemoryLedgers()),
        )
        self.create = CreateImport(
            [parser], self.imports, self.clock, SequentialIdGenerator(), matcher
        )
        self.show = ShowImport(self.imports, self.clock, matcher)
        self.set_match = SetProductMatch(self.imports, lookup, self.mappings, matcher, self.clock)

    async def preview(self) -> ImportPreview:
        return await self.create("a.csv", "FAKE")


def only(preview: ImportPreview):
    (match,) = preview.products
    return match


async def test_one_tracked_symbol_on_the_mapped_exchange_matches_by_itself():
    one = tracked(ISIN_A, "XETR")
    preview = await Rig(row(ISIN_A), lookup=FakeLookup(one)).preview()

    match = only(preview)
    assert (match.state, match.symbol_id, match.reason) == (MatchState.MATCHED, one.symbol_id, None)
    assert preview.can_confirm is True


async def test_several_candidates_without_a_single_exchange_hit_are_ambiguous():
    a, b = tracked(ISIN_A, "XAMS", 1), tracked(ISIN_A, "XPAR", 2)
    preview = await Rig(row(ISIN_A), lookup=FakeLookup(a, b)).preview()

    match = only(preview)
    assert match.state is MatchState.AMBIGUOUS
    assert [c.symbol_id for c in match.candidates] == [a.symbol_id, b.symbol_id]
    assert preview.can_confirm is False
    assert len(preview.reasons) == 1


async def test_two_candidates_where_one_is_on_the_mapped_exchange_match_that_one():
    a, b = tracked(ISIN_A, "XETR", 1), tracked(ISIN_A, "XPAR", 2)

    match = only(await Rig(row(ISIN_A), lookup=FakeLookup(a, b)).preview())

    assert (match.state, match.symbol_id) == (MatchState.MATCHED, a.symbol_id)


async def test_an_unknown_broker_exchange_code_asks_even_with_one_candidate():
    one = tracked(ISIN_A, "XETR")

    match = only(await Rig(row(ISIN_A, code="???"), lookup=FakeLookup(one)).preview())

    assert match.state is MatchState.AMBIGUOUS
    assert [c.symbol_id for c in match.candidates] == [one.symbol_id]


async def test_no_tracked_symbol_is_missing_and_blocks_confirm_with_a_reason():
    preview = await Rig(row(ISIN_A), lookup=FakeLookup(tracked(ISIN_B, "XETR"))).preview()

    match = only(preview)
    assert (match.state, match.candidates) == (MatchState.MISSING, ())
    assert preview.can_confirm is False
    assert ISIN_A in preview.reasons[0]


async def test_a_non_eur_product_is_refused_with_the_reason_and_cannot_be_set():
    r = Rig(row(ISIN_A, currency="USD"), lookup=FakeLookup(tracked(ISIN_A, "XETR")))
    preview = await r.preview()

    match = only(preview)
    assert match.state is MatchState.NON_EUR
    assert "USD" in (match.reason or "")
    assert preview.can_confirm is False
    with pytest.raises(ProductMatchRefusedError):
        await r.set_match(
            preview.import_id, match.item.product_key, tracked(ISIN_A, "XETR").symbol_id
        )
    assert r.mappings.stored == {}


async def test_setting_a_match_saves_the_mapping_at_once_and_resolves_the_product():
    a, b = tracked(ISIN_A, "XAMS", 1), tracked(ISIN_A, "XPAR", 2)
    r = Rig(row(ISIN_A), lookup=FakeLookup(a, b))
    preview = await r.preview()

    after = await r.set_match(preview.import_id, only(preview).item.product_key, b.symbol_id)

    assert (only(after).state, only(after).symbol_id) == (MatchState.MATCHED, b.symbol_id)
    assert after.can_confirm is True
    assert r.mappings.stored == {(TransactionSource.DEGIRO_IMPORT, ISIN_A, "XET"): b.symbol_id}
    assert (await r.show(preview.import_id)) == after


async def test_a_later_import_reuses_the_remembered_mapping():
    a, b = tracked(ISIN_A, "XAMS", 1), tracked(ISIN_A, "XPAR", 2)
    r = Rig(row(ISIN_A), lookup=FakeLookup(a, b))
    first = await r.preview()
    await r.set_match(first.import_id, only(first).item.product_key, b.symbol_id)

    second = await r.preview()

    assert (only(second).state, only(second).symbol_id) == (MatchState.MATCHED, b.symbol_id)


async def test_a_remembered_symbol_that_is_no_longer_tracked_is_ignored():
    a, b = tracked(ISIN_A, "XAMS", 1), tracked(ISIN_A, "XPAR", 2)
    r = Rig(row(ISIN_A), lookup=FakeLookup(a))
    r.mappings.stored[(TransactionSource.DEGIRO_IMPORT, ISIN_A, "XET")] = b.symbol_id

    match = only(await r.preview())

    assert match.state is MatchState.AMBIGUOUS


async def test_a_symbol_with_another_isin_is_refused_and_nothing_is_saved():
    wrong = tracked(ISIN_B, "XETR", 3)
    r = Rig(
        row(ISIN_A),
        lookup=FakeLookup(tracked(ISIN_A, "XAMS", 1), tracked(ISIN_A, "XPAR", 2), wrong),
    )
    preview = await r.preview()

    with pytest.raises(ProductMatchRefusedError):
        await r.set_match(preview.import_id, only(preview).item.product_key, wrong.symbol_id)
    assert r.mappings.stored == {}


async def test_an_untracked_symbol_is_refused():
    r = Rig(row(ISIN_A), lookup=FakeLookup(tracked(ISIN_A, "XETR")))
    preview = await r.preview()

    with pytest.raises(SymbolNotTrackedError):
        await r.set_match(preview.import_id, only(preview).item.product_key, SymbolId(UUID(int=99)))


async def test_a_non_eur_symbol_is_refused():
    usd = tracked(ISIN_A, "XNAS", 4, currency="USD")
    r = Rig(
        row(ISIN_A), lookup=FakeLookup(tracked(ISIN_A, "XAMS", 1), tracked(ISIN_A, "XPAR", 2), usd)
    )
    preview = await r.preview()

    with pytest.raises(ProductMatchRefusedError):
        await r.set_match(preview.import_id, only(preview).item.product_key, usd.symbol_id)


async def test_an_unknown_product_key_is_not_found():
    r = Rig(row(ISIN_A), lookup=FakeLookup(tracked(ISIN_A, "XETR")))
    preview = await r.preview()

    with pytest.raises(ProductNotFoundError):
        await r.set_match(preview.import_id, "nope:XET", tracked(ISIN_A, "XETR").symbol_id)


async def test_an_expired_import_refuses_a_match():
    r = Rig(row(ISIN_A), lookup=FakeLookup(tracked(ISIN_A, "XETR")))
    preview = await r.preview()
    r.clock.advance(timedelta(hours=24))

    with pytest.raises(ImportExpiredError):
        await r.set_match(
            preview.import_id, only(preview).item.product_key, tracked(ISIN_A, "XETR").symbol_id
        )


async def test_the_products_of_many_rows_are_looked_up_in_one_call_each_listed_once():
    rows = [
        row(ISIN_A, fp="1"),
        row(ISIN_A, fp="2"),
        row(ISIN_B, fp="3"),
        row(ISIN_A, "EAM", fp="4"),
    ]
    lookup = FakeLookup(tracked(ISIN_A, "XETR", 1), tracked(ISIN_B, "XETR", 2))
    r = Rig(*rows, lookup=lookup)

    preview = await r.preview()

    assert lookup.isin_calls == 1
    assert [m.item.product_key for m in preview.products] == [
        f"{ISIN_A}:XET",
        f"{ISIN_B}:XET",
        f"{ISIN_A}:EAM",
    ]
