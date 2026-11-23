"""SQLAlchemy `SessionRepository` on the request's session. Never commits."""

from datetime import datetime
from uuid import UUID

from sqlalchemy import delete, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.identity.adapters.outbound.tables import SessionRow
from app.identity.domain.session import Session


class SqlSessionRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def get(self, token_hash: str) -> Session | None:
        row = await self._session.scalar(
            select(SessionRow).where(SessionRow.token_hash == token_hash)
        )
        if row is None:
            return None
        return Session(row.token_hash, row.account_id, row.created_at, row.last_seen_at)

    async def add(self, session: Session) -> None:
        self._session.add(
            SessionRow(
                token_hash=session.token_hash,
                account_id=session.account_id,
                created_at=session.created_at,
                last_seen_at=session.last_seen_at,
            )
        )
        await self._session.flush()

    async def save(self, session: Session) -> None:
        await self._session.execute(
            update(SessionRow)
            .where(SessionRow.token_hash == session.token_hash)
            .values(last_seen_at=session.last_seen_at)
        )

    async def delete(self, token_hash: str) -> None:
        await self._session.execute(delete(SessionRow).where(SessionRow.token_hash == token_hash))

    async def delete_idle_since(self, cutoff: datetime) -> int:
        deleted = await self._session.scalars(
            delete(SessionRow)
            .where(SessionRow.last_seen_at < cutoff)
            .returning(SessionRow.token_hash)
        )
        return len(deleted.all())

    async def delete_all_except(self, account_id: UUID, current: str) -> int:
        deleted = await self._session.scalars(
            delete(SessionRow)
            .where(SessionRow.account_id == account_id, SessionRow.token_hash != current)
            .returning(SessionRow.token_hash)
        )
        return len(deleted.all())
