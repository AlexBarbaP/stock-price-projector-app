from collections.abc import AsyncGenerator, Callable
from contextlib import asynccontextmanager
from datetime import timedelta
from typing import Any
from uuid import UUID

from fastapi import APIRouter, Depends, FastAPI
from fastapi.routing import APIRoute
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.identity.adapters.inbound.http import public_router as identity_public_router
from app.identity.adapters.inbound.http import require_session
from app.identity.adapters.inbound.http import session_router as identity_session_router
from app.identity.adapters.inbound.lifespan import purge_expired_sessions
from app.identity.adapters.outbound.password_hasher import Argon2idPasswordHasher
from app.marketdata.adapters.inbound.api import SqlMarketdataApi
from app.marketdata.adapters.inbound.events import subscriptions as marketdata_subscriptions
from app.marketdata.adapters.inbound.http import router as marketdata_router
from app.marketdata.adapters.inbound.scheduler import MarketDataScheduler
from app.marketdata.adapters.inbound.settings_http import router as marketdata_settings_router
from app.marketdata.adapters.outbound.fake_provider import FakeMarketDataProvider
from app.marketdata.adapters.outbound.provider_notices import OutboxProviderNotices
from app.marketdata.adapters.outbound.request_budget import SqlRequestBudget
from app.marketdata.adapters.outbound.resilience import Resilience
from app.marketdata.adapters.outbound.yahoo import YahooMarketDataProvider
from app.marketdata.application.api import MarketdataApi
from app.marketdata.application.ports.outbound.market_data_provider import MarketDataProvider
from app.notifications.adapters.inbound.api import SqlNotificationsApi
from app.notifications.adapters.inbound.events import subscriptions as notifications_subscriptions
from app.notifications.adapters.inbound.http import router as notifications_router
from app.platform.clock import SystemClock
from app.platform.compute import ThreadComputeExecutor
from app.platform.database import create_engine, create_session_factory
from app.platform.errors import ErrorReporter
from app.platform.events.dispatcher import Dispatcher
from app.platform.ids import Uuid7Generator
from app.platform.logging import configure_logging
from app.platform.middleware import CorrelationIdMiddleware
from app.platform.problems import ProblemDetails, register_problem_handlers
from app.platform.settings import Settings, load_settings
from app.platform.system import health_router, system_router
from app.platform.tokens import SecretsTokenGenerator
from app.portfolio.adapters.inbound.api import SqlPortfolioApi
from app.portfolio.adapters.inbound.holdings_http import router as holdings_router
from app.portfolio.adapters.inbound.http import router as portfolio_router
from app.portfolio.adapters.inbound.imports_http import router as imports_router
from app.portfolio.adapters.inbound.performance_http import router as performance_router
from app.portfolio.adapters.outbound.degiro_account import DegiroAccountParser
from app.portfolio.adapters.outbound.degiro_transactions import DegiroTransactionsParser
from app.portfolio.adapters.outbound.ibkr_flex_parser import IbkrFlexParser
from app.ports.events import Subscription
from app.ports.ids import IdGenerator
from app.shared_kernel.clock import Clock
from app.taxation.adapters.inbound.events import subscriptions as taxation_subscriptions
from app.taxation.adapters.inbound.http import router as box3_router
from app.valuation.adapters.inbound.api import SqlValuationApi
from app.valuation.adapters.inbound.events import subscriptions as valuation_subscriptions
from app.valuation.adapters.inbound.http import router as valuation_router
from app.valuation.adapters.inbound.settings_http import router as valuation_settings_router
from app.withdrawal.adapters.inbound.events import subscriptions as withdrawal_subscriptions
from app.withdrawal.adapters.inbound.http import router as withdrawal_router
from app.withdrawal.adapters.inbound.longevity_http import router as withdrawal_longevity_router
from app.withdrawal.adapters.outbound.longevity_cache import InProcessLongevityCache


