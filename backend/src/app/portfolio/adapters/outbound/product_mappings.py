"""SQLAlchemy `ProductMappingRepository` on the caller's session. Never commits."""

from collections.abc import Mapping, Sequence

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.portfolio.adapters.outbound.tables import ProductMappingTable
from app.portfolio.domain.imports import ImportProduct
from app.portfolio.domain.product_matching import ProductMapping
from app.shared_kernel.symbol_id import SymbolId


class SqlProductMappingRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def remembered(self, items: Sequence[ImportProduct]) -> Mapping[str, SymbolId]:
        if not items:
            return {}
        rows = await self._session.scalars(
            select(ProductMappingTable).where(
                ProductMappingTable.isin.in_({i.product.isin.value for i in items})
            )
        )
        stored = {(r.source, r.isin, r.exchange_code): SymbolId(r.symbol_id) for r in rows}
        return {
            i.product_key: stored[key]
            for i in items
            if (key := (i.source.value, i.product.isin.value, i.product.exchange_code)) in stored
        }

    async def save(self, mapping: ProductMapping) -> None:
        stmt = insert(ProductMappingTable).values(
            source=mapping.source.value,
            isin=mapping.isin,
            exchange_code=mapping.exchange_code,
            symbol_id=mapping.symbol_id.value,
        )
        await self._session.execute(
            stmt.on_conflict_do_update(
                index_elements=["source", "isin", "exchange_code"],
                set_={"symbol_id": stmt.excluded.symbol_id},
            )
        )
