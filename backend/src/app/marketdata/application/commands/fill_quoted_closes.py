"""Command: fill the Quoted closes of Symbols stored before they were kept (ADR 0055).

Run at start. It finds every Symbol with a stored day lacking a Quoted close and backfills it
again through `BackfillPriceHistory`, so each one is reported like a backfill (state, and
`PriceUpdateFailed` with scope `backfill` on failure). A failed one is no longer complete, so the
daily run resumes it like any failed backfill. Once every stored day has its Quoted close, a run
finds nothing and calls nobody.
"""

from app.marketdata.application.commands.backfill_price_history import BackfillPriceHistory
from app.marketdata.application.ports.outbound.backfill_units import BackfillUnits


class FillQuotedCloses:
    def __init__(self, units: BackfillUnits, backfill: BackfillPriceHistory) -> None:
        self._units = units
        self._backfill = backfill

    async def __call__(self) -> int:
        """The provider calls made."""
        async with self._units.begin() as scope:
            lacking = await scope.prices.symbols_lacking_quoted_closes()
        calls = 0
        for symbol_id in lacking:
            calls += await self._backfill(symbol_id, fill_quoted_closes=True)
        return calls
