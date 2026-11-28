from datetime import date
from uuid import UUID

from app.shared_kernel.symbol_id import SymbolId
from app.withdrawal.application.history_stamp import HistoryStamp, SymbolHistoryStamp

A = SymbolId(UUID(int=1))
B = SymbolId(UUID(int=2))


def _entry(symbol: SymbolId, count: int) -> SymbolHistoryStamp:
    return SymbolHistoryStamp(symbol, date(2020, 1, 1), date(2024, 1, 1), count)


def test_stamp_is_equal_whatever_the_symbol_order() -> None:
    assert HistoryStamp([_entry(A, 5), _entry(B, 7)]) == HistoryStamp([_entry(B, 7), _entry(A, 5)])
    assert hash(HistoryStamp([_entry(A, 5), _entry(B, 7)])) == hash(
        HistoryStamp([_entry(B, 7), _entry(A, 5)])
    )


def test_stamp_changes_when_a_close_is_added() -> None:
    assert HistoryStamp([_entry(A, 5)]) != HistoryStamp([_entry(A, 6)])
