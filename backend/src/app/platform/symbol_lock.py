"""`SymbolLock` as a transaction-scoped Postgres advisory lock. The port is
`app.ports.symbol_lock.SymbolLock`."""

from collections.abc import Sequence

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.shared_kernel.symbol_id import SymbolId

__all__ = ["SqlSymbolLock"]


class SqlSymbolLock:
    """One instance serves one transaction (the session's)."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def acquire(self, symbol_id: SymbolId) -> None:
        await self._session.execute(
            text("SELECT pg_advisory_xact_lock(:key)"), {"key": _key(symbol_id)}
        )

    async def acquire_all(self, symbol_ids: Sequence[SymbolId]) -> None:
        """One statement; the keys are taken in ascending order (`WITH ORDINALITY` keeps the
        sorted array's order), so two multi-Symbol callers cannot deadlock each other."""
        keys = sorted({_key(s) for s in symbol_ids})
        if not keys:
            return
        await self._session.execute(
            text(
                "SELECT pg_advisory_xact_lock(k) FROM unnest(CAST(:keys AS bigint[]))"
                " WITH ORDINALITY AS t(k, n) ORDER BY n"
            ),
            {"keys": keys},
        )


def _key(symbol_id: SymbolId) -> int:
    """The low 63 bits of the UUID (random in a UUIDv7) as the advisory key."""
    return symbol_id.value.int & 0x7FFF_FFFF_FFFF_FFFF
