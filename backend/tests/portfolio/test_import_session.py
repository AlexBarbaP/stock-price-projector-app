"""Import session use cases with in-memory fakes (seam b): upload, preview, cancel, expiry."""

from dataclasses import replace
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from uuid import UUID

import pytest

from app.platform.clock import FixedClock
from app.platform.ids import SequentialIdGenerator
from app.portfolio.application.commands.import_session import (
    CancelImport,
    CreateImport,
    ShowImport,
)
from app.portfolio.application.errors import ImportNotFoundError, UnrecognisedFormatError
from app.portfolio.application.import_review import ImportReviewer
from app.portfolio.application.product_matcher import ProductMatcher
from app.portfolio.domain.errors import ImportExpiredError
from app.portfolio.domain.imports import (
    IgnoredRow,
    ImportFormat,
    ParsedProduct,
    ParsedRow,
    ParseResult,
    RowError,
    RowKind,
)
from app.portfolio.domain.transaction import TransactionSource
from app.shared_kernel import Currency, Money
from app.shared_kernel.isin import ISIN
from tests.portfolio.fakes import (
    FAKE_ISIN,
    FakeLookup,
    FakeParser,
    InMemoryImportedReferences,
    InMemoryImports,
    InMemoryLedgers,
    InMemoryMappings,
    tracked,
)
from tests.portfolio.import_builders import a_buy

START = datetime(2026, 11, 25, 9, 0, tzinfo=UTC)
EUR = Currency("EUR")
LINE = 2


CLEAN = ParseResult(rows=(a_buy(),), ignored=(IgnoredRow(3, "A cash sweep."),), errors=())
BROKEN = ParseResult(rows=(a_buy(),), ignored=(), errors=(RowError(7, "Bad number."),))


class Rig:
    def __init__(self, *parsers: FakeParser) -> None:
        self.clock = FixedClock(START)
        self.imports = InMemoryImports()
        self.lookup = FakeLookup(tracked(FAKE_ISIN, "XETR"))
        matcher = ImportReviewer(
            ProductMatcher(parsers, self.lookup, InMemoryMappings()),
            InMemoryImportedReferences(InMemoryLedgers()),
        )
        self.create = CreateImport(
            parsers, self.imports, self.clock, SequentialIdGenerator(), matcher
        )
        self.show = ShowImport(self.imports, self.clock, matcher)
        self.cancel = CancelImport(self.imports, self.clock)


def rig(result: ParseResult = CLEAN) -> Rig:
    return Rig(FakeParser(ImportFormat.DEGIRO_TRANSACTIONS, "FAKE-A", result))


async def test_rows_ignored_rows_and_counts_are_carried_into_the_preview():
    r = rig()

    preview = await r.create("a.csv", "FAKE-A body")

    assert preview.format is ImportFormat.DEGIRO_TRANSACTIONS
    assert preview.rows == CLEAN.rows
    assert preview.ignored == CLEAN.ignored
    assert (preview.row_count, preview.ignored_count, preview.error_count) == (1, 1, 0)
    assert preview.expires_at == START + timedelta(hours=24)
    assert preview.can_confirm is True
    assert await r.show(preview.import_id) == preview


async def test_row_errors_are_listed_and_block_confirm_with_a_reason():
    preview = await rig(BROKEN).create("a.csv", "FAKE-A body")

    assert preview.errors == BROKEN.errors
    assert preview.error_count == 1
    assert preview.can_confirm is False
    assert len(preview.reasons) == 1
    assert "1" in preview.reasons[0]


async def test_a_file_no_parser_claims_is_unrecognised_and_stores_nothing():
    r = rig()

    with pytest.raises(UnrecognisedFormatError):
        await r.create("a.csv", "something else")

    assert r.imports.count == 0


