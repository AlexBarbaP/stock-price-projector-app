"""When a Suggested sale's limit price is reached: the rule behind "Limit price reached"."""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass

from app.shared_kernel.money import Money
from app.shared_kernel.symbol_id import SymbolId
from app.withdrawal.domain.plan import SuggestedSale


@dataclass(frozen=True, slots=True)
class LimitHit:
    symbol_id: SymbolId
    close: Money
    limit_price: Money


def limit_price_reached(close: Money, limit_price: Money) -> bool:
    """The latest daily close at or above the limit price (equal counts), exact in Decimal."""
    return close >= limit_price


def limit_hits(sales: Sequence[SuggestedSale], closes: Mapping[SymbolId, Money]) -> list[LimitHit]:
    """The Suggested sales whose close reached their limit price, in plan order. A sale without
    a close, or with a close in another currency than its limit, is no hit."""
    hits: list[LimitHit] = []
    for sale in sales:
        close = closes.get(sale.symbol_id)
        if close is None or close.currency != sale.limit_price.currency:
            continue
        if limit_price_reached(close, sale.limit_price):
            hits.append(LimitHit(sale.symbol_id, close, sale.limit_price))
    return hits
