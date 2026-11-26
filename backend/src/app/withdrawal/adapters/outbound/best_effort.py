"""`BestEffortScope` over a SQLAlchemy savepoint."""

from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager

from sqlalchemy.ext.asyncio import AsyncSession


class SavepointScope:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    @asynccontextmanager
    async def scope(self) -> AsyncGenerator[None]:
        async with self._session.begin_nested():
            yield
