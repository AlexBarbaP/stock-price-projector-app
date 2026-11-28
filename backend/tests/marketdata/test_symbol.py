"""The Symbol aggregate: its invariants."""

from datetime import UTC, date, datetime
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


FINISHED = datetime(2026, 11, 24, 9, 31, tzinfo=UTC)
FIRST_DAY = date(2010, 5, 3)


def test_a_backfill_moves_from_pending_to_backfilling_to_complete():
    symbol = _symbol()

    symbol.start_backfill()
    assert symbol.backfill_state is BackfillState.BACKFILLING
    symbol.complete_backfill(FIRST_DAY, FINISHED)

    assert symbol.backfill_state is BackfillState.COMPLETE
    assert symbol.first_trading_date == FIRST_DAY
    assert symbol.backfill_finished_at == FINISHED


def test_a_failed_backfill_can_be_started_again():
    symbol = _symbol()
    symbol.start_backfill()

    symbol.fail_backfill()
    assert symbol.backfill_state is BackfillState.FAILED
    symbol.start_backfill()

    assert symbol.backfill_state is BackfillState.BACKFILLING


def test_completing_or_failing_a_backfill_that_never_started_is_refused():
    with pytest.raises(InvalidValueError):
        _symbol().complete_backfill(FIRST_DAY, FINISHED)
    with pytest.raises(InvalidValueError):
        _symbol().fail_backfill()


def test_a_naive_backfill_finish_time_is_refused_on_completion():
    symbol = _symbol()
    symbol.start_backfill()

    with pytest.raises(InvalidValueError):
        symbol.complete_backfill(FIRST_DAY, datetime(2026, 11, 24, 9, 31))


def test_a_complete_backfill_cannot_be_started_again():
    symbol = _symbol()
    symbol.start_backfill()
    symbol.complete_backfill(date(2010, 5, 3), datetime(2026, 11, 24, tzinfo=UTC))

    with pytest.raises(InvalidValueError):
        symbol.start_backfill()


def test_only_a_complete_backfill_can_be_restarted_and_it_completes_again():
    symbol = _symbol()
    with pytest.raises(InvalidValueError):
        symbol.restart_backfill()
    symbol.start_backfill()
    symbol.complete_backfill(FIRST_DAY, FINISHED)

    symbol.restart_backfill()
    assert symbol.backfill_state is BackfillState.BACKFILLING
    symbol.complete_backfill(FIRST_DAY, FINISHED)

    assert symbol.backfill_state is BackfillState.COMPLETE


def test_an_empty_refill_returns_a_complete_symbol_to_complete_and_only_while_backfilling():
    symbol = _symbol()
    symbol.start_backfill()
    symbol.complete_backfill(FIRST_DAY, FINISHED)
    with pytest.raises(InvalidValueError):
        symbol.keep_history_after_empty_refill()

    symbol.restart_backfill()
    symbol.keep_history_after_empty_refill()

    assert symbol.backfill_state is BackfillState.COMPLETE
    assert symbol.first_trading_date == FIRST_DAY
    assert symbol.backfill_finished_at == FINISHED
