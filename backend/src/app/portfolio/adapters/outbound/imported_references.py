"""SQLAlchemy `ImportedReferences` on the caller's session."""

from collections.abc import Sequence
from typing import cast

from sqlalchemy import Table, select, tuple_
from sqlalchemy.ext.asyncio import AsyncSession

from app.portfolio.adapters.outbound.tables import TransactionTable
from app.portfolio.domain.transaction import TransactionSource

_TRANSACTIONS = cast("Table", TransactionTable.__table__)


class SqlImportedReferences:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def existing(
        self, references: Sequence[tuple[TransactionSource, str]]
    ) -> frozenset[tuple[TransactionSource, str]]:
        """One query with an IN-list of (source, external reference) pairs."""
        if not references:
            return frozenset()
        pairs = [(source.value, ref) for source, ref in references]
        rows = await self._session.execute(
            select(_TRANSACTIONS.c.source, _TRANSACTIONS.c.external_reference).where(
                tuple_(_TRANSACTIONS.c.source, _TRANSACTIONS.c.external_reference).in_(pairs)
            )
        )
        return frozenset((TransactionSource(source), ref) for source, ref in rows.all())
