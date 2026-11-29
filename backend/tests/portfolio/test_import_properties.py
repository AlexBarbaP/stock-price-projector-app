"""Hypothesis properties of confirm with in-memory fakes (seam b, spec 05 Testing Decisions)."""

import asyncio
from datetime import date, timedelta
from decimal import Decimal

from hypothesis import event, given, settings
from hypothesis import strategies as st

from app.portfolio.application.errors import ImportNotConfirmableError
from app.portfolio.domain.imports import ParsedRow, RowKind
from tests.portfolio.test_import_confirm import ISIN_A, ISIN_B, SYMBOL_A, SYMBOL_B, Rig, trade

START = date(2024, 1, 1)
quantities = st.decimals(min_value=Decimal("0.000001"), max_value=Decimal(500), places=6)
prices = st.decimals(min_value=Decimal("0.0001"), max_value=Decimal(1000), places=4)


@st.composite
def ledger_rows(draw: st.DrawFn, isin: str, valid: bool) -> list[ParsedRow]:
    """One product's buys and sells in date order; when `valid`, no sell exceeds the shares
    held before it."""
    day, held, rows = START, Decimal(0), list[ParsedRow]()
    for n in range(draw(st.integers(min_value=0, max_value=12))):
        day += timedelta(days=draw(st.integers(min_value=0, max_value=30)))
        selling = held > 0 and draw(st.booleans()) if valid else draw(st.booleans())
        if selling and valid:
            quantity = draw(st.just(held) | st.decimals(Decimal("0.000001"), held, places=6))
        else:
            quantity = draw(quantities)
        kind = RowKind.SELL if selling else RowKind.BUY
        held += -quantity if selling else quantity
        price = str(draw(prices))
        rows.append(trade(kind, f"{isin}-{n}", str(quantity), price, isin=isin, on=day, fees="0"))
    return rows


@st.composite
def imports(draw: st.DrawFn, valid: bool = True) -> list[ParsedRow]:
    """Rows of two products, in any file order; at least one row, as an Import with nothing new
    cannot be confirmed."""
    rows = draw(ledger_rows(ISIN_A, valid)) + draw(ledger_rows(ISIN_B, valid))
    if not rows:
        rows = [trade(RowKind.BUY, f"{ISIN_A}-0", "1", "1", isin=ISIN_A, on=START, fees="0")]
    return draw(st.permutations(rows))


def _shares_never_negative(r: Rig) -> bool:
    return all(r.holding_shares(s.symbol_id) >= 0 for s in (SYMBOL_A, SYMBOL_B))


@settings(max_examples=60, deadline=None)
@given(imports())
def test_a_valid_import_is_written_whole_and_holdings_never_go_negative(rows: list[ParsedRow]):
    async def run() -> None:
        r = Rig()
        result = await r.confirm((await r.upload(*rows)).import_id)

        assert (result.written, result.skipped) == (len(rows), 0)
        assert _shares_never_negative(r)

    asyncio.run(run())


def _oversells(rows: list[ParsedRow]) -> bool:
    """The oracle: replaying each product by date, buys before sells on a day, does its
    running share count ever go below zero? Independent of the domain ledger."""
    for isin in (ISIN_A, ISIN_B):
        own = [r for r in rows if r.product is not None and str(r.product.isin) == isin]
        held = Decimal(0)
        for row in sorted(own, key=lambda r: (r.trade_date, r.kind is RowKind.SELL)):
            assert row.quantity is not None
            held += -row.quantity if row.kind is RowKind.SELL else row.quantity
            if held < 0:
                return True
    return False


@settings(max_examples=150, deadline=None)
@given(imports(valid=False))
def test_any_import_is_written_whole_or_not_at_all_and_never_oversells(rows: list[ParsedRow]):
    async def run() -> None:
        r = Rig()
        oversells = _oversells(rows)
        event(f"oversells={oversells}")
        try:
            await r.confirm((await r.upload(*rows)).import_id)
        except ImportNotConfirmableError:
            assert oversells, "refused an import that never oversells"
            assert r.ledgers.all_transactions() == []
            return
        assert not oversells, "confirmed an import that oversells"
        assert len(r.ledgers.all_transactions()) == len(rows)
        assert _shares_never_negative(r)

    asyncio.run(run())


@settings(max_examples=60, deadline=None)
@given(imports())
def test_confirming_the_same_rows_twice_is_refused_the_second_time(rows: list[ParsedRow]):
    async def run() -> None:
        r = Rig()
        await r.confirm((await r.upload(*rows)).import_id)
        before = r.ledgers.all_transactions()

        again = await r.upload(*rows)

        assert (again.new_count, again.duplicate_count) == (0, len(rows))
        try:
            await r.confirm(again.import_id)
        except ImportNotConfirmableError as e:
            assert e.reasons == ("Nothing new to import.",)
        else:
            raise AssertionError("confirmed an import with nothing new")
        assert r.ledgers.all_transactions() == before

    asyncio.run(run())
