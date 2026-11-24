"""`SymbolLock` as a transaction-scoped Postgres advisory lock. The port is
`app.ports.symbol_lock.SymbolLock`."""

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.shared_kernel.symbol_id import SymbolId

__all__ = ["SqlSymbolLock"]


class SqlSymbolLock:
    """One instance serves one transaction (the session's)."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def acquire(self, symbol_id: SymbolId) -> None:
        # The low 63 bits of the UUID (random in a UUIDv7) as the advisory key.
        key = symbol_id.value.int & 0x7FFF_FFFF_FFFF_FFFF
        await self._session.execute(text("SELECT pg_advisory_xact_lock(:key)"), {"key": key})
