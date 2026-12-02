"""Money as the HTTP adapters show it: the amount at 2 decimals (ADR 0004)."""

from decimal import Decimal

from app.shared_kernel.money import Money
from app.shared_kernel.rounding import round_money


def eur(money: Money) -> Decimal:
    return round_money(money.amount)
