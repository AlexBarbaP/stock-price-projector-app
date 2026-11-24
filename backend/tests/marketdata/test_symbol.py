"""The Symbol aggregate: its invariants."""

from datetime import datetime
from uuid import UUID

import pytest

from app.marketdata.domain.errors import NonEurListingError
from app.marketdata.domain.symbol import BackfillState, Symbol
from app.shared_kernel.errors import InvalidValueError
from app.shared_kernel.isin import ISIN
from app.shared_kernel.symbol_id import SymbolId
from tests.marketdata.fakes import EUR, FAKE_ISIN, USD


def _symbol(**overrides: object) -> Symbol:
    args: dict[str, object] = {
        "symbol_id": SymbolId(UUID(int=1)),
        "isin": ISIN(FAKE_ISIN),
        "exchange": "XETR",
        "ticker": "FAKE.DE",
        "name": "Fake World Fund",
        "currency": EUR,
    }
    return Symbol(**{**args, **overrides})  # pyright: ignore[reportArgumentType]


def test_a_new_symbol_is_pending_with_no_first_trading_date():
    symbol = _symbol()

    assert symbol.backfill_state is BackfillState.PENDING
    assert symbol.first_trading_date is None
    assert symbol.backfill_finished_at is None


def test_a_non_eur_currency_is_rejected_with_the_reason():
    with pytest.raises(NonEurListingError) as raised:
        _symbol(currency=USD)

    assert str(raised.value) == "Only EUR listings can be added"


def test_a_blank_ticker_is_rejected():
    with pytest.raises(InvalidValueError):
        _symbol(ticker=" ")


def test_a_naive_backfill_finish_time_is_rejected():
    with pytest.raises(InvalidValueError):
        _symbol(backfill_finished_at=datetime(2026, 11, 24, 9, 0))
