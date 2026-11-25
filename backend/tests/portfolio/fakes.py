"""Fakes of the portfolio outbound ports (use-case seam). Fake data only."""

from collections.abc import Mapping, Sequence
from datetime import datetime
from uuid import UUID

from app.portfolio.application.errors import ConcurrentChangeError
from app.portfolio.application.ports.outbound.symbol_catalog import CatalogSymbol
from app.portfolio.domain.imports import Import, ImportFormat, ParseResult
from app.portfolio.domain.ledger import AccountLedger, SymbolLedger
from app.portfolio.domain.transaction import Transaction
from app.ports.events import DomainEvent
from app.shared_kernel import SymbolId

FAKE_ISIN = "ZZTEST000004"


class InMemoryLedgers:
    """Fake `LedgerRepository`: ledgers by Symbol (None is the account ledger), version-checked."""

    def __init__(self) -> None:
        self._stored: dict[SymbolId | None, tuple[list[Transaction], int]] = {}
        self.saves = 0

    async def get(self, symbol_id: SymbolId | None) -> SymbolLedger | AccountLedger:
        transactions, version = self._stored.get(symbol_id, ([], 0))
        if symbol_id is None:
            return AccountLedger(transactions, version)
        return SymbolLedger(symbol_id, transactions, version)

    async def find_by_transaction(
        self, transaction_id: UUID
    ) -> SymbolLedger | AccountLedger | None:
        for symbol_id, (transactions, _) in self._stored.items():
            if any(tx.transaction_id == transaction_id for tx in transactions):
                return await self.get(symbol_id)
        return None

    async def save(self, ledger: SymbolLedger | AccountLedger) -> None:
        key = ledger.symbol_id if isinstance(ledger, SymbolLedger) else None
        _, stored_version = self._stored.get(key, ([], 0))
        if stored_version != ledger.version:
            raise ConcurrentChangeError
        self._stored[key] = (list(ledger.transactions), ledger.version + 1)
        self.saves += 1

    def transactions(self, symbol_id: SymbolId | None) -> list[Transaction]:
        return list(self._stored.get(symbol_id, ([], 0))[0])


class FakeCatalog:
    """Fake `SymbolCatalog` over a fixed set of tracked Symbols."""

    def __init__(self, *tracked: SymbolId) -> None:
        self._tracked = set(tracked)

    async def summaries(self, symbol_ids: Sequence[SymbolId]) -> Mapping[SymbolId, CatalogSymbol]:
        return {
            s: CatalogSymbol(symbol_id=s, isin=FAKE_ISIN, ticker="FAKE.DE", name="Fake World Fund")
            for s in symbol_ids
            if s in self._tracked
        }


class RecordingPublisher:
    """Fake `EventPublisher`."""

    def __init__(self) -> None:
        self.events: list[DomainEvent] = []

    async def publish(self, event: DomainEvent) -> None:
        self.events.append(event)

    async def publish_all(self, events: Sequence[DomainEvent]) -> None:
        self.events.extend(events)


class FakeParser:
    """Fake `BrokerStatementParser`: claims a file that starts with `marker`."""

    def __init__(self, format: ImportFormat, marker: str, result: ParseResult) -> None:
        self._format = format
        self._marker = marker
        self._result = result

    @property
    def format(self) -> ImportFormat:
        return self._format

    def detect(self, content: str) -> bool:
        return content.startswith(self._marker)

    def parse(self, content: str) -> ParseResult:
        return self._result


class InMemoryImports:
    """Fake `ImportRepository`."""

    def __init__(self) -> None:
        self._stored: dict[UUID, Import] = {}

    @property
    def count(self) -> int:
        return len(self._stored)

    def ids(self) -> list[UUID]:
        return list(self._stored)

    def stored(self) -> list[Import]:
        return list(self._stored.values())

    async def add(self, imp: Import) -> None:
        self._stored[imp.import_id] = imp

    async def get(self, import_id: UUID) -> Import | None:
        return self._stored.get(import_id)

    async def delete(self, import_id: UUID) -> None:
        self._stored.pop(import_id, None)

    async def delete_expired(self, now: datetime) -> None:
        self._stored = {k: v for k, v in self._stored.items() if not v.is_expired(now)}
