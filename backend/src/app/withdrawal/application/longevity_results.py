"""Result types of the Longevity projection, shared by the use case, its cache port and the
Lifetime snapshot command."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from enum import StrEnum

from app.shared_kernel.money import Money
from app.withdrawal.application.history_stamp import HistoryStamp
from app.withdrawal.domain.longevity import PESSIMISTIC_PERCENTILE, LongevityResult

LONGEVITY_PATHS = 10_000
"""Paths per Longevity projection (spec 11, Grill Decision 4)."""
LONGEVITY_HORIZON_MONTHS = 600
"""The 50-year horizon (spec 11, Grill Decision 4)."""


class LongevityStatus(StrEnum):
    OK = "ok"
    NO_TARGET = "no-target"
    """No target was passed and the current year has no Yearly target."""
    NO_HISTORY = "no-history"
    """Something is held, but the held Symbols share fewer than 3 days of closes."""


@dataclass(frozen=True, slots=True)
class LongevityKey:
    """What a Longevity projection depends on: the cache key (spec 11, Grill Decision 15)."""

    holdings_fingerprint: str
    target: Money
    paths: int
    horizon_months: int
    history_stamp: HistoryStamp
    """A new close or a backfill changes it, so a cached projection never outlives the history
    it was run on."""


@dataclass(frozen=True, slots=True)
class LongevityProjection:
    """`result` is set only with status `ok`; the history fields only when a simulation ran
    (never with no holdings). Rates are annual, 6 dp."""

    status: LongevityStatus
    target: Money | None
    what_if: bool
    result: LongevityResult | None = None
    paths: int = LONGEVITY_PATHS
    horizon_months: int = LONGEVITY_HORIZON_MONTHS
    pessimistic_percentile: int = PESSIMISTIC_PERCENTILE
    history_start: date | None = None
    last_price_date: date | None = None
    drift_annual: Decimal | None = None
    volatility_annual: Decimal | None = None
