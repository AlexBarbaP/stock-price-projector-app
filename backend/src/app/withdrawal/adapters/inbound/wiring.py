"""Builds the withdrawal use cases that read other modules, for HTTP and event handlers."""

from collections.abc import Callable

from sqlalchemy.ext.asyncio import AsyncSession

from app.marketdata.application.api import MarketdataApi
from app.platform.events.outbox import OutboxEventPublisher
from app.portfolio.application.api import PortfolioApi
from app.ports.ids import IdGenerator
from app.shared_kernel.clock import Clock
from app.valuation.application.api import ValuationApi
from app.withdrawal.adapters.outbound.database import SCHEMA
from app.withdrawal.adapters.outbound.gbm_simulator import ValuationGbmSimulator
from app.withdrawal.adapters.outbound.longevity_cache import InProcessLongevityCache
from app.withdrawal.adapters.outbound.plan_month_announcements import SqlPlanMonthAnnouncements
from app.withdrawal.adapters.outbound.plan_snapshots import SqlPlanSnapshotRepository
from app.withdrawal.adapters.outbound.portfolio_reader import PortfolioApiReader
from app.withdrawal.adapters.outbound.price_history import MarketdataPriceHistory
from app.withdrawal.adapters.outbound.stores import (
    SqlWithdrawalSettingsRepository,
    SqlWithdrawalYearRepository,
)
from app.withdrawal.adapters.outbound.valuation_reader import ValuationApiReader
from app.withdrawal.application.ports.outbound.longevity_cache import LongevityCache
from app.withdrawal.application.ports.outbound.repositories import WithdrawalYearReader
from app.withdrawal.application.project_longevity import ProjectLongevity
from app.withdrawal.application.recalculate_daily_plan import RecalculateDailyPlan
from app.withdrawal.application.recalculate_plan import RecalculatePlan

LONGEVITY_CACHE = InProcessLongevityCache()
"""The process's one Longevity cache, shared by HTTP and the Lifetime snapshot handler."""


def build_recalculate(
    session: AsyncSession,
    portfolio: PortfolioApi,
    valuation: ValuationApi,
    clock: Clock,
    ids: IdGenerator,
    on_commit: Callable[[], None],
) -> RecalculatePlan:
    return RecalculatePlan(
        SqlWithdrawalYearRepository(session),
        SqlWithdrawalSettingsRepository(session),
        PortfolioApiReader(portfolio),
        ValuationApiReader(valuation),
        SqlPlanSnapshotRepository(session),
        OutboxEventPublisher(session, SCHEMA, on_commit),
        clock,
        ids,
    )


def build_daily_plan(
    session: AsyncSession,
    portfolio: PortfolioApi,
    valuation: ValuationApi,
    clock: Clock,
    ids: IdGenerator,
    on_commit: Callable[[], None],
) -> RecalculateDailyPlan:
    snapshots = SqlPlanSnapshotRepository(session)
    return RecalculateDailyPlan(
        build_recalculate(session, portfolio, valuation, clock, ids, on_commit),
        snapshots,
        snapshots,
        SqlPlanMonthAnnouncements(session),
        OutboxEventPublisher(session, SCHEMA, on_commit),
        clock,
        ids,
    )


def project_longevity(
    years: WithdrawalYearReader,
    portfolio: PortfolioApi,
    marketdata: MarketdataApi,
    valuation: ValuationApi,
    clock: Clock,
    cache: LongevityCache = LONGEVITY_CACHE,
) -> ProjectLongevity:
    return ProjectLongevity(
        years,
        PortfolioApiReader(portfolio),
        MarketdataPriceHistory(marketdata),
        ValuationGbmSimulator(valuation),
        cache,
        clock,
    )
