"""Run every module's seed hook, in migration order.

    uv run python -m app.platform.seed

A module's hook is `app.<module>.adapters.outbound.seed.seed(session)`. Hooks must be
idempotent. They are empty until a module has reference data to seed.
"""

import asyncio
import importlib

from sqlalchemy.ext.asyncio import create_async_engine

from app.platform.database import create_session_factory
from app.platform.migrate import MODULES
from app.platform.settings import Settings


async def run_seeds(url: str | None = None) -> None:
    # db_password is required and read from the environment, which pyright cannot see.
    resolved = url or Settings().sqlalchemy_url  # pyright: ignore[reportCallIssue]
    engine = create_async_engine(resolved)
    factory = create_session_factory(engine)
    try:
        for module in MODULES:
            hook = importlib.import_module(f"app.{module}.adapters.outbound.seed").seed
            async with factory() as session, session.begin():
                await hook(session)
    finally:
        await engine.dispose()


if __name__ == "__main__":
    asyncio.run(run_seeds())
