"""Per-module persistence building blocks (ADR 0005).

Each bounded context declares its own base with `module_base("<module>")`, so every table it
maps lives in the module's own Postgres schema. Never foreign-key across schemas.

Relationships: import `relationship` from here, not from `sqlalchemy.orm`. It defaults to
`lazy="raise"`, so a missed eager load fails loudly instead of issuing a hidden query. Opt in to
loading per query (`selectinload`, `joinedload`) or pass `lazy=` explicitly.
"""

from typing import Any

from sqlalchemy import MetaData
from sqlalchemy.orm import DeclarativeBase
from sqlalchemy.orm import relationship as _sa_relationship


def module_base(schema: str) -> type[DeclarativeBase]:
    """A fresh declarative base whose tables all live in `schema`."""

    class Base(DeclarativeBase):
        metadata = MetaData(schema=schema)

    return Base


def relationship(*args: Any, **kwargs: Any) -> Any:
    kwargs.setdefault("lazy", "raise")
    return _sa_relationship(*args, **kwargs)
