import asyncio

import pytest
from alembic import command
from sqlalchemy import text
from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import create_async_engine

from app.platform.migrate import MODULES, alembic_config, run_migrations
from app.platform.seed import run_seeds


@pytest.fixture
async def fresh_url(postgres_url: str):
    admin = create_async_engine(postgres_url, isolation_level="AUTOCOMMIT")
    async with admin.connect() as conn:
        await conn.execute(text("DROP DATABASE IF EXISTS migtest"))
        await conn.execute(text("CREATE DATABASE migtest"))
    await admin.dispose()
    return make_url(postgres_url).set(database="migtest").render_as_string(hide_password=False)


async def _query(url: str, sql: str):
    engine = create_async_engine(url)
    try:
        async with engine.connect() as conn:
            return (await conn.execute(text(sql))).all()
    finally:
        await engine.dispose()


async def test_fresh_db_gets_every_schema_with_its_own_version_table(fresh_url: str):
    await asyncio.to_thread(run_migrations, fresh_url)

    schemas = {
        r[0] for r in await _query(fresh_url, "select schema_name from information_schema.schemata")
    }
    assert set(MODULES) <= schemas
    tables = await _query(
        fresh_url,
        "select table_schema from information_schema.tables where table_name='alembic_version'",
    )
    assert sorted(r[0] for r in tables) == sorted(MODULES)
    public = await _query(
        fresh_url,
        "select 1 from information_schema.tables where table_schema='public'",
    )
    assert public == []


async def test_running_migrations_twice_is_a_noop(fresh_url: str):
    await asyncio.to_thread(run_migrations, fresh_url)
    before = await _query(fresh_url, "select version_num from identity.alembic_version")
    await asyncio.to_thread(run_migrations, fresh_url)
    assert await _query(fresh_url, "select version_num from identity.alembic_version") == before


EVENT_TABLES_SQL = (
    "select table_name from information_schema.tables "
    "where table_schema='notifications' and table_name in ('outbox','outbox_delivery','inbox') "
    "order by table_name"
)


async def test_notifications_event_tables_apply_and_downgrade_cleanly(fresh_url: str):
    await asyncio.to_thread(run_migrations, fresh_url)
    present = [("inbox",), ("outbox",), ("outbox_delivery",)]
    assert await _query(fresh_url, EVENT_TABLES_SQL) == present
    indexes = await _query(
        fresh_url, "select indexname from pg_indexes where schemaname='notifications' order by 1"
    )
    assert {"outbox_undispatched_idx", "outbox_delivery_due_idx"} <= {r[0] for r in indexes}

    cfg = alembic_config("notifications", fresh_url)
    await asyncio.to_thread(command.downgrade, cfg, "0001")
    assert await _query(fresh_url, EVENT_TABLES_SQL) == []

    await asyncio.to_thread(command.upgrade, cfg, "head")
    assert await _query(fresh_url, EVENT_TABLES_SQL) == present


async def test_notification_table_has_its_indexes(fresh_url: str):
    await asyncio.to_thread(run_migrations, fresh_url)
    rows = await _query(
        fresh_url,
        "select indexname, indexdef from pg_indexes "
        "where schemaname='notifications' and tablename='notification'",
    )
    defs = {r[0]: r[1] for r in rows}
    assert "(created_at, id)" in defs["notification_created_at_id_idx"]
    assert "WHERE (read_at IS NULL)" in defs["notification_unread_idx"]
    assert "UNIQUE" in defs["notification_source_event_id_key"]
    assert "WHERE (source_event_id IS NOT NULL)" in defs["notification_source_event_id_key"]
    assert "(fingerprint, created_at)" in defs["notification_fingerprint_created_at_idx"]


async def test_seed_runs_and_is_idempotent(fresh_url: str):
    await asyncio.to_thread(run_migrations, fresh_url)
    await run_seeds(fresh_url)
    await run_seeds(fresh_url)


