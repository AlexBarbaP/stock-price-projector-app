import asyncio
import os
from collections.abc import AsyncIterator, Callable, Coroutine
from typing import Any

import httpx
import pytest
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient
from sqlalchemy import text
from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import create_async_engine
from testcontainers.community.postgres import PostgresContainer

from app.platform.app_factory import create_app
from app.platform.migrate import run_migrations
from app.platform.settings import Settings
from tests.support.daily_chain import daily_chain as daily_chain  # fixture, any dir
from tests.support.n_plus_one import query_budget
from tests.support.open_transactions import open_transactions as open_transactions  # fixture
from tests.support.timings import reported

# Background jobs stay off unless a test turns them on (spec 03, ticket 13).
os.environ.setdefault("MARKETDATA_SCHEDULER_ENABLED", "false")


@pytest.fixture(scope="session")
def postgres_url():
    with PostgresContainer("postgres:18.1", driver="asyncpg") as pg:
        yield pg.get_connection_url()


MIGRATED_DATABASE = "identitytest"
# Fixed fake credentials for tests that only need to be logged in.
OWNER_IDENTIFIER = "owner@example.com"
OWNER_PASSWORD = "fake-" + "owner-passphrase"


@pytest.fixture(scope="session")
async def migrated_url(postgres_url: str) -> str:
    """A database in the container with every module's migrations applied."""
    admin = create_async_engine(postgres_url, isolation_level="AUTOCOMMIT")
    async with admin.connect() as conn:
        await conn.execute(text(f"DROP DATABASE IF EXISTS {MIGRATED_DATABASE}"))
        await conn.execute(text(f"CREATE DATABASE {MIGRATED_DATABASE}"))
    await admin.dispose()
    url = make_url(postgres_url).set(database=MIGRATED_DATABASE)
    rendered = url.render_as_string(hide_password=False)
    await asyncio.to_thread(run_migrations, rendered)
    return rendered


@pytest.fixture
async def migrated_app(migrated_url: str) -> FastAPI:
    """The app on the migrated database, with no account or session yet."""
    eng = create_async_engine(migrated_url)
    async with eng.begin() as conn:
        await conn.execute(text("TRUNCATE identity.account, identity.session"))
    await eng.dispose()
    return create_app(Settings(db_password="test", database_url=migrated_url))


@pytest.fixture
async def logged_in_client(migrated_app: FastAPI) -> AsyncIterator[AsyncClient]:
    """A client holding a live session: the account is registered and logged in.

    https so the `Secure` session cookie is sent back. Use it for any protected endpoint.
    """
    credentials = {"identifier": OWNER_IDENTIFIER, "password": OWNER_PASSWORD}
    async with AsyncClient(
        transport=ASGITransport(app=migrated_app, raise_app_exceptions=False),
        base_url="https://test",
    ) as c:
        assert (await c.post("/api/v1/auth/register", json=credentials)).status_code == 201
        assert (await c.post("/api/v1/auth/login", json=credentials)).status_code == 204
        yield c


def make_client(settings: Settings) -> AsyncClient:
    app = create_app(settings)
    return AsyncClient(
        transport=ASGITransport(app=app, raise_app_exceptions=False),
        base_url="http://test",
    )


@pytest.fixture
async def client(postgres_url: str):
    async with make_client(Settings(db_password="test", database_url=postgres_url)) as c:
        yield c


@pytest.fixture
async def broken_db_client():
    url = "postgresql+asyncpg://nobody:nopass@127.0.0.1:1/none"
    async with make_client(
        Settings(db_password="test", database_url=url, db_ready_timeout_seconds=1.0)
    ) as c:
        yield c


@pytest.fixture(autouse=True)
def n_plus_one_per_request(monkeypatch: pytest.MonkeyPatch) -> None:
    """Always-on N+1 detector (00b, P2): every test-client request is one query-budget scope."""
    original: Callable[..., Coroutine[Any, Any, httpx.Response]] = (
        ASGITransport.handle_async_request
    )

    async def scoped(self: ASGITransport, request: httpx.Request) -> httpx.Response:
        with query_budget():
            return await original(self, request)

    monkeypatch.setattr(ASGITransport, "handle_async_request", scoped)


def pytest_terminal_summary(terminalreporter: pytest.TerminalReporter) -> None:
    """Timing tests' measured durations (P1), so check and gate logs show them."""
    lines = reported()
    if lines:
        terminalreporter.section("timings")
        for line in lines:
            terminalreporter.write_line(line)
