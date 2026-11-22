"""Seed hook for the withdrawal module. Must be idempotent. Empty for now."""

from sqlalchemy.ext.asyncio import AsyncSession


async def seed(session: AsyncSession) -> None:
    return None
