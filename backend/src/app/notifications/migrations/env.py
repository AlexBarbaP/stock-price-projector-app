"""Alembic environment for the notifications module (async engine, own schema, own version table)."""

import asyncio
import importlib

from alembic import context
from sqlalchemy import text
from sqlalchemy.ext.asyncio import create_async_engine

from app.platform.settings import Settings

_database = importlib.import_module("app.notifications.adapters.outbound.database")
SCHEMA = _database.SCHEMA
Base = _database.Base

config = context.config
target_metadata = Base.metadata


def include_object(obj, name, type_, reflected, compare_to):
    if type_ == "table":
        return obj.schema == SCHEMA
    return True


def _configure(**kwargs):
    context.configure(
        target_metadata=target_metadata,
        version_table="alembic_version",
        version_table_schema=SCHEMA,
        include_schemas=True,
        include_object=include_object,
        **kwargs,
    )


def run_migrations_offline() -> None:
    url = config.attributes.get("url") or Settings().sqlalchemy_url
    _configure(url=url, literal_binds=True, dialect_opts={"paramstyle": "named"})
    with context.begin_transaction():
        context.run_migrations()


def _run(connection) -> None:
    _configure(connection=connection)
    with context.begin_transaction():
        context.run_migrations()


async def run_migrations_online() -> None:
    url = config.attributes.get("url") or Settings().sqlalchemy_url
    engine = create_async_engine(url)
    async with engine.connect() as connection:
        # The version table lives in the schema, so the schema must exist before Alembic writes it.
        await connection.execute(text(f'CREATE SCHEMA IF NOT EXISTS "{SCHEMA}"'))
        await connection.run_sync(_run)
        await connection.commit()
    await engine.dispose()


if context.is_offline_mode():
    run_migrations_offline()
else:
    asyncio.run(run_migrations_online())
