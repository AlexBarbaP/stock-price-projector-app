"""The event tables every publishing or subscribing module adds to its own schema.

- `outbox`: one row per published event, written in the publisher's transaction.
- `outbox_delivery`: delivery state per (event, handler), in the publisher's schema.
- `inbox`: the events a handler has processed, in the subscriber's schema (idempotency).
"""

from functools import cache
from typing import NamedTuple

from sqlalchemy import (
    CheckConstraint,
    Column,
    DateTime,
    Index,
    Integer,
    MetaData,
    Table,
    Text,
    Uuid,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB

DELIVERY_STATUSES = ("pending", "delivered", "dead")


class EventTables(NamedTuple):
    outbox: Table
    outbox_delivery: Table
    inbox: Table


def event_tables(metadata: MetaData) -> EventTables:
    """Define the three event tables on `metadata` (they land in its schema)."""
    outbox = Table(
        "outbox",
        metadata,
        Column("event_id", Uuid(), primary_key=True),
        Column("event_type", Text(), nullable=False),
        Column("payload", JSONB(), nullable=False),
        Column("occurred_at", DateTime(timezone=True), nullable=False),
        Column("dispatched_at", DateTime(timezone=True), nullable=True),
        Index(
            "outbox_undispatched_idx",
            "occurred_at",
            "event_id",
            postgresql_where=text("dispatched_at IS NULL"),
        ),
    )
    statuses = ", ".join(f"'{s}'" for s in DELIVERY_STATUSES)
    outbox_delivery = Table(
        "outbox_delivery",
        metadata,
        Column("event_id", Uuid(), primary_key=True),
        Column("handler_name", Text(), primary_key=True),
        Column("status", Text(), nullable=False),
        Column("attempts", Integer(), nullable=False, server_default=text("0")),
        Column("next_attempt_at", DateTime(timezone=True), nullable=False),
        Column("last_error_kind", Text(), nullable=True),
        CheckConstraint(f"status IN ({statuses})", name="outbox_delivery_status_check"),
        Index("outbox_delivery_due_idx", "status", "next_attempt_at"),
    )
    inbox = Table(
        "inbox",
        metadata,
        Column("handler_name", Text(), primary_key=True),
        Column("event_id", Uuid(), primary_key=True),
        Column("processed_at", DateTime(timezone=True), nullable=False),
    )
    return EventTables(outbox, outbox_delivery, inbox)


@cache
def tables_for(schema: str) -> EventTables:
    """The event tables of one module's schema (one definition per schema, cached)."""
    return event_tables(MetaData(schema=schema))
