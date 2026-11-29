"""Confirm an Import: write every new row in one unit of work, or nothing (spec 05).

A deliberate exception to "one command changes one aggregate" (Grill Decision 10): all-or-nothing
across the affected Symbol ledgers and the account ledger matters more than one aggregate per
command. Each ledger still checks its own rules, the Import is deleted in the same unit of work,
and the caller's transaction commits it all or rolls it all back.
"""

from collections import defaultdict
from collections.abc import Sequence
from dataclasses import dataclass
from uuid import UUID

from app.portfolio.application.api import ImportedTransaction, TransactionsImported
from app.portfolio.application.commands.import_session import live_import
from app.portfolio.application.commands.record_transaction import (
    RecordTransactionCommand,
    build_transaction,
)
from app.portfolio.application.errors import ImportNotConfirmableError
from app.portfolio.application.import_review import ImportReview, ImportReviewer
from app.portfolio.application.ports.outbound.imports import ImportRepository
from app.portfolio.application.ports.outbound.ledgers import LedgerRepository
from app.portfolio.application.ports.outbound.symbol_catalog import SymbolCatalog
from app.portfolio.domain.errors import NegativeHoldingError
from app.portfolio.domain.imports import Import, ImportProduct, ParsedRow, RowStatus
from app.portfolio.domain.ledger import AccountLedger, SymbolLedger
from app.portfolio.domain.transaction import EUR, Transaction, TransactionType
from app.ports.events import EventPublisher
from app.ports.ids import IdGenerator
from app.ports.symbol_lock import SymbolLock
from app.shared_kernel.clock import Clock
from app.shared_kernel.errors import InvalidValueError
from app.shared_kernel.symbol_id import SymbolId


@dataclass(frozen=True, slots=True)
class ConfirmResult:
    written: int
    skipped: int
    """Duplicates: rows whose fingerprint is already stored."""


@dataclass(frozen=True, slots=True)
class _Planned:
    position: int
    """The row's place in the preview, from 1."""
    row: ParsedRow
    tx: Transaction


@dataclass(frozen=True, slots=True)
class _Refusal:
    rows: tuple[int, ...]
    reason: str


def _describe(row: ParsedRow) -> str:
    what = "account fee" if row.product is None else f"{row.kind} {row.product.name}"
    return f"Line {row.line} ({what} on {row.trade_date.isoformat()})"


def _describe_all(group: Sequence[_Planned]) -> str:
    """The first row in full and how many more: a refusal can cover thousands of rows."""
    more = len(group) - 1
    return _describe(group[0].row) + (f" and {more} more row(s)" if more else "")


def _command(row: ParsedRow, symbol_id: SymbolId | None) -> RecordTransactionCommand:
    """The spec 04 command of a Parsed row: the fingerprint is the external reference."""
    if any(m is not None and m.currency != EUR for m in (row.price, row.amount, row.fees)):
        raise InvalidValueError("Only amounts in EUR can be imported.")
    return RecordTransactionCommand(
        type=TransactionType(row.kind.value),
        trade_date=row.trade_date,
        symbol_id=symbol_id,
        quantity=row.quantity,
        price=None if row.price is None else row.price.amount,
        amount=row.amount.amount,
        fees=row.fees.amount,
        source=row.source,
        external_reference=row.fingerprint,
    )


def _refuse(refusals: Sequence[_Refusal]) -> ImportNotConfirmableError:
    rows = tuple(sorted({n for r in refusals for n in r.rows}))
    return ImportNotConfirmableError(tuple(r.reason for r in refusals), rows)


