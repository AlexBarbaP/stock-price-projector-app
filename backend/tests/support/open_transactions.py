"""Counts the ORM transactions open at a moment, for tests that prove a provider is called with
none open (ADR 0027)."""

from collections.abc import Iterator

import pytest
from sqlalchemy import event
from sqlalchemy.orm import Session, SessionTransaction


class OpenTransactions:
    count = 0


@pytest.fixture
def open_transactions() -> Iterator[OpenTransactions]:
    """Counts the root ORM transactions begun and not yet ended, even before they hold a
    connection."""
    state = OpenTransactions()

    def begun(_session: Session, transaction: SessionTransaction) -> None:
        if transaction.parent is None:
            state.count += 1

    def ended(_session: Session, transaction: SessionTransaction) -> None:
        if transaction.parent is None:
            state.count -= 1

    event.listen(Session, "after_transaction_create", begun)
    event.listen(Session, "after_transaction_end", ended)
    yield state
    event.remove(Session, "after_transaction_create", begun)
    event.remove(Session, "after_transaction_end", ended)
