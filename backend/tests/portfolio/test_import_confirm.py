"""Duplicates and the all-or-nothing confirm with in-memory fakes (seam b)."""

from collections.abc import Sequence
from dataclasses import replace
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from uuid import UUID

import pytest

from app.platform.clock import FixedClock
from app.platform.ids import SequentialIdGenerator
from app.portfolio.application.api import TransactionsImported
from app.portfolio.application.commands.confirm_import import ConfirmImport
from app.portfolio.application.commands.import_session import (
    CreateImport,
    ImportPreview,
    ShowImport,
)
from app.portfolio.application.errors import ImportNotConfirmableError, ImportNotFoundError
from app.portfolio.application.import_review import ImportReviewer
from app.portfolio.application.product_matcher import ProductMatcher
from app.portfolio.domain.errors import ImportExpiredError
from app.portfolio.domain.imports import (
    ImportFormat,
    ParsedProduct,
    ParsedRow,
    ParseResult,
    RowError,
    RowKind,
    RowStatus,
)
from app.portfolio.domain.ledger import AccountLedger, SymbolLedger
from app.portfolio.domain.transaction import TransactionSource, TransactionType
from app.shared_kernel import Currency, Money, SymbolId
from app.shared_kernel.isin import ISIN
from tests.portfolio.fakes import (
    FakeCatalog,
    FakeLookup,
    InMemoryImportedReferences,
    InMemoryImports,
    InMemoryLedgers,
    InMemoryMappings,
    RecordingPublisher,
    SwappableParser,
    tracked,
)
from tests.support.symbol_lock import NoSymbolLock

START = datetime(2026, 11, 25, 9, 0, tzinfo=UTC)
EUR = Currency("EUR")
LINE = 2
ISIN_A = "ZZTEST000004"
ISIN_B = "ZZTEST000012"
SYMBOL_A = tracked(ISIN_A, "XETR", 1)
SYMBOL_B = tracked(ISIN_B, "XETR", 2)
DAY = date(2026, 11, 20)


def eur(amount: str) -> Money:
    return Money(Decimal(amount), EUR)


def trade(
    kind: RowKind,
    fp: str,
    quantity: str = "2",
    price: str = "10",
    isin: str = ISIN_A,
    on: date = DAY,
    fees: str = "1",
    currency: str = "EUR",
) -> ParsedRow:
    money = Currency(currency)
    return ParsedRow(
        kind=kind,
        trade_date=on,
        product=ParsedProduct(f"Fake {isin}", ISIN(isin), "XET", EUR),
        quantity=Decimal(quantity),
        price=Money(Decimal(price), money),
        amount=Money(Decimal(quantity) * Decimal(price), money),
        fees=Money(Decimal(fees), money),
        fingerprint=fp,
        source=TransactionSource.DEGIRO_IMPORT,
        line=LINE,
    )


def buy(
    fp: str, quantity: str = "2", price: str = "10", isin: str = ISIN_A, currency: str = "EUR"
) -> ParsedRow:
    return trade(RowKind.BUY, fp, quantity, price, isin=isin, currency=currency)


def sell(fp: str, quantity: str = "2", isin: str = ISIN_A, on: date = DAY) -> ParsedRow:
    return trade(RowKind.SELL, fp, quantity, isin=isin, on=on)


def account_fee(fp: str, amount: str = "2.50") -> ParsedRow:
    return ParsedRow(
        kind=RowKind.FEE,
        trade_date=DAY,
        product=None,
        quantity=None,
        price=None,
        amount=eur(amount),
        fees=eur("0"),
        fingerprint=fp,
        source=TransactionSource.DEGIRO_IMPORT,
        line=LINE,
    )


def dividend(fp: str, amount: str = "3.10") -> ParsedRow:
    return ParsedRow(
        kind=RowKind.DIVIDEND,
        trade_date=DAY,
        product=ParsedProduct(f"Fake {ISIN_A}", ISIN(ISIN_A), "XET", EUR),
        quantity=None,
        price=None,
        amount=eur(amount),
        fees=eur("0"),
        fingerprint=fp,
        source=TransactionSource.DEGIRO_IMPORT,
        line=LINE,
    )


