from collections.abc import Callable, Coroutine
from typing import Any

import httpx
import pytest
from httpx import ASGITransport, AsyncClient
from testcontainers.community.postgres import PostgresContainer

from app.platform.app_factory import create_app
from app.platform.settings import Settings
from tests.support.n_plus_one import query_budget


@pytest.fixture(scope="session")
def postgres_url():
    with PostgresContainer("postgres:18.1", driver="asyncpg") as pg:
        yield pg.get_connection_url()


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
