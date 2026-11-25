"""Outbox and delivery rows are never purged: catch-up (task 07-06) gives a `catch_up`
subscription every outbox event that has no delivery for it, so a purged outbox row would be
skipped silently and a purged delivery row would be delivered again.

Adding a purge means first recording what it removed and making `Dispatcher._catch_up` refuse
or report the gap; only then may this guard change.
"""

import re
from pathlib import Path

import app

SOURCE = Path(app.__file__).parent

_TABLE = r"outbox(?:_delivery)?\b"
_PURGE = re.compile(
    rf"\bdelete\(\s*[\w.()\"']*?{_TABLE}\s*\)"  # delete(tables_for(p).outbox)
    rf"|\b{_TABLE}\.delete\("  # outbox.delete(), tables.outbox_delivery.delete()
    rf"|delete\s+from\s+[\w.\"]*{_TABLE}"  # raw SQL
    rf"|truncate\s+(?:table\s+)?(?:[\w.\"]+\s*,\s*)*[\w.\"]*{_TABLE}",  # a table list only
    re.IGNORECASE,
)


def purges(text: str) -> list[str]:
    return [m.group(0) for m in _PURGE.finditer(text)]


def test_the_guard_spots_each_way_of_purging_the_outbox_or_its_deliveries():
    planted = [
        "await session.execute(delete(tables.outbox).where(...))",
        "await session.execute(delete(tables_for(publisher).outbox))",
        "await session.execute(tables.outbox.delete().where(...))",
        "await session.execute(outbox.delete())",
        "await session.execute(delete(tables.outbox_delivery).where(...))",
        "await session.execute(delivery_tables.outbox_delivery.delete())",
        'conn.execute(text("DELETE FROM portfolio.outbox WHERE dispatched_at < :t"))',
        'conn.execute(text("DELETE FROM portfolio.outbox_delivery WHERE status = :s"))',
        'conn.execute(text("TRUNCATE portfolio.ledger, portfolio.outbox"))',
        'conn.execute(text("TRUNCATE TABLE portfolio.outbox_delivery"))',
    ]

    assert [len(purges(line)) for line in planted] == [1] * len(planted)


def test_the_guard_leaves_inbox_deletes_and_prose_alone():
    assert purges("delete(inbox).where(tuple_(inbox.c.handler_name, inbox.c.event_id))") == []
    assert purges("a test may truncate the tables, but the outbox is kept") == []


def test_no_source_purges_the_outbox_or_its_deliveries():
    found = {
        str(path.relative_to(SOURCE)): hits
        for path in SOURCE.rglob("*.py")
        if (hits := purges(path.read_text()))
    }

    assert found == {}