class Rig:
    """One parser whose result each upload sets; the ledgers outlive the imports."""

    def __init__(
        self, ledgers: InMemoryLedgers | None = None, lookup: FakeLookup | None = None
    ) -> None:
        self.clock = FixedClock(START)
        self.imports = InMemoryImports()
        self.ledgers = ledgers or InMemoryLedgers()
        self.references = InMemoryImportedReferences(self.ledgers)
        self.publisher = RecordingPublisher()
        self.lock = NoSymbolLock()
        self.catalog = FakeCatalog(SYMBOL_A.symbol_id, SYMBOL_B.symbol_id)
        self.lookup = lookup or FakeLookup(SYMBOL_A, SYMBOL_B)
        self.parser = parser = SwappableParser()
        reviewer = ImportReviewer(
            ProductMatcher([parser], self.lookup, InMemoryMappings()), self.references
        )
        ids = SequentialIdGenerator()
        self.create = CreateImport([parser], self.imports, self.clock, ids, reviewer)
        self.show = ShowImport(self.imports, self.clock, reviewer)
        self.confirm = ConfirmImport(
            self.imports,
            reviewer,
            self.ledgers,
            self.catalog,
            self.publisher,
            self.clock,
            ids,
            self.lock,
        )

    async def upload(self, *rows: ParsedRow, errors: Sequence[RowError] = ()) -> ImportPreview:
        numbered = tuple(replace(row, line=n) for n, row in enumerate(rows, start=2))
        self.parser.result = ParseResult(numbered, (), tuple(errors))
        return await self.create("a.csv", "FAKE rows")

    def holding_shares(self, symbol: SymbolId) -> Decimal:
        return SymbolLedger(symbol, self.ledgers.transactions(symbol)).holding().shares


# Duplicates in the preview


async def test_rows_already_stored_show_as_duplicates_and_the_preview_counts_them():
    r = Rig()
    await r.confirm((await r.upload(buy("fp-1"))).import_id)

    preview = await r.upload(buy("fp-1"), buy("fp-2"), account_fee("fp-3"))

    assert preview.statuses == (RowStatus.DUPLICATE, RowStatus.NEW, RowStatus.NEW)
    assert (preview.new_count, preview.duplicate_count) == (2, 1)
    assert (preview.ignored_count, preview.error_count) == (0, 0)


async def test_duplicates_are_found_with_one_lookup_whatever_the_row_count():
    r = Rig()
    r.references.calls = 0

    await r.upload(*(buy(f"fp-{n}") for n in range(30)))

    assert r.references.calls == 1


async def test_a_fingerprint_repeated_inside_the_file_is_a_duplicate_of_its_first_row():
    preview = await Rig().upload(buy("fp-1"), buy("fp-1"))

    assert preview.statuses == (RowStatus.NEW, RowStatus.DUPLICATE)


async def test_the_same_fingerprint_from_another_source_is_not_a_duplicate():
    r = Rig()
    await r.confirm((await r.upload(buy("fp-1"))).import_id)
    other = replace(buy("fp-1"), source=TransactionSource.IBKR_IMPORT)
    r.parser.claim_as(ImportFormat.IBKR_FLEX)

    preview = await r.upload(other)

    assert preview.statuses == (RowStatus.NEW,)


# Confirm


async def test_confirm_writes_every_new_row_with_its_source_and_fingerprint():
    r = Rig()
    preview = await r.upload(
        buy("fp-1", quantity="3", price="20"), dividend("fp-2"), account_fee("fp-3")
    )

    result = await r.confirm(preview.import_id)

    assert (result.written, result.skipped) == (3, 0)
    (bought, paid) = r.ledgers.transactions(SYMBOL_A.symbol_id)
    assert (bought.type, bought.quantity, bought.price, bought.amount, bought.fees) == (
        TransactionType.BUY,
        Decimal(3),
        eur("20"),
        eur("60"),
        eur("1"),
    )
    assert (paid.type, paid.amount) == (TransactionType.DIVIDEND, eur("3.10"))
    (fee,) = r.ledgers.transactions(None)
    assert (fee.type, fee.symbol_id, fee.amount) == (TransactionType.FEE, None, eur("2.50"))
    written = [bought, paid, fee]
    assert {tx.source for tx in written} == {TransactionSource.DEGIRO_IMPORT}
    assert [tx.external_reference for tx in written] == ["fp-1", "fp-2", "fp-3"]


