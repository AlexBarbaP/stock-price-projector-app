"""HTTP adapter of the marketdata module: the Market data settings."""

from datetime import time
from typing import Annotated

from fastapi import APIRouter, BackgroundTasks, Depends, Request
from pydantic import BaseModel, Field

from app.marketdata.adapters.outbound.settings import SqlMarketDataSettingsRepository
from app.marketdata.application.commands.update_settings import UpdateMarketDataSettings
from app.marketdata.application.queries.get_settings import GetMarketDataSettings
from app.marketdata.domain.settings import (
    MAX_INTERVAL_MINUTES,
    MIN_INTERVAL_MINUTES,
    MarketDataSettings,
)
from app.platform.database import DbSession
from app.platform.problems import ValidationProblem

# Needs a session: mounted on `api_v1`, which carries `require_session`.
router = APIRouter(prefix="/settings/market-data", tags=["settings"])

_JOB_TIME = r"^([01]\d|2[0-3]):[0-5]\d$"


class MarketDataSettingsBody(BaseModel):
    min_quote_interval_minutes: int = Field(ge=MIN_INTERVAL_MINUTES, le=MAX_INTERVAL_MINUTES)
    """Minutes that must pass before a Symbol's quote is fetched again."""
    job_time: str = Field(pattern=_JOB_TIME)
    """`HH:MM` in Europe/Amsterdam: when the daily price job runs."""

    @classmethod
    def of(cls, settings: MarketDataSettings) -> MarketDataSettingsBody:
        return cls(
            min_quote_interval_minutes=settings.min_quote_interval_minutes,
            job_time=settings.job_time.strftime("%H:%M"),
        )

    def to_settings(self) -> MarketDataSettings:
        return MarketDataSettings(
            self.min_quote_interval_minutes, time.fromisoformat(self.job_time)
        )


def _get(session: DbSession) -> GetMarketDataSettings:
    return GetMarketDataSettings(SqlMarketDataSettingsRepository(session))


def _update(session: DbSession) -> UpdateMarketDataSettings:
    return UpdateMarketDataSettings(SqlMarketDataSettingsRepository(session))


@router.get("")
async def get_market_data_settings(
    query: Annotated[GetMarketDataSettings, Depends(_get)],
) -> MarketDataSettingsBody:
    return MarketDataSettingsBody.of(await query())


@router.put(
    "",
    responses={422: {"model": ValidationProblem, "description": "Invalid interval or job time"}},
)
async def update_market_data_settings(
    body: MarketDataSettingsBody,
    command: Annotated[UpdateMarketDataSettings, Depends(_update)],
    request: Request,
    background: BackgroundTasks,
) -> MarketDataSettingsBody:
    settings = await command(body.to_settings())
    # A background task runs after the request's transaction committed (`DbSession` is
    # function-scoped), so the daily job never moves to a time that was rolled back.
    background.add_task(request.app.state.market_data_scheduler.reschedule, settings.job_time)
    return MarketDataSettingsBody.of(settings)
