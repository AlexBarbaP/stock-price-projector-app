"""Builds the withdrawal use cases that read other modules, for HTTP and event handlers."""

from collections.abc import Callable

from sqlalchemy.ext.asyncio import AsyncSession

from app.platform.events.outbox import OutboxEventPublisher
from app.portfolio.application.api import PortfolioApi
from app.ports.ids import IdGenerator
from app.shared_kernel.clock import Clock
from app.valuation.application.api import ValuationApi
from app.withdrawal.adapters.outbound.database import SCHEMA
from app.withdrawal.adapters.outbound.plan_snapshots import SqlPlanSnapshotRepository
from app.withdrawal.adapters.outbound.portfolio_reader import PortfolioApiReader
from app.withdrawal.adapters.outbound.stores import (
    SqlWithdrawalSettingsRepository,
    SqlWithdrawalYearRepository,
)
from app.withdrawal.adapters.outbound.valuation_reader import ValuationApiReader
from app.withdrawal.application.recalculate_plan import RecalculatePlan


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