async def test_confirm_publishes_one_transactions_imported_event_and_deletes_the_import():
    r = Rig()
    preview = await r.upload(
        buy("fp-1", quantity="3"), buy("fp-2", isin=ISIN_B), account_fee("fp-3")
    )

    await r.confirm(preview.import_id)

    (event,) = r.publisher.events
    assert isinstance(event, TransactionsImported)
    assert event.import_id == preview.import_id
    assert event.source is TransactionSource.DEGIRO_IMPORT
    stored = {tx.transaction_id: tx for tx in r.ledgers.all_transactions()}
    assert [t.transaction_id for t in event.transactions] == list(stored)
    first = event.transactions[0]
    assert (first.type, first.symbol_id, first.trade_date, first.quantity) == (
        TransactionType.BUY,
        SYMBOL_A.symbol_id.value,
        DAY,
        Decimal(3),
    )
    assert (event.transactions[2].symbol_id, event.transactions[2].quantity) == (None, None)
    assert event.occurred_at == START
    assert r.imports.count == 0
    with pytest.raises(ImportNotFoundError):
        await r.show(preview.import_id)


async def test_confirm_skips_duplicates_and_counts_them():
    r = Rig()
    await r.confirm((await r.upload(buy("fp-1"), buy("fp-2"))).import_id)

    result = await r.confirm((await r.upload(buy("fp-2"), buy("fp-3"))).import_id)

    assert (result.written, result.skipped) == (1, 1)
    refs = [tx.external_reference for tx in r.ledgers.transactions(SYMBOL_A.symbol_id)]
    assert refs == ["fp-1", "fp-2", "fp-3"]


async def test_confirm_takes_the_lock_of_every_affected_symbol():
    r = Rig()
    preview = await r.upload(buy("fp-1"), buy("fp-2", isin=ISIN_B), account_fee("fp-3"))

    await r.confirm(preview.import_id)

    assert r.lock.acquired == [SYMBOL_A.symbol_id, SYMBOL_B.symbol_id]


async def test_an_import_whose_rows_are_all_duplicates_is_refused_and_publishes_nothing():
    r = Rig()
    await r.confirm((await r.upload(buy("fp-1"))).import_id)
    r.publisher.events.clear()
    again = await r.upload(buy("fp-1"))

    with pytest.raises(ImportNotConfirmableError) as refused:
        await r.confirm(again.import_id)

    assert refused.value.reasons == ("Nothing new to import.",)
    assert r.publisher.events == []
    assert r.imports.count == 1


async def test_rows_out_of_date_order_in_the_file_are_checked_as_a_whole():
    r = Rig()
    preview = await r.upload(
        sell("fp-2", quantity="2", on=DAY + timedelta(days=1)), buy("fp-1", quantity="2")
    )

    await r.confirm(preview.import_id)

    assert r.holding_shares(SYMBOL_A.symbol_id) == 0


# Refusals: nothing written


async def test_confirm_is_refused_with_the_reasons_while_the_import_cannot_be_confirmed():
    r = Rig()
    preview = await r.upload(buy("fp-1"), errors=[RowError(4, "Bad number.")])

    with pytest.raises(ImportNotConfirmableError) as refused:
        await r.confirm(preview.import_id)

    assert refused.value.reasons == preview.reasons
    assert r.ledgers.all_transactions() == []
    assert r.publisher.events == []
    assert r.imports.count == 1


async def test_confirm_is_refused_while_a_product_is_unmatched():
    r = Rig(lookup=FakeLookup())
    preview = await r.upload(buy("fp-1", isin="ZZTEST000020"))

    with pytest.raises(ImportNotConfirmableError) as refused:
        await r.confirm(preview.import_id)

    assert "ZZTEST000020" in refused.value.reasons[0]
    assert r.ledgers.all_transactions() == []


async def test_a_sell_below_zero_refuses_the_whole_confirm_and_names_the_row():
    r = Rig()
    preview = await r.upload(
        buy("fp-1", isin=ISIN_B),
        buy("fp-2", quantity="1"),
        sell("fp-3", quantity="5", on=DAY + timedelta(days=2)),
        account_fee("fp-4"),
    )

    with pytest.raises(ImportNotConfirmableError) as refused:
        await r.confirm(preview.import_id)

    assert refused.value.rows == (3,)
    assert "Line 4" in refused.value.reasons[0]
    assert r.ledgers.all_transactions() == []
    assert r.publisher.events == []
    assert r.imports.count == 1


