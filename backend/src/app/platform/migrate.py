"""Run every module's Alembic environment, in a fixed order.

    uv run python -m app.platform.migrate

Modules own disjoint schemas and never reference each other, so the order is only a
convention: it follows the dependency direction of the bounded contexts. Each run is
idempotent (Alembic skips applied revisions).
"""

import importlib
import sys
from pathlib import Path

from alembic import command
from alembic.config import Config

from app.platform.settings import Settings

MODULES: tuple[str, ...] = (
    "identity",
    "marketdata",
    "portfolio",
    "taxation",
    "valuation",
    "withdrawal",
    "notifications",
)


def migrations_dir(module: str) -> Path:
    package = importlib.import_module(f"app.{module}")
    package_file = package.__file__
    if package_file is None:
        raise RuntimeError(f"app.{module} is not a regular package")
    return Path(package_file).parent / "migrations"


def alembic_config(module: str, url: str) -> Config:
    cfg = Config()
    cfg.set_main_option("script_location", str(migrations_dir(module)))
    cfg.attributes["url"] = url
    return cfg


def run_migrations(url: str | None = None) -> None:
    # db_password is required and read from the environment, which pyright cannot see.
    url = url or Settings().sqlalchemy_url  # pyright: ignore[reportCallIssue]
    for module in MODULES:
        command.upgrade(alembic_config(module, url), "head")
        print(f"migrated {module}", file=sys.stderr)


if __name__ == "__main__":
    run_migrations()