def _operation_id(route: APIRoute) -> str:
    """Stable operation IDs: the route function name in camelCase, e.g. getSystemStatus."""
    head, *rest = route.name.split("_")
    return head + "".join(w.title() for w in rest)


def _public_v1() -> APIRouter:
    """Routes reachable without a session: only the identity module's `PUBLIC_OPERATIONS`."""
    router = APIRouter(prefix="/api/v1")
    router.include_router(identity_public_router)
    return router


def api_v1_router(*routers: APIRouter) -> APIRouter:
    """`/api/v1` with `require_session`: every router mounted here needs a live session.

    Protection is the default; a route is public only on `_public_v1`.
    """
    router = APIRouter(
        prefix="/api/v1",
        dependencies=[Depends(require_session)],
        responses={401: {"model": ProblemDetails, "description": "No live session"}},
    )
    for r in routers:
        router.include_router(r)
    return router


def collected_event_publishers() -> list[str]:
    """Modules whose schema has event tables (`create_event_tables`); the dispatcher reads their
    outboxes. A module adds itself here with the migration that creates its tables."""
    return ["marketdata", "notifications", "portfolio", "taxation", "valuation", "withdrawal"]


def collected_event_subscriptions(
    queue_backfill: Callable[[UUID], None],
    marketdata: MarketdataApi,
    app_state: Any,
) -> list[Subscription[Any]]:
    """Every module's `subscriptions()` from its `adapters/inbound/events.py`.

    `app_state` is read when a handler runs (the portfolio and valuation interfaces, the
    dispatcher's wake-up), since those are built after the dispatcher."""
    return [
        *marketdata_subscriptions(queue_backfill),
        *notifications_subscriptions(marketdata),
        *taxation_subscriptions(),
        *valuation_subscriptions(
            marketdata,
            failures=lambda: app_state.error_reporter,
            ids=app_state.ids,
            on_commit=lambda: app_state.dispatcher.wake(),
            compute=app_state.compute,
        ),
        *withdrawal_subscriptions(
            lambda: app_state.portfolio_api,
            lambda: app_state.valuation_api,
            lambda: app_state.marketdata_api,
            lambda: app_state.longevity_cache,
            app_state.ids,
            lambda: app_state.dispatcher.wake(),
            app_state.compute,
        ),
    ]