async def test_every_broken_ledger_is_named_not_only_the_first():
    r = Rig()
    preview = await r.upload(sell("fp-1"), sell("fp-2", isin=ISIN_B))

    with pytest.raises(ImportNotConfirmableError) as refused:
        await r.confirm(preview.import_id)

    assert refused.value.rows == (1, 2)


async def test_a_row_breaking_a_transaction_rule_refuses_the_confirm_and_names_it():
    r = Rig()
    broken = buy("  ")  # a blank fingerprint: only the Transaction refuses it
    preview = await r.upload(buy("fp-1"), broken)

    with pytest.raises(ImportNotConfirmableError) as refused:
        await r.confirm(preview.import_id)

    assert refused.value.rows == (2,)
    assert "Line 3" in refused.value.reasons[0]
    assert r.ledgers.all_transactions() == []


async def test_a_row_with_money_outside_eur_is_refused_even_for_an_eur_product():
    r = Rig()
    preview = await r.upload(buy("fp-1", currency="USD"))
    assert preview.can_confirm is False  # said at the preview, not only at confirm

    with pytest.raises(ImportNotConfirmableError) as refused:
        await r.confirm(preview.import_id)

    assert refused.value.reasons == preview.reasons
    assert "Line 2" in refused.value.reasons[0]
    assert r.ledgers.all_transactions() == []


async def test_a_row_breaking_a_transaction_rule_does_not_hide_the_ledger_refusals():
    r = Rig()
    preview = await r.upload(buy("  "), sell("fp-2", isin=ISIN_B))

    with pytest.raises(ImportNotConfirmableError) as refused:
        await r.confirm(preview.import_id)

    assert refused.value.rows == (1, 2)
    assert [reason.split(" (")[0] for reason in refused.value.reasons] == ["Line 2", "Line 3"]
    assert r.ledgers.all_transactions() == []


async def test_a_symbol_removed_since_the_match_refuses_the_confirm():
    r = Rig()
    preview = await r.upload(buy("fp-1"))
    r.catalog.untrack(SYMBOL_A.symbol_id)

    with pytest.raises(ImportNotConfirmableError):
        await r.confirm(preview.import_id)

    assert r.ledgers.all_transactions() == []


async def test_every_refusal_reason_names_its_rows():
    r = Rig()
    preview = await r.upload(buy("fp-1"), buy("fp-2"), buy("fp-3"), sell("fp-4", isin=ISIN_B))
    r.catalog.untrack(SYMBOL_A.symbol_id)

    with pytest.raises(ImportNotConfirmableError) as refused:
        await r.confirm(preview.import_id)

    assert refused.value.rows == (1, 2, 3, 4)
    untracked, below_zero = refused.value.reasons
    assert untracked.startswith("Line 2 (buy Fake ZZTEST000004 on 2026-11-20) and 2 more row(s):")
    assert below_zero.startswith("Line 5 (sell Fake ZZTEST000012 on 2026-11-20):")


async def test_an_expired_or_unknown_import_cannot_be_confirmed():
    r = Rig()
    preview = await r.upload(buy("fp-1"))
    r.clock.advance(timedelta(hours=24))

    with pytest.raises(ImportExpiredError):
        await r.confirm(preview.import_id)
    with pytest.raises(ImportNotFoundError):
        await r.confirm(UUID(int=999))


class FailingLedgers(InMemoryLedgers):
    """Writes the first ledger of a batch, then fails: a fault in the middle of confirm."""

    async def save_all(self, ledgers: Sequence[SymbolLedger | AccountLedger]) -> None:
        await self.save(ledgers[0])
        raise RuntimeError("injected fault")


async def test_a_fault_after_some_rows_are_written_propagates_and_nothing_else_happens():
    r = Rig(FailingLedgers())
    preview = await r.upload(buy("fp-1"), buy("fp-2", isin=ISIN_B))

    with pytest.raises(RuntimeError, match="injected fault"):
        await r.confirm(preview.import_id)

    # The unit of work (the request's transaction) rolls the partial write back; the use case
    # neither publishes nor deletes the import, so nothing after the fault commits.
    assert r.publisher.events == []
    assert r.imports.count == 1
