"""Fixtures for notifications tests that need the migrated `notifications` schema."""

from collections.abc import AsyncIterator
from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

import pytest
from httpx import AsyncClient
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine, create_async_engine

START = datetime(2026, 11, 23, 9, 30, tzinfo=UTC)


@pytest.fixture
async def notifications_engine(
    migrated_url: str, logged_in_client: AsyncClient
) -> AsyncIterator[AsyncEngine]:
    """Engine on the migrated database, the notification table emptied, a session already live."""
    eng = create_async_engine(migrated_url)
    async with eng.begin() as conn:
        await conn.execute(text("TRUNCATE notifications.notification"))
    yield eng
    await eng.dispose()


async def insert_notification(
    engine: AsyncEngine,
    *,
    created_at: datetime,
    title: str = "Something happened",
    kind: str = "unexpected_error",
    read: bool = False,
    link_screen: str | None = None,
    link_id: str | None = None,
    occurrences: int = 1,
    reference: str | None = None,
) -> UUID:
    """Put a row straight into the table (the test side of seam 2: no code under test)."""
    new_id = uuid4()
    async with engine.begin() as conn:
        await conn.execute(
            text(
                "INSERT INTO notifications.notification "
                "(id, kind, severity, title, message, link_screen, link_id, created_at, read_at,"
                " occurrences, reference) VALUES (:id, :kind, 'error', :title, 'A message',"
                " :screen, :link_id, :created_at, :read_at, :occurrences, :reference)"
            ),
            {
                "id": new_id,
                "kind": kind,
                "title": title,
                "screen": link_screen,
                "link_id": link_id,
                "created_at": created_at,
                "read_at": created_at + timedelta(minutes=1) if read else None,
                "occurrences": occurrences,
                "reference": reference,
            },
        )
    return new_id
