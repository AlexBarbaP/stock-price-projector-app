"""Outbound port: the store of Import aggregates."""

from datetime import datetime
from typing import Protocol
from uuid import UUID

from app.portfolio.domain.imports import Import


class ImportRepository(Protocol):
    async def add(self, imp: Import) -> None: ...

    async def get(self, import_id: UUID) -> Import | None: ...

    async def delete(self, import_id: UUID) -> None: ...

    async def delete_expired(self, now: datetime) -> None:
        """Remove every Import whose expiry has passed."""
        ...
