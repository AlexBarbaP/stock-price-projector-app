"""The Symbol aggregate: one exchange listing the owner added (spec 03).

Only EUR listings can be added. Backfill state starts `pending`; the backfill (a later ticket)
moves it on.
"""

from datetime import date, datetime
from enum import StrEnum

from app.marketdata.domain.errors import NonEurListingError
from app.shared_kernel.currency import Currency
from app.shared_kernel.errors import InvalidValueError
from app.shared_kernel.isin import ISIN
from app.shared_kernel.symbol_id import SymbolId

EUR = Currency("EUR")


class BackfillState(StrEnum):
    PENDING = "pending"
    BACKFILLING = "backfilling"
    COMPLETE = "complete"
    FAILED = "failed"


class Symbol:
    def __init__(
        self,
        symbol_id: SymbolId,
        isin: ISIN,
        exchange: str,
        ticker: str,
        name: str,
        currency: Currency,
        first_trading_date: date | None = None,
        backfill_state: BackfillState = BackfillState.PENDING,
        backfill_finished_at: datetime | None = None,
    ) -> None:
        if currency != EUR:
            raise NonEurListingError
        for label, value in (("exchange", exchange), ("ticker", ticker), ("name", name)):
            if not value.strip():
                raise InvalidValueError(f"A Symbol {label} must not be empty.")
        if backfill_finished_at is not None and backfill_finished_at.utcoffset() is None:
            raise InvalidValueError("backfill_finished_at must be timezone-aware.")
        self._symbol_id = symbol_id
        self._isin = isin
        self._exchange = exchange
        self._ticker = ticker
        self._name = name
        self._currency = currency
        self._first_trading_date = first_trading_date
        self._backfill_state = backfill_state
        self._backfill_finished_at = backfill_finished_at

    def start_backfill(self) -> None:
        """Begin (or restart) the price-history backfill: `backfilling`. Not for a complete one."""
        if self._backfill_state is BackfillState.COMPLETE:
            raise InvalidValueError("The backfill is already complete.")
        self._backfill_state = BackfillState.BACKFILLING

    def restart_backfill(self) -> None:
        """Backfill a complete Symbol's history again (to fill its Quoted closes): `backfilling`.

        Only for a complete one; it then completes or fails like any backfill."""
        if self._backfill_state is not BackfillState.COMPLETE:
            raise InvalidValueError("Only a complete backfill can be restarted.")
        self._backfill_state = BackfillState.BACKFILLING

    def complete_backfill(self, first_trading_date: date, finished_at: datetime) -> None:
        self._require_backfilling()
        if finished_at.utcoffset() is None:
            raise InvalidValueError("backfill_finished_at must be timezone-aware.")
        self._first_trading_date = first_trading_date
        self._backfill_finished_at = finished_at
        self._backfill_state = BackfillState.COMPLETE

    def keep_history_after_empty_refill(self) -> None:
        """A refill of a complete Symbol got no history: its stored history is intact, so it
        is `complete` again (not `failed`). Only while backfilling."""
        self._require_backfilling()
        self._backfill_state = BackfillState.COMPLETE

    def fail_backfill(self) -> None:
        self._require_backfilling()
        self._backfill_state = BackfillState.FAILED

    def _require_backfilling(self) -> None:
        if self._backfill_state is not BackfillState.BACKFILLING:
            raise InvalidValueError("The backfill has not started.")

    @property
    def symbol_id(self) -> SymbolId:
        return self._symbol_id

    @property
    def isin(self) -> ISIN:
        return self._isin

    @property
    def exchange(self) -> str:
        return self._exchange

    @property
    def ticker(self) -> str:
        return self._ticker

    @property
    def name(self) -> str:
        return self._name

    @property
    def currency(self) -> Currency:
        return self._currency

    @property
    def first_trading_date(self) -> date | None:
        return self._first_trading_date

    @property
    def backfill_state(self) -> BackfillState:
        return self._backfill_state

    @property
    def backfill_finished_at(self) -> datetime | None:
        return self._backfill_finished_at
