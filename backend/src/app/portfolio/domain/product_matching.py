"""Product matching: which tracked Symbol an imported Product is (Grill Decisions 11 and 12).

Pure rules; the lookups happen in the application layer.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from enum import StrEnum

from app.portfolio.domain.imports import ImportProduct
from app.portfolio.domain.transaction import EUR, TransactionSource
from app.shared_kernel.currency import Currency
from app.shared_kernel.symbol_id import SymbolId


class MatchState(StrEnum):
    MATCHED = "matched"
    AMBIGUOUS = "ambiguous"
    MISSING = "missing"
    NON_EUR = "non-eur"


@dataclass(frozen=True, slots=True)
class ProductMapping:
    """A remembered choice: source + ISIN + broker exchange code -> Symbol."""

    source: TransactionSource
    isin: str
    exchange_code: str
    symbol_id: SymbolId


@dataclass(frozen=True, slots=True)
class Candidate:
    """A tracked Symbol the Product may be."""

    symbol_id: SymbolId
    isin: str
    exchange: str
    ticker: str
    name: str
    currency: Currency


@dataclass(frozen=True, slots=True)
class ProductMatch:
    item: ImportProduct
    state: MatchState
    symbol_id: SymbolId | None
    candidates: tuple[Candidate, ...]
    reason: str | None
    """Why the Import can't be confirmed; None when matched."""

    @property
    def product_key(self) -> str:
        return self.item.product_key

    @property
    def listing(self) -> Candidate | None:
        """The matched Symbol among the candidates; None until the Product is matched."""
        return next((c for c in self.candidates if c.symbol_id == self.symbol_id), None)


@dataclass(frozen=True, slots=True)
class MatchCounts:
    """An Import's Products counted by match state."""

    total: int
    matched: int
    ambiguous: int
    missing: int
    non_eur: int

    @property
    def unresolved(self) -> int:
        """Every Product not matched."""
        return self.total - self.matched

    @classmethod
    def of(cls, matches: Sequence[ProductMatch]) -> MatchCounts:
        states = [m.state for m in matches]
        return cls(
            total=len(states),
            matched=states.count(MatchState.MATCHED),
            ambiguous=states.count(MatchState.AMBIGUOUS),
            missing=states.count(MatchState.MISSING),
            non_eur=states.count(MatchState.NON_EUR),
        )


def match_product(
    item: ImportProduct,
    remembered: SymbolId | None,
    candidates: Sequence[Candidate],
    market_exchange: str | None,
) -> ProductMatch:
    """`candidates` are the tracked Symbols with the Product's ISIN; `market_exchange` is the
    Market Data exchange its broker code maps to (None when the code is unknown)."""
    name = item.product.name
    if not item.is_eur:
        return ProductMatch(
            item,
            MatchState.NON_EUR,
            None,
            (),
            f"{name} trades in {item.product.currency.code}; only EUR products can be imported.",
        )
    found = tuple(candidates)
    if remembered is not None and any(c.symbol_id == remembered for c in found):
        return ProductMatch(item, MatchState.MATCHED, remembered, found, None)
    on_exchange = [
        c for c in found if market_exchange is not None and c.exchange == market_exchange
    ]
    if len(on_exchange) == 1:
        return ProductMatch(item, MatchState.MATCHED, on_exchange[0].symbol_id, found, None)
    if not found:
        return ProductMatch(
            item,
            MatchState.MISSING,
            None,
            found,
            f"No tracked Symbol for {name} ({item.product.isin.value}); add the listing.",
        )
    return ProductMatch(item, MatchState.AMBIGUOUS, None, found, f"Choose the Symbol for {name}.")


@dataclass(frozen=True, slots=True)
class Listing:
    """One security on one exchange as the market-data provider reports it."""

    isin: str
    exchange: str
    ticker: str
    name: str
    currency: Currency


@dataclass(frozen=True, slots=True)
class ListingSuggestion:
    """The listing a missing Product most likely is, or why there is none."""

    product_key: str
    listing: Listing | None
    reason: str | None
    """Why there is no suggestion; None when there is one."""


def suggest_listing(
    item: ImportProduct, listings: Sequence[Listing], market_exchange: str | None
) -> ListingSuggestion:
    """The single EUR listing of the Product's ISIN on `market_exchange`, else no suggestion.

    `listings` are the provider's listings of the Product's ISIN; `market_exchange` is the
    Market Data exchange its broker code maps to (None when the code is unknown)."""
    key = item.product_key
    if market_exchange is None:
        return ListingSuggestion(
            key, None, f"The broker exchange {item.product.exchange_code} is not known"
        )
    found = [
        candidate
        for candidate in listings
        if candidate.isin == item.product.isin.value
        and candidate.exchange == market_exchange
        and candidate.currency == EUR
    ]
    if len(found) == 1:
        return ListingSuggestion(key, found[0], None)
    if not found:
        return ListingSuggestion(key, None, f"No EUR listing found on {market_exchange}")
    return ListingSuggestion(key, None, f"Several EUR listings found on {market_exchange}")
