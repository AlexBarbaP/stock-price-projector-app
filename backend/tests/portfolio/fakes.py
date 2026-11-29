"""Fakes of the portfolio outbound ports (use-case seam). Fake data only."""

from collections.abc import Mapping, Sequence
from datetime import datetime
from uuid import UUID

from app.portfolio.application.errors import ConcurrentChangeError, MarketDataUnavailableError
from app.portfolio.application.ports.outbound.broker_statement_parser import ColumnCheck
from app.portfolio.application.ports.outbound.symbol_catalog import CatalogSymbol
from app.portfolio.domain.imports import Import, ImportFormat, ImportProduct, ParseResult
from app.portfolio.domain.ledger import AccountLedger, SymbolLedger
from app.portfolio.domain.product_matching import Candidate, Listing, ProductMapping
from app.portfolio.domain.transaction import Transaction, TransactionSource
from app.ports.events import DomainEvent
from app.shared_kernel import Currency, SymbolId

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

    async def get_many(
        self, symbol_ids: Sequence[SymbolId | None]
    ) -> Mapping[SymbolId | None, SymbolLedger | AccountLedger]:
        return {s: await self.get(s) for s in dict.fromkeys(symbol_ids)}

    async def save_all(self, ledgers: Sequence[SymbolLedger | AccountLedger]) -> None:
        for ledger in ledgers:
            key = ledger.symbol_id if isinstance(ledger, SymbolLedger) else None
            if self._stored.get(key, ([], 0))[1] != ledger.version:
                raise ConcurrentChangeError
        for ledger in ledgers:
            await self.save(ledger)

    def transactions(self, symbol_id: SymbolId | None) -> list[Transaction]:
        return list(self._stored.get(symbol_id, ([], 0))[0])

    def all_transactions(self) -> list[Transaction]:
        return [tx for transactions, _ in self._stored.values() for tx in transactions]

    def symbol_ids(self) -> list[SymbolId | None]:
        return list(self._stored)


class InMemoryImportedReferences:
    """Fake `ImportedReferences` over what `InMemoryLedgers` holds; counts its calls."""

    def __init__(self, ledgers: InMemoryLedgers) -> None:
        self._ledgers = ledgers
        self.calls = 0

    async def existing(
        self, references: Sequence[tuple[TransactionSource, str]]
    ) -> Mapping[tuple[TransactionSource, str], datetime | None]:
        """No recording time: the in-memory ledgers keep none."""
        self.calls += 1
        stored = {
            (tx.source, tx.external_reference)
            for tx in self._ledgers.all_transactions()
            if tx.external_reference is not None
        }
        return dict.fromkeys((r for r in references if r in stored), None)


class FakeCatalog:
    """Fake `SymbolCatalog` over a fixed set of tracked Symbols."""

    def __init__(self, *tracked: SymbolId) -> None:
        self._tracked = set(tracked)

    def untrack(self, symbol_id: SymbolId) -> None:
        self._tracked.discard(symbol_id)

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

    def market_exchange(self, broker_code: str) -> str | None:
        return {"XET": "XETR", "EAM": "XAMS"}.get(broker_code)

    @property
    def format(self) -> ImportFormat:
        return self._format

    def detect(self, content: str) -> bool:
        return content.startswith(self._marker)

    def check_columns(self, content: str) -> ColumnCheck:
        """The marker stands for the header: missing unless the file starts with it."""
        looked_for = (self._marker,)
        return ColumnCheck(looked_for, () if self.detect(content) else looked_for)

    def parse(self, content: str) -> ParseResult:
        return self._result


class SwappableParser(FakeParser):
    """A fake parser whose result each upload sets."""

    def __init__(self) -> None:
        super().__init__(ImportFormat.DEGIRO_TRANSACTIONS, "FAKE", ParseResult((), (), ()))
        self.result = ParseResult((), (), ())

    def parse(self, content: str) -> ParseResult:
        return self.result

    def claim_as(self, format: ImportFormat) -> None:
        """Answer later uploads as this format (its rows must carry its source)."""
        self._format = format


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


class FakeLookup:
    """Fake `SymbolLookup` over a fixed list of tracked Symbols; counts its calls."""

    def __init__(self, *tracked: Candidate) -> None:
        self._tracked = list(tracked)
        self.isin_calls = 0

    async def find_by_isins(self, isins: Sequence[str]) -> Mapping[str, Sequence[Candidate]]:
        self.isin_calls += 1
        found: dict[str, list[Candidate]] = {}
        for c in self._tracked:
            if c.isin in isins:
                found.setdefault(c.isin, []).append(c)
        return found

    async def get(self, symbol_id: SymbolId) -> Candidate | None:
        return next((c for c in self._tracked if c.symbol_id == symbol_id), None)


class InMemoryMappings:
    """Fake `ProductMappingRepository`."""

    def __init__(self) -> None:
        self.stored: dict[tuple[TransactionSource, str, str], SymbolId] = {}

    async def remembered(self, items: Sequence[ImportProduct]) -> Mapping[str, SymbolId]:
        return {
            i.product_key: self.stored[key]
            for i in items
            if (key := (i.source, i.product.isin.value, i.product.exchange_code)) in self.stored
        }

    async def save(self, mapping: ProductMapping) -> None:
        self.stored[(mapping.source, mapping.isin, mapping.exchange_code)] = mapping.symbol_id


def tracked(isin: str, exchange: str, n: int = 1, currency: str = "EUR") -> Candidate:
    """A tracked Symbol (fake data); `n` makes its ID and ticker."""
    return Candidate(
        SymbolId(UUID(int=n)), isin, exchange, f"FAKE{n}.X", "Fake World Fund", Currency(currency)
    )


class FakeListingFinder:
    """Fake `ListingFinder` over fixed provider listings; records each ISIN asked for."""

    def __init__(self, *listings: Listing) -> None:
        self._listings = list(listings)
        self.calls: list[str] = []
        self.unavailable = False

    async def listings_of_isin(self, isin: str) -> Sequence[Listing]:
        self.calls.append(isin)
        if self.unavailable:
            raise MarketDataUnavailableError
        return [item for item in self._listings if item.isin == isin]
