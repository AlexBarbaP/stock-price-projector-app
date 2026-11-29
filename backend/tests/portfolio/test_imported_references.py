"""SqlImportedReferences on real Postgres (adapter seam)."""

from datetime import UTC, date, datetime
from decimal import Decimal

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.platform.clock import FixedClock
from app.portfolio.adapters.outbound.imported_references import SqlImportedReferences
from app.portfolio.adapters.outbound.ledgers import SqlLedgerRepository
from app.portfolio.domain.ledger import SymbolLedger
from app.portfolio.domain.transaction import Transaction, TransactionSource, TransactionType
from tests.portfolio.builders import SYMBOL, eur, next_id
from tests.support.n_plus_one import query_budget

Sessions = async_sessionmaker[AsyncSession]
RECORDED = datetime(2026, 11, 24, 9, 30, tzinfo=UTC)
DEGIRO = TransactionSource.DEGIRO_IMPORT

# Two bind parameters a (source, reference) pair: one IN-list breaks Postgres's 32,767-parameter
# limit above 16,383 pairs.
ABOVE_THE_PARAMETER_LIMIT = 16_400


def _imported(reference: str, source: TransactionSource = DEGIRO) -> Transaction:
    return Transaction.trade(
        transaction_id=next_id(),
        type=TransactionType.BUY,
        trade_date=date(2026, 1, 5),
        symbol_id=SYMBOL,
        quantity=Decimal(1),
        price=eur("1"),
        fees=eur(0),
        source=source,
        external_reference=reference,
    )


async def test_existing_names_the_stored_pairs_among_more_than_one_statement_can_bind(
    sessions: Sessions,
):
    ledger = SymbolLedger(SYMBOL)
    ledger.record_all([_imported("stored-1"), _imported("stored-2", TransactionSource.IBKR_IMPORT)])
    async with sessions() as session, session.begin():
        await SqlLedgerRepository(session, FixedClock(RECORDED)).save(ledger)
    asked = [(DEGIRO, f"new-{n}") for n in range(ABOVE_THE_PARAMETER_LIMIT)]
    asked += [(DEGIRO, "stored-1"), (DEGIRO, "stored-2")]

    async with sessions() as session, session.begin():
        with query_budget() as counts:
            found = await SqlImportedReferences(session).existing(asked)

    assert found == {(DEGIRO, "stored-1"): RECORDED}
    assert sum(counts.values()) == 1