def create_app(
    settings: Settings | None = None,
    clock: Clock | None = None,
    *,
    event_publishers: list[str] | None = None,
    event_subscriptions: list[Subscription[Any]] | None = None,
    market_data_provider: MarketDataProvider | None = None,
    market_data_provider_factory: Callable[
        [async_sessionmaker[AsyncSession], IdGenerator, Callable[[], None]], MarketDataProvider
    ]
    | None = None,
) -> FastAPI:
    """Build the app. The event arguments default to the collected modules; tests pass their own.

    `market_data_provider` is the one provider instance shared by HTTP and the scheduled jobs.
    `market_data_provider_factory` builds it from the app's session factory, ID generator and
    outbox wake-up (the request budget and the unavailability notices live in the database);
    `market_data_provider` wins when both are given.
    """
    # db_password is required and read from the environment, which pyright cannot see.
    settings = settings or load_settings()
    configure_logging(settings.log_level)
    engine = create_engine(settings)

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncGenerator[None]:
        await purge_expired_sessions(app)
        dispatcher: Dispatcher = app.state.dispatcher
        scheduler: MarketDataScheduler = app.state.market_data_scheduler
        try:
            # The scheduler first, so a `SymbolAdded` the dispatcher delivers right away finds it
            # running and its backfill is queued, not dropped.
            if settings.marketdata_scheduler_enabled:
                await scheduler.start()
            if settings.events_dispatcher_enabled:
                dispatcher.start()
            yield
        finally:
            await scheduler.stop()
            await dispatcher.stop()
            app.state.compute.shutdown()
            await engine.dispose()

    app = FastAPI(
        title="Stock Price Projector",
        version="0.1.0",
        lifespan=lifespan,
        generate_unique_id_function=_operation_id,
    )
    app.state.settings = settings
    app.state.engine = engine
    app.state.session_factory = create_session_factory(engine)
    app.state.clock = clock or SystemClock()
    app.state.ids = Uuid7Generator()
    app.state.compute = ThreadComputeExecutor()
    app.state.tokens = SecretsTokenGenerator()
    app.state.market_data_provider = market_data_provider or (
        market_data_provider_factory(
            app.state.session_factory, app.state.ids, lambda: app.state.dispatcher.wake()
        )
        if market_data_provider_factory
        else None
    )
    app.state.market_data_scheduler = MarketDataScheduler(app)
    app.state.marketdata_api = SqlMarketdataApi(
        app.state.session_factory, app.state.clock, lambda: app.state.market_data_provider
    )
    app.state.longevity_cache = InProcessLongevityCache()
    app.state.password_hasher = Argon2idPasswordHasher()
    app.state.session_idle_timeout = timedelta(seconds=settings.session_idle_timeout_seconds)
    # Modules build their `OutboxEventPublisher` with `on_commit=app.state.dispatcher.wake`.
    app.state.dispatcher = Dispatcher(
        app.state.session_factory,
        app.state.clock,
        settings,
        collected_event_publishers() if event_publishers is None else event_publishers,
        (
            collected_event_subscriptions(
                app.state.market_data_scheduler.queue_backfill,
                app.state.marketdata_api,
                app.state,
            )
            if event_subscriptions is None
            else event_subscriptions
        ),
        ids=app.state.ids,
    )
    app.state.valuation_api = SqlValuationApi(
        app.state.session_factory, app.state.marketdata_api, app.state.compute
    )
    app.state.portfolio_api = SqlPortfolioApi(
        app.state.session_factory,
        app.state.marketdata_api,
        app.state.clock,
        app.state.ids,
        app.state.dispatcher.wake,
    )

    # The broker parsers (spec 05 tickets 06 to 08) register here; tests set their own.
    app.state.statement_parsers = [
        DegiroTransactionsParser(),
        DegiroAccountParser(),
        IbkrFlexParser(),
    ]
    app.state.error_reporter = ErrorReporter(
        SqlNotificationsApi(app.state.session_factory, app.state.clock, app.state.ids)
    )
    register_problem_handlers(app)
    app.include_router(health_router)
    app.include_router(_public_v1())
    app.include_router(
        api_v1_router(
            system_router,
            identity_session_router,
            notifications_router,
            marketdata_router,
            marketdata_settings_router,
            portfolio_router,
            holdings_router,
            imports_router,
            performance_router,
            box3_router,
            valuation_router,
            valuation_settings_router,
            withdrawal_router,
            withdrawal_longevity_router,
        )
    )
    app.add_middleware(CorrelationIdMiddleware)
    return app


def create_production_app(settings: Settings | None = None) -> FastAPI:
    """The app `app.main` serves: `create_app` with Yahoo Finance as the market data provider
    (or the canned offline one when `MARKET_DATA_PROVIDER=fake`, for the e2e gate stack).

    Tests build `create_app` directly, so they get no provider (503) unless they pass a fake.
    """
    settings = settings or load_settings()
    clock = SystemClock()

    def provider(
        session_factory: async_sessionmaker[AsyncSession],
        ids: IdGenerator,
        on_commit: Callable[[], None],
    ) -> MarketDataProvider:
        # The fake provider is canned and offline: a plain provider, no retries, breaker or budget.
        if settings.market_data_provider == "fake":
            return FakeMarketDataProvider(clock)
        budget = SqlRequestBudget(session_factory, settings.marketdata_daily_request_budget)
        notices = OutboxProviderNotices(session_factory, clock, ids, on_commit)
        return YahooMarketDataProvider(clock, Resilience(clock, budget=budget, notices=notices))

    return create_app(settings, clock, market_data_provider_factory=provider)
