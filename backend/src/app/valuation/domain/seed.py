"""Seed derivation for the Monte Carlo generator: same inputs, same seed, same numbers."""

from __future__ import annotations

import hashlib
from datetime import date

from app.shared_kernel.symbol_id import SymbolId
from app.valuation.domain.analysis_period import AnalysisPeriod
from app.valuation.domain.sell_window import SellWindow

_SEED_BYTES = 8


def derive_seed(
    symbol_id: SymbolId,
    period: AnalysisPeriod,
    window: SellWindow,
    last_date: date,
    salt: str = "",
) -> int:
    """SHA-256 of `symbol|period|window|last_date[|salt]`, first 8 bytes big-endian unsigned."""
    text = f"{symbol_id}|{period}|{window}|{last_date.isoformat()}"
    if salt:
        text = f"{text}|{salt}"
    digest = hashlib.sha256(text.encode()).digest()
    return int.from_bytes(digest[:_SEED_BYTES], "big")
