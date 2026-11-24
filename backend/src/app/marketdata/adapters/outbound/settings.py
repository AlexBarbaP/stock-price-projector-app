"""SQLAlchemy `MarketDataSettingsRepository` (and reader) on the caller's session."""

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.marketdata.adapters.outbound.tables import MarketDataSettingsRow
from app.marketdata.domain.settings import DEFAULT_SETTINGS, MarketDataSettings


class SqlMarketDataSettingsRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def get(self) -> MarketDataSettings:
        row = (await self._session.execute(select(MarketDataSettingsRow))).scalar_one_or_none()
        if row is None:
            return DEFAULT_SETTINGS
        return MarketDataSettings(row.min_quote_interval_minutes, row.job_time)

    async def save(self, settings: MarketDataSettings) -> None:
        values = {
            "min_quote_interval_minutes": settings.min_quote_interval_minutes,
            "job_time": settings.job_time,
        }
        stmt = insert(MarketDataSettingsRow).values(id=True, **values)
        await self._session.execute(
            stmt.on_conflict_do_update(index_elements=[MarketDataSettingsRow.id], set_=values)
        )