async def test_a_file_two_parsers_claim_is_unrecognised_and_stores_nothing():
    r = Rig(
        FakeParser(ImportFormat.DEGIRO_TRANSACTIONS, "FAKE", CLEAN),
        FakeParser(ImportFormat.IBKR_FLEX, "FAKE", CLEAN),
    )

    with pytest.raises(UnrecognisedFormatError):
        await r.create("a.csv", "FAKE body")

    assert r.imports.count == 0


async def test_the_raw_content_is_not_kept_with_the_import():
    r = rig()

    await r.create("a.csv", "FAKE-A secret-looking body")

    assert "secret-looking" not in repr(r.imports.stored())


async def test_cancel_removes_the_import():
    r = rig()
    preview = await r.create("a.csv", "FAKE-A body")

    await r.cancel(preview.import_id)

    assert r.imports.count == 0
    with pytest.raises(ImportNotFoundError):
        await r.show(preview.import_id)


async def test_an_unknown_import_is_not_found():
    with pytest.raises(ImportNotFoundError):
        await rig().show(UUID(int=99))


async def test_an_expired_import_refuses_show_and_cancel():
    r = rig()
    preview = await r.create("a.csv", "FAKE-A body")
    r.clock.advance(timedelta(hours=24))

    with pytest.raises(ImportExpiredError):
        await r.show(preview.import_id)
    with pytest.raises(ImportExpiredError):
        await r.cancel(preview.import_id)


async def test_an_import_is_live_just_before_its_expiry():
    r = rig()
    preview = await r.create("a.csv", "FAKE-A body")
    r.clock.advance(timedelta(hours=24) - timedelta(seconds=1))

    assert (await r.show(preview.import_id)).import_id == preview.import_id


async def test_creating_an_import_purges_the_expired_ones():
    r = rig()
    old = await r.create("a.csv", "FAKE-A body")
    r.clock.advance(timedelta(hours=25))

    fresh = await r.create("b.csv", "FAKE-A body")

    assert r.imports.ids() == [fresh.import_id]
    assert old.import_id not in r.imports.ids()


def _account_fee(currency: str, line: int) -> ParsedRow:
    money = Money(Decimal("2.50"), Currency(currency))
    return ParsedRow(
        kind=RowKind.FEE,
        trade_date=date(2026, 11, 20),
        product=None,
        quantity=None,
        price=None,
        amount=money,
        fees=Money.zero(Currency(currency)),
        fingerprint=f"fee-{line}",
        source=TransactionSource.DEGIRO_IMPORT,
        line=line,
    )


async def test_a_non_eur_account_fee_blocks_confirm_at_the_preview_naming_its_line():
    result = ParseResult(rows=(a_buy(), _account_fee("USD", 9)), ignored=(), errors=())

    preview = await rig(result).create("a.csv", "FAKE-A body")

    assert preview.can_confirm is False
    assert preview.reasons == ("Line 9: amounts in USD; only EUR amounts can be imported.",)


async def test_usd_fees_on_an_eur_product_trade_block_confirm_by_row():
    """A trade in EUR whose fees are in USD: the product is EUR, so only the row can say why."""
    usd_fees = replace(a_buy(), fees=Money(Decimal("1"), Currency("USD")), line=4)

    preview = await rig(ParseResult((usd_fees,), (), ())).create("a.csv", "FAKE-A body")

    assert preview.reasons == ("Line 4: amounts in USD; only EUR amounts can be imported.",)


async def test_the_rows_of_a_non_eur_product_are_covered_by_the_product_reason_alone():
    usd = Currency("USD")
    product = ParsedProduct("Fake US Fund", ISIN(FAKE_ISIN), "XET", usd)
    trade = replace(
        a_buy(),
        product=product,
        price=Money(Decimal("10"), usd),
        amount=Money(Decimal("35"), usd),
        fees=Money(Decimal("1"), EUR),
    )

    preview = await rig(ParseResult((trade,), (), ())).create("a.csv", "FAKE-A body")

    assert preview.reasons == ("Fake US Fund trades in USD; only EUR products can be imported.",)
