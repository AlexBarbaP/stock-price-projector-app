"""The venue name shown beside an exchange code (unit seam: a pure function)."""

import pytest

from app.marketdata.domain.venue import venue_name


@pytest.mark.parametrize(
    ("code", "name"),
    [
        ("XETR", "XETRA"),
        ("XAMS", "Euronext Amsterdam"),
        ("XLON", "London Stock Exchange"),
        ("XSWX", "SIX Swiss Exchange"),
    ],
)
def test_a_known_exchange_code_has_a_display_name(code: str, name: str):
    assert venue_name(code) == name


def test_an_unknown_exchange_code_is_shown_as_it_is():
    assert venue_name("NMS") == "NMS"
