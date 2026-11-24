"""Command: the published `record_sell`, a manual sell through `RecordTransaction`."""

from app.portfolio.application.api import RecordSell, TransactionRecordedResult
from app.portfolio.application.commands.record_transaction import (
    RecordTransaction,
    RecordTransactionCommand,
)
from app.portfolio.domain.transaction import TransactionSource, TransactionType


async def record_sell(record: RecordTransaction, command: RecordSell) -> TransactionRecordedResult:
    """Raises what `RecordTransaction` raises (`NegativeHoldingError` on an oversell)."""
    tx = await record(
        RecordTransactionCommand(
            type=TransactionType.SELL,
            trade_date=command.trade_date,
            symbol_id=command.symbol_id,
            quantity=command.quantity,
            price=command.price,
            fees=command.fees,
            source=TransactionSource.MANUAL,
        )
    )
    return TransactionRecordedResult(transaction_id=tx.transaction_id)
