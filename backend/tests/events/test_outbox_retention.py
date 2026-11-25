"""Outbox rows are never purged: a new subscription's catch-up (task 07-06) replays the whole
outbox, so a purge would make it skip events silently.

Adding a purge means first recording what it removed and making `Dispatcher._catch_up` refuse
or report the gap; only then may this guard change.
"""

import re
from pathlib import Path

import app

SOURCE = Path(app.__file__).parent

_PURGE = re.compile(
    r"delete\(\s*[\w.]*outbox\s*\)"  # SQLAlchemy delete(tables.outbox)
    r"|delete\s+from\s+[\w.\"]*outbox\b"  # raw SQL
    r"|truncate\s+[^;]*\boutbox\b",
    re.IGNORECASE,
)


def purges(text: str) -> list[str]:
    return [m.group(0) for m in _PURGE.finditer(text)]


def test_the_guard_spots_each_way_of_purging_the_outbox():
    planted = [
        "await session.execute(delete(tables.outbox).where(...))",
        'conn.execute(text("DELETE FROM portfolio.outbox WHERE dispatched_at < :t"))',
        'conn.execute(text("TRUNCATE portfolio.ledger, portfolio.outbox"))',
    ]

    assert [len(purges(line)) for line in planted] == [1, 1, 1]
    assert purges("delete(tables.outbox_delivery); delete(inbox)") == []


def test_no_source_purges_the_outbox():
    found = {
        str(path.relative_to(SOURCE)): hits
        for path in SOURCE.rglob("*.py")
        if (hits := purges(path.read_text()))
    }

    assert found == {}