class ConfirmImport:
    def __init__(
        self,
        imports: ImportRepository,
        reviewer: ImportReviewer,
        ledgers: LedgerRepository,
        catalog: SymbolCatalog,
        publisher: EventPublisher,
        clock: Clock,
        ids: IdGenerator,
        symbol_lock: SymbolLock,
    ) -> None:
        self._imports = imports
        self._reviewer = reviewer
        self._ledgers = ledgers
        self._catalog = catalog
        self._publisher = publisher
        self._clock = clock
        self._ids = ids
        self._symbol_lock = symbol_lock

    async def __call__(self, import_id: UUID) -> ConfirmResult:
        """Raises `ImportNotFoundError`, `ImportExpiredError`, `ImportNotConfirmableError` (while
        `can_confirm` is false, or when a ledger or Transaction rule refuses a row) or
        `ConcurrentChangeError`/`DuplicateTransactionError` (a racing change). A refused confirm
        writes nothing; any fault leaves the rollback to the caller's unit of work."""
        now = self._clock.now()
        imp = await live_import(self._imports, import_id, now)
        review = await self._reviewer(imp)
        confirmability = imp.confirmability(now, review.matches, review.statuses)
        if not confirmability.can_confirm:
            raise ImportNotConfirmableError(confirmability.reasons)
        planned, refusals = self._plan(imp, review)
        ledgers: list[SymbolLedger | AccountLedger] = []
        if planned:
            ledgers, more = await self._record(planned)
            refusals.extend(more)
        if refusals:
            raise _refuse(refusals)
        if planned:
            await self._ledgers.save_all(ledgers)
            await self._publisher.publish(
                TransactionsImported(
                    event_id=self._ids.new_id(),
                    occurred_at=self._clock.now(),
                    import_id=imp.import_id,
                    source=imp.format.source,
                    transactions=tuple(ImportedTransaction.of(p.tx) for p in planned),
                )
            )
        await self._imports.delete(imp.import_id)
        return ConfirmResult(written=len(planned), skipped=len(imp.rows) - len(planned))

    def _plan(self, imp: Import, review: ImportReview) -> tuple[list[_Planned], list[_Refusal]]:
        """A Transaction for every new row that spec 04's rules accept, and a named refusal for
        every other one."""
        symbols = {m.item.product_key: m.symbol_id for m in review.matches}
        planned: list[_Planned] = []
        refusals: list[_Refusal] = []
        rows = zip(imp.rows, review.statuses, strict=True)
        for position, (row, status) in enumerate(rows, start=1):
            if status is RowStatus.DUPLICATE:
                continue
            symbol_id = None
            if row.product is not None:
                symbol_id = symbols.get(ImportProduct(row.source, row.product).product_key)
            try:
                tx = build_transaction(self._ids.new_id(), _command(row, symbol_id))
                planned.append(_Planned(position, row, tx))
            except InvalidValueError as e:
                refusals.append(_Refusal((position,), f"{_describe(row)}: {e}"))
        return planned, refusals

    async def _record(
        self, planned: Sequence[_Planned]
    ) -> tuple[list[SymbolLedger | AccountLedger], list[_Refusal]]:
        """Lock the affected Symbols, check they are still tracked, then record each ledger's
        rows as one change: the ledgers, and a refusal per untracked Symbol or refused ledger.
        Nothing is saved here."""
        groups: defaultdict[SymbolId | None, list[_Planned]] = defaultdict(list)
        for p in planned:
            groups[p.tx.symbol_id].append(p)
        symbol_ids = [s for s in groups if s is not None]
        await self._symbol_lock.acquire_all(symbol_ids)
        tracked = set(await self._catalog.summaries(symbol_ids)) if symbol_ids else set[SymbolId]()
        refusals = [
            _Refusal(
                tuple(p.position for p in groups[s]),
                f"{_describe_all(groups[s])}: A matched Symbol is no longer tracked; "
                "match its product again.",
            )
            for s in symbol_ids
            if s not in tracked
        ]
        keys = [key for key in groups if key is None or key in tracked]
        ledgers = await self._ledgers.get_many(keys)
        refusals.extend(
            refusal
            for key in keys
            if (refusal := _record_group(ledgers[key], groups[key])) is not None
        )
        return [ledgers[key] for key in keys], refusals


def _record_group(ledger: SymbolLedger | AccountLedger, group: list[_Planned]) -> _Refusal | None:
    try:
        ledger.record_all([p.tx for p in group])
    except NegativeHoldingError as e:
        # Only new sells on or before the failing date can have caused it: buys never lower a
        # holding, and the stored rows were fine before.
        culprits = tuple(
            p.position
            for p in group
            if p.tx.type is TransactionType.SELL and p.tx.trade_date <= e.trade_date
        )
        named = ", ".join(_describe(p.row) for p in group if p.position in culprits)
        return _Refusal(culprits, f"{named}: {e}")
    except InvalidValueError as e:
        return _Refusal(tuple(p.position for p in group), f"{_describe_all(group)}: {e}")
    return None
