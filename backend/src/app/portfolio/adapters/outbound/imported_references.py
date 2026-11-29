"""SQLAlchemy `ImportedReferences` on the caller's session."""

from collections.abc import Mapping, Sequence
from datetime import datetime
from typing import cast

from sqlalchemy import Table, Text, bindparam, func, select
from sqlalchemy import cast as sql_cast
from sqlalchemy.dialects.postgresql import ARRAY
from sqlalchemy.ext.asyncio import AsyncSession

from app.portfolio.adapters.outbound.tables import TransactionTable
from app.portfolio.domain.transaction import TransactionSource

_TRANSACTIONS = cast("Table", TransactionTable.__table__)


class SqlImportedReferences:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def existing(
        self, references: Sequence[tuple[TransactionSource, str]]
    ) -> Mapping[tuple[TransactionSource, str], datetime | None]:
        """One query whatever the count: the pairs travel as two array parameters, joined
        unnested (an IN-list binds two parameters a pair and breaks Postgres's limit)."""
        if not references:
            return {}
        asked = (
            func.unnest(
                sql_cast(bindparam("sources"), ARRAY(Text)),
                sql_cast(bindparam("references"), ARRAY(Text)),
            )
            .table_valued("source", "external_reference")
            .render_derived(name="asked")
        )
        t = _TRANSACTIONS.c
        rows = await self._session.execute(
            select(t.source, t.external_reference, t.recorded_at).join(
                asked,
                (asked.c.source == t.source) & (asked.c.external_reference == t.external_reference),
            ),
            {
                "sources": [source.value for source, _ in references],
                "references": [ref for _, ref in references],
            },
        )
        return {
            (TransactionSource(source), ref): recorded_at for source, ref, recorded_at in rows.all()
        }
