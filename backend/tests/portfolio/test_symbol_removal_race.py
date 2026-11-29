"""Recording for a Symbol and removing it never interleave (real Postgres, two transactions)."""

import asyncio
from collections.abc import Mapping, Sequence
from datetime import UTC, date, datetime
from decimal import Decimal

import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker

from app.marketdata.adapters.outbound.prices import SqlPriceStore
from app.marketdata.adapters.outbound.quotes import SqlQuoteStore
from app.marketdata.adapters.outbound.symbols import SqlSymbolRepository
from app.marketdata.application.commands.remove_symbol import RemoveSymbol
from app.marketdata.application.errors import SymbolInUseError
from app.platform.clock import FixedClock
from app.platform.events.outbox import OutboxEventPublisher
from app.platform.ids import SequentialIdGenerator
from app.platform.symbol_lock import SqlSymbolLock
from app.portfolio.adapters.outbound.ledgers import SqlLedgerRepository
from app.portfolio.adapters.outbound.symbol_references import SqlSymbolReferences
from app.portfolio.application.commands.record_transaction import (
    RecordTransaction,
    RecordTransactionCommand,
)
from app.portfolio.application.ports.outbound.symbol_catalog import CatalogSymbol
from app.portfolio.domain.transaction import TransactionType
from app.shared_kernel import SymbolId
from tests.portfolio.builders import SYMBOL
from tests.portfolio.conftest import add_tracked_symbol
from tests.portfolio.fakes import FakeCatalog

Sessions = async_sessionmaker[AsyncSession]
NOW = FixedClock(datetime(2026, 11, 24, 9, 30, tzinfo=UTC))


class _PausingCatalog:
    """Says the Symbol is tracked, then holds the recording until released."""

    def __init__(self) -> None:
        self.checked = asyncio.Event()
        self.release = asyncio.Event()
        self._inner = FakeCatalog(SYMBOL)

    async def summaries(self, symbol_ids: Sequence[SymbolId]) -> Mapping[SymbolId, CatalogSymbol]:
        found = await self._inner.summaries(symbol_ids)
        self.checked.set()
        await self.release.wait()
        return found


class _Usage:
    """What marketdata's `SymbolUsage` does: ask portfolio in a transaction of its own."""

    def __init__(self, sessions: Sessions) -> None:
        self._sessions = sessions

    async def in_use(self, symbol_id: SymbolId) -> bool:
        async with self._sessions() as session, session.begin():
            return await SqlSymbolReferences(session).any_for(symbol_id)


async def _record(sessions: Sessions, catalog: _PausingCatalog) -> None:
    async with sessions() as session, session.begin():
        await RecordTransaction(
            SqlLedgerRepository(session, NOW),
            catalog,
            OutboxEventPublisher(session, "portfolio"),
            NOW,
            SequentialIdGenerator(),
            SqlSymbolLock(session),
        )(
            RecordTransactionCommand(
                type=TransactionType.BUY,
                trade_date=date(2026, 1, 5),
                symbol_id=SYMBOL,
                quantity=Decimal(1),
                price=Decimal(10),
            )
        )


async def _remove(sessions: Sessions) -> None:
    async with sessions() as session, session.begin():
        await RemoveSymbol(
            SqlSymbolRepository(session),
            SqlPriceStore(session),
            SqlQuoteStore(session),
            OutboxEventPublisher(session, "marketdata"),
            NOW,
            SequentialIdGenerator(),
            _Usage(sessions),
            SqlSymbolLock(session),
        )(SYMBOL)


async def _counts(sessions: Sessions) -> tuple[int, int]:
    async with sessions() as session:
        symbols = await session.scalar(text("SELECT count(*) FROM marketdata.symbol"))
        transactions = await session.scalar(text("SELECT count(*) FROM portfolio.transaction"))
    return int(symbols or 0), int(transactions or 0)


async def test_a_removal_racing_a_recording_is_refused_and_leaves_no_orphan(
    sessions: Sessions, portfolio_engine: AsyncEngine
):
    await add_tracked_symbol(portfolio_engine)
    catalog = _PausingCatalog()
    recording = asyncio.create_task(_record(sessions, catalog))
    await asyncio.wait_for(catalog.checked.wait(), 10)
    removal = asyncio.create_task(_remove(sessions))
    await asyncio.sleep(0.5)  # the removal must be waiting on the Symbol, not finished
    assert not removal.done()
    catalog.release.set()

    await recording
    with pytest.raises(SymbolInUseError):
        await removal

    assert await _counts(sessions) == (1, 1)
