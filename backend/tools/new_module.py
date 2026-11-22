"""Generate a bounded-context module from the one module template (ADR 0001, 0005).

    uv run python -m tools.new_module <name> [--root DIR]

Creates `src/app/<name>/` with domain/, application/ (ports + published interface) and
adapters/, plus its own Alembic environment in migrations/. Refuses to touch an existing
module. The seven modules are generated from this template; do not hand-build one.
"""

import argparse
import re
import sys
from pathlib import Path

DEFAULT_ROOT = Path(__file__).resolve().parent.parent / "src" / "app"

PY_INIT = ""

API = '''"""Published application interface of the {name} module.

Other modules may import only this file. Replace the placeholder with the module's
use-case facade as use cases land.
"""

from typing import Protocol


class {Name}Api(Protocol):
    """Placeholder for the {name} module's published interface."""
'''

DATABASE = '''"""Declarative base for the {name} module: all tables live in the `{name}` schema."""

from app.platform.persistence import module_base
from app.platform.persistence import relationship as relationship

SCHEMA = "{name}"
Base = module_base(SCHEMA)
'''

SEED = '''"""Seed hook for the {name} module. Must be idempotent. Empty for now."""

from sqlalchemy.ext.asyncio import AsyncSession


async def seed(session: AsyncSession) -> None:
    return None
'''

ENV = '''"""Alembic environment for the {name} module (async engine, own schema, version table)."""

import asyncio
import importlib
from typing import Any

from alembic import context
from sqlalchemy import text
from sqlalchemy.engine import Connection
from sqlalchemy.ext.asyncio import create_async_engine
from sqlalchemy.schema import SchemaItem

from app.platform.settings import Settings

_database = importlib.import_module("app.{name}.adapters.outbound.database")
SCHEMA = _database.SCHEMA
Base = _database.Base

config = context.config
target_metadata = Base.metadata


def include_object(
    obj: SchemaItem,
    name: str | None,
    type_: str,
    reflected: bool,
    compare_to: SchemaItem | None,
) -> bool:
    if type_ == "table":
        return getattr(obj, "schema", None) == SCHEMA
    return True


def _database_url() -> str:
    url = config.attributes.get("url")
    if url:
        return str(url)
    # db_password is required and read from the environment, which pyright cannot see.
    return Settings().sqlalchemy_url  # pyright: ignore[reportCallIssue]


def _configure(**kwargs: Any) -> None:
    context.configure(
        target_metadata=target_metadata,
        version_table="alembic_version",
        version_table_schema=SCHEMA,
        include_schemas=True,
        include_object=include_object,
        **kwargs,
    )


def run_migrations_offline() -> None:
    url = _database_url()
    _configure(url=url, literal_binds=True, dialect_opts={{"paramstyle": "named"}})
    with context.begin_transaction():
        context.run_migrations()


def _run(connection: Connection) -> None:
    _configure(connection=connection)
    with context.begin_transaction():
        context.run_migrations()


async def run_migrations_online() -> None:
    url = _database_url()
    engine = create_async_engine(url)
    async with engine.connect() as connection:
        # The version table lives in the schema, so the schema must exist before Alembic writes it.
        await connection.execute(text(f'CREATE SCHEMA IF NOT EXISTS "{{SCHEMA}}"'))
        await connection.run_sync(_run)
        await connection.commit()
    await engine.dispose()


if context.is_offline_mode():
    run_migrations_offline()
else:
    asyncio.run(run_migrations_online())
'''

MAKO = '''"""${{message}}

Revision ID: ${{up_revision}}
Revises: ${{down_revision | comma,n}}
Create Date: ${{create_date}}
"""

from alembic import op
import sqlalchemy as sa
${{imports if imports else ""}}

revision = ${{repr(up_revision)}}
down_revision = ${{repr(down_revision)}}
branch_labels = ${{repr(branch_labels)}}
depends_on = ${{repr(depends_on)}}


def upgrade() -> None:
    ${{upgrades if upgrades else "pass"}}


def downgrade() -> None:
    ${{downgrades if downgrades else "pass"}}
'''

INITIAL = '''"""create {name} schema

Revision ID: 0001
Revises:
"""

from alembic import op

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute('CREATE SCHEMA IF NOT EXISTS "{name}"')


def downgrade() -> None:
    op.execute('DROP SCHEMA IF EXISTS "{name}"')
'''

FILES: dict[str, str] = {
    "__init__.py": PY_INIT,
    "domain/__init__.py": PY_INIT,
    "application/__init__.py": PY_INIT,
    "application/api.py": API,
    "application/ports/__init__.py": PY_INIT,
    "application/ports/inbound/__init__.py": PY_INIT,
    "application/ports/outbound/__init__.py": PY_INIT,
    "adapters/__init__.py": PY_INIT,
    "adapters/inbound/__init__.py": PY_INIT,
    "adapters/outbound/__init__.py": PY_INIT,
    "adapters/outbound/database.py": DATABASE,
    "adapters/outbound/seed.py": SEED,
    "migrations/env.py": ENV,
    "migrations/script.py.mako": MAKO,
    "migrations/versions/0001_create_schema.py": INITIAL,
}

# ENV and MAKO are brace-escaped for str.format; the rest use plain {name}/{Name} only.


class ModuleExistsError(Exception):
    pass


def generate_module(name: str, root: Path = DEFAULT_ROOT) -> Path:
    if not re.fullmatch(r"[a-z][a-z0-9]*", name):
        raise ValueError(f"invalid module name {name!r}: use lowercase letters and digits")
    target = Path(root) / name
    if target.exists():
        raise ModuleExistsError(f"module {name!r} already exists at {target}")
    for rel, template in FILES.items():
        path = target / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(template.format(name=name, Name=name.capitalize()))
    return target


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    parser.add_argument("name")
    parser.add_argument("--root", type=Path, default=DEFAULT_ROOT)
    args = parser.parse_args(argv)
    try:
        target = generate_module(args.name, args.root)
    except (ModuleExistsError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    print(f"created {target}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
