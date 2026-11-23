from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager
from datetime import timedelta

from fastapi import APIRouter, Depends, FastAPI
from fastapi.routing import APIRoute

from app.identity.adapters.inbound.http import public_router as identity_public_router
from app.identity.adapters.inbound.http import require_session
from app.identity.adapters.inbound.http import session_router as identity_session_router
from app.identity.adapters.inbound.lifespan import purge_expired_sessions
from app.identity.adapters.outbound.password_hasher import Argon2idPasswordHasher
from app.platform.clock import SystemClock
from app.platform.database import create_engine, create_session_factory
from app.platform.ids import Uuid7Generator
from app.platform.logging import configure_logging
from app.platform.middleware import CorrelationIdMiddleware
from app.platform.problems import ProblemDetails, register_problem_handlers
from app.platform.settings import Settings, load_settings
from app.platform.system import health_router, system_router
from app.platform.tokens import SecretsTokenGenerator
from app.shared_kernel.clock import Clock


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


def create_app(settings: Settings | None = None, clock: Clock | None = None) -> FastAPI:
    # db_password is required and read from the environment, which pyright cannot see.
    settings = settings or load_settings()
    configure_logging(settings.log_level)
    engine = create_engine(settings)

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncGenerator[None]:
        await purge_expired_sessions(app)
        yield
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
    app.state.tokens = SecretsTokenGenerator()
    app.state.password_hasher = Argon2idPasswordHasher()
    app.state.session_idle_timeout = timedelta(seconds=settings.session_idle_timeout_seconds)

    register_problem_handlers(app)
    app.include_router(health_router)
    app.include_router(_public_v1())
    app.include_router(api_v1_router(system_router, identity_session_router))
    app.add_middleware(CorrelationIdMiddleware)
    return app
