from dataclasses import replace
from datetime import date
from uuid import UUID

import pytest

from app.shared_kernel.symbol_id import SymbolId
from app.withdrawal.application.history_stamp import HistoryStamp, SymbolHistoryStamp

A = SymbolId(UUID(int=1))
B = SymbolId(UUID(int=2))
BASE = SymbolHistoryStamp(A, date(2020, 1, 1), date(2024, 1, 1), 5)


def _entry(symbol: SymbolId, count: int) -> SymbolHistoryStamp:
    return SymbolHistoryStamp(symbol, date(2020, 1, 1), date(2024, 1, 1), count)


def test_stamp_is_equal_whatever_the_symbol_order() -> None:
    assert HistoryStamp([_entry(A, 5), _entry(B, 7)]) == HistoryStamp([_entry(B, 7), _entry(A, 5)])
    assert hash(HistoryStamp([_entry(A, 5), _entry(B, 7)])) == hash(
        HistoryStamp([_entry(B, 7), _entry(A, 5)])
    )


@pytest.mark.parametrize(
    "changed",
    [
        replace(BASE, first_day=date(2019, 1, 1)),
        replace(BASE, last_day=date(2024, 1, 2)),
        replace(BASE, count=6),
        replace(BASE, symbol_id=B),
    ],
    ids=["first_day", "last_day", "count", "symbol"],
)
def test_stamp_differs_when_any_field_of_the_history_differs(changed: SymbolHistoryStamp) -> None:
    assert HistoryStamp([BASE]) != HistoryStamp([changed])
