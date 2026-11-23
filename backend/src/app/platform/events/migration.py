"""Migration helper: a module's Alembic revision adds or drops its event tables.

    def upgrade() -> None:
        create_event_tables("portfolio")

    def downgrade() -> None:
        drop_event_tables("portfolio")

Outside a migration (tests building a throwaway schema), pass a sync `Connection` as `bind`.
"""

from alembic import op
from sqlalchemy import Connection, MetaData

from app.platform.events.tables import event_tables


def _metadata(schema: str) -> MetaData:
    metadata = MetaData(schema=schema)
    event_tables(metadata)
    return metadata


def create_event_tables(schema: str, bind: Connection | None = None) -> None:
    """Create `outbox`, `outbox_delivery` and `inbox` (with their indexes) in `schema`."""
    _metadata(schema).create_all(bind if bind is not None else op.get_bind())


def drop_event_tables(schema: str, bind: Connection | None = None) -> None:
    _metadata(schema).drop_all(bind if bind is not None else op.get_bind())
