from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.platform.database import create_engine, create_session_factory
from app.platform.logging import configure_logging
from app.platform.middleware import CorrelationIdMiddleware
from app.platform.problems import register_problem_handlers
from app.platform.settings import Settings
from app.platform.system import health_router, system_router


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or Settings()
    configure_logging(settings.log_level)
    engine = create_engine(settings)

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        yield
        await engine.dispose()

    app = FastAPI(title="Stock Price Projector", version="0.1.0", lifespan=lifespan)
    app.state.settings = settings
    app.state.engine = engine
    app.state.session_factory = create_session_factory(engine)

    register_problem_handlers(app)
    app.include_router(health_router)
    app.include_router(system_router)
    app.add_middleware(CorrelationIdMiddleware)
    return app