async def test_marketdata_migration_adds_symbol_and_outbox_and_downgrades_to_the_schema(
    fresh_url: str,
):
    sql = (
        "select table_name from information_schema.tables where table_schema='marketdata' "
        "and table_name in ('symbol','outbox','outbox_delivery','inbox') order by table_name"
    )
    await asyncio.to_thread(run_migrations, fresh_url)
    assert await _query(fresh_url, sql) == [
        ("inbox",),
        ("outbox",),
        ("outbox_delivery",),
        ("symbol",),
    ]
    constraints = await _query(
        fresh_url,
        "select conname from pg_constraint where conrelid='marketdata.symbol'::regclass",
    )
    assert "symbol_listing_key" in {r[0] for r in constraints}

    cfg = alembic_config("marketdata", fresh_url)
    await asyncio.to_thread(command.downgrade, cfg, "0001")
    assert await _query(fresh_url, sql) == []


async def test_marketdata_migration_adds_quote_and_default_settings_and_downgrades(
    fresh_url: str,
):
    sql = (
        "select table_name from information_schema.tables where table_schema='marketdata' "
        "and table_name in ('quote','market_data_settings') order by table_name"
    )
    await asyncio.to_thread(run_migrations, fresh_url)
    assert await _query(fresh_url, sql) == [("market_data_settings",), ("quote",)]
    assert await _query(
        fresh_url,
        "select min_quote_interval_minutes, to_char(job_time, 'HH24:MI') "
        "from marketdata.market_data_settings",
    ) == [(15, "18:30")]

    await asyncio.to_thread(command.downgrade, alembic_config("marketdata", fresh_url), "0003")
    assert await _query(fresh_url, sql) == []


async def test_the_quoted_close_migration_is_additive_and_keeps_existing_closes(fresh_url: str):
    cfg = alembic_config("marketdata", fresh_url)
    await asyncio.to_thread(run_migrations, fresh_url)
    await asyncio.to_thread(command.downgrade, cfg, "0006")
    engine = create_async_engine(fresh_url)
    async with engine.begin() as conn:
        await conn.execute(
            text(
                "insert into marketdata.price_daily (symbol_id, day, adjusted_close)"
                " values ('00000000-0000-0000-0000-000000000001', '2026-11-20', 40.1234)"
            )
        )
    await engine.dispose()
    columns = "select day::text, adjusted_close::text"

    await asyncio.to_thread(command.upgrade, cfg, "head")
    upgraded = await _query(fresh_url, f"{columns}, quoted_close from marketdata.price_daily")
    await asyncio.to_thread(command.downgrade, cfg, "0006")

    assert upgraded == [("2026-11-20", "40.1234", None)]
    assert await _query(fresh_url, f"{columns} from marketdata.price_daily") == [
        ("2026-11-20", "40.1234")
    ]


async def test_the_recorded_at_migration_is_additive_and_keeps_existing_transactions(
    fresh_url: str,
):
    cfg = alembic_config("portfolio", fresh_url)
    await asyncio.to_thread(run_migrations, fresh_url)
    await asyncio.to_thread(command.downgrade, cfg, "0004")
    engine = create_async_engine(fresh_url)
    async with engine.begin() as conn:
        await conn.execute(
            text(
                "insert into portfolio.transaction (id, ledger_key, type, trade_date, amount,"
                " fees, source) values ('00000000-0000-7000-8000-000000000001',"
                " '00000000-0000-0000-0000-000000000000', 'fee', '2026-11-20', 2.50, 0, 'manual')"
            )
        )
    await engine.dispose()
    columns = "select trade_date::text, amount::text"

    await asyncio.to_thread(command.upgrade, cfg, "head")
    upgraded = await _query(fresh_url, f"{columns}, recorded_at from portfolio.transaction")
    await asyncio.to_thread(command.downgrade, cfg, "0004")

    assert upgraded == [("2026-11-20", "2.50", None)]
    assert await _query(fresh_url, f"{columns} from portfolio.transaction") == [
        ("2026-11-20", "2.50")
    ]
