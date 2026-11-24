"""ListTransactions at the use-case seam: one Symbol catalog call per page."""

from collections.abc import Mapping, Sequence
from datetime import date
from decimal import Decimal
from uuid import UUID

from app.marketdata.application.api import SymbolSummary
from app.portfolio.application.queries.list_transactions import ListTransactions
from app.portfolio.application.queries.views import TransactionFilters, TransactionRow
from app.portfolio.domain.transaction import TransactionSource, TransactionType
from app.shared_kernel import DateRange, SymbolId
from tests.portfolio.fakes import FakeCatalog

SYMBOLS = [SymbolId(UUID(f"00000000-0000-7000-8000-00000000000{n}")) for n in range(1, 6)]


class CountingCatalog:
    def __init__(self, inner: FakeCatalog) -> None:
        self._inner = inner
        self.calls: list[list[SymbolId]] = []

    async def summaries(self, symbol_ids: Sequence[SymbolId]) -> Mapping[SymbolId, SymbolSummary]:
        self.calls.append(list(symbol_ids))
        return await self._inner.summaries(symbol_ids)


class FixedReader:
    def __init__(self, rows: list[TransactionRow]) -> None:
        self._rows = rows

    async def list(
        self, filters: TransactionFilters, after: tuple[date, UUID] | None, limit: int
    ) -> list[TransactionRow]:
        return self._rows[:limit]

    async def cash_flows(self, period: DateRange | None) -> list[TransactionRow]:
        raise NotImplementedError

    async def all_ledger_rows(self) -> list[TransactionRow]:
        raise NotImplementedError

    async def ledger_rows(self, symbol_id: SymbolId) -> list[TransactionRow]:
        raise NotImplementedError


def _row(n: int, symbol_id: SymbolId | None) -> TransactionRow:
    return TransactionRow(
        id=UUID(int=n),
        type=TransactionType.BUY,
        trade_date=date(2026, 1, 5),
        symbol_id=None if symbol_id is None else symbol_id.value,
        symbol_name=None,
        ticker=None,
        quantity=Decimal("1.000000"),
        price=Decimal("10.0000"),
        amount=Decimal("10.00"),
        fees=Decimal("0.00"),
        source=TransactionSource.MANUAL,
        external_reference=None,
    )


async def test_a_page_asks_the_catalog_once_for_all_its_distinct_symbols():
    rows = [_row(n, SYMBOLS[n % 5]) for n in range(20)]
    catalog = CountingCatalog(FakeCatalog(*SYMBOLS))

    page = await ListTransactions(FixedReader(rows), catalog)(
        TransactionFilters(), cursor=None, limit=20
    )

    assert len(catalog.calls) == 1
    assert set(catalog.calls[0]) == set(SYMBOLS)
    assert len(catalog.calls[0]) == 5
    assert all(item.symbol_name == "Fake World Fund" for item in page.items)


async def test_a_page_without_symbols_does_not_ask_the_catalog():
    catalog = CountingCatalog(FakeCatalog())

    await ListTransactions(FixedReader([_row(1, None)]), catalog)(
        TransactionFilters(), cursor=None, limit=5
    )

    assert catalog.calls == []
