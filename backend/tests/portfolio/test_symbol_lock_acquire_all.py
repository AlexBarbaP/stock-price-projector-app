"""`SqlSymbolLock.acquire_all` on real Postgres: held until the transaction ends, per Symbol."""

from uuid import UUID

import pytest
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.platform.symbol_lock import SqlSymbolLock
from app.shared_kernel import SymbolId

S1, S2, S3 = (SymbolId(UUID(f"00000000-0000-7000-8000-{n:012d}")) for n in (1, 2, 3))


async def _try(session: AsyncSession, *symbols: SymbolId) -> None:
    """Acquire with a short wait, so a held lock shows as an error instead of a hang."""
    await session.execute(text("SET LOCAL lock_timeout = '300ms'"))
    await SqlSymbolLock(session).acquire_all(list(symbols))


async def test_a_symbol_held_by_one_transaction_blocks_another_asking_for_it(
    sessions: async_sessionmaker[AsyncSession],
):
    async with sessions() as holder, holder.begin():
        await SqlSymbolLock(holder).acquire_all([S1, S2])

        with pytest.raises(DBAPIError, match="lock timeout"):
            async with sessions() as other, other.begin():
                await _try(other, S3, S2)  # S3 is free but S2 is held: the whole call waits

        async with sessions() as disjoint, disjoint.begin():
            await _try(disjoint, S3)  # nothing shared: no wait

    async with sessions() as after, after.begin():
        await _try(after, S2, S1)  # released at commit, whatever the order asked


async def test_acquiring_no_symbols_takes_nothing(sessions: async_sessionmaker[AsyncSession]):
    async with sessions() as holder, holder.begin():
        await SqlSymbolLock(holder).acquire_all([S1])
        async with sessions() as other, other.begin():
            await _try(other)
