"""HTTP adapter of the withdrawal module: the Withdrawal year and the Withdrawal settings."""

from __future__ import annotations

from decimal import Decimal
from typing import Annotated

from fastapi import APIRouter, Depends, Path
from pydantic import BaseModel, Field

from app.platform.database import DbSession
from app.platform.problems import ProblemError, ValidationProblem
from app.shared_kernel.errors import InvalidValueError
from app.shared_kernel.rounding import round_money
from app.withdrawal.adapters.outbound.stores import (
    SqlWithdrawalSettingsRepository,
    SqlWithdrawalYearRepository,
)
from app.withdrawal.application.get_withdrawal_settings import GetWithdrawalSettings
from app.withdrawal.application.get_withdrawal_year import GetWithdrawalYear, WithdrawalYearView
from app.withdrawal.application.set_valuation_scaling import SetValuationScaling
from app.withdrawal.application.set_yearly_target import SetYearlyTarget
from app.withdrawal.domain.withdrawal_settings import (
    MAX_MULTIPLIER,
    MULTIPLIER_DP,
    WithdrawalSettings,
)
from app.withdrawal.domain.withdrawal_year import MAX_YEAR, MIN_YEAR

# Needs a session: mounted on `api_v1`, which carries `require_session`.
router = APIRouter(prefix="/withdrawal", tags=["withdrawal"])

type YearPath = Annotated[int, Path(ge=MIN_YEAR, le=MAX_YEAR)]
type Multiplier = Annotated[
    Decimal, Field(ge=0, le=MAX_MULTIPLIER, decimal_places=MULTIPLIER_DP, allow_inf_nan=False)
]


class WithdrawalYearRequest(BaseModel):
    target: Annotated[Decimal, Field(ge=0, max_digits=12, decimal_places=2, allow_inf_nan=False)]
    """Yearly target in EUR."""
    dividends_count: bool = True
    """Whether dividends received in the year count as withdrawn."""


class WithdrawalYearResponse(BaseModel):
    year: int
    target: Decimal | None
    """Null while no target is set for the year."""
    dividends_count: bool
    previous_target: Decimal | None
    """The previous year's target, read-only, to prefill the form."""

    @classmethod
    def of(cls, view: WithdrawalYearView) -> WithdrawalYearResponse:
        return cls(
            year=view.year,
            target=view.target,
            dividends_count=view.dividends_count,
            previous_target=view.previous_target,
        )


class ScalingBody(BaseModel):
    """Multiplier of the month's base amount by portfolio label, 0 to 3 with 2 decimals."""

    overpriced: Multiplier
    on_price: Multiplier
    underpriced: Multiplier


class WithdrawalSettingsBody(BaseModel):
    scaling: ScalingBody


def _shown(multiplier: Decimal) -> Decimal:
    """Always two decimals, so a write and the read after it look the same."""
    return round_money(multiplier)


def _settings_body(settings: WithdrawalSettings) -> WithdrawalSettingsBody:
    return WithdrawalSettingsBody(
        scaling=ScalingBody(
            overpriced=_shown(settings.overpriced),
            on_price=_shown(settings.on_price),
            underpriced=_shown(settings.underpriced),
        )
    )


def _unprocessable(error: InvalidValueError, field: str) -> ProblemError:
    return ProblemError(
        422,
        "Request validation failed.",
        errors=[{"loc": ["body", field], "msg": str(error), "type": "value_error"}],
    )


def _get_year(session: DbSession) -> GetWithdrawalYear:
    return GetWithdrawalYear(SqlWithdrawalYearRepository(session))


def _set_target(session: DbSession) -> SetYearlyTarget:
    return SetYearlyTarget(SqlWithdrawalYearRepository(session))


def _get_settings(session: DbSession) -> GetWithdrawalSettings:
    return GetWithdrawalSettings(SqlWithdrawalSettingsRepository(session))


def _set_scaling(session: DbSession) -> SetValuationScaling:
    return SetValuationScaling(SqlWithdrawalSettingsRepository(session))


@router.get("/years/{year}")
async def get_withdrawal_year(
    year: YearPath, query: Annotated[GetWithdrawalYear, Depends(_get_year)]
) -> WithdrawalYearResponse:
    """An unset year answers 200 with a null target."""
    return WithdrawalYearResponse.of(await query(year))


@router.put("/years/{year}", responses={422: {"model": ValidationProblem}})
async def put_withdrawal_year(
    year: YearPath,
    body: WithdrawalYearRequest,
    command: Annotated[SetYearlyTarget, Depends(_set_target)],
    query: Annotated[GetWithdrawalYear, Depends(_get_year)],
) -> WithdrawalYearResponse:
    try:
        await command(year=year, target=body.target, dividends_count=body.dividends_count)
    except InvalidValueError as e:
        raise _unprocessable(e, "target") from e
    return WithdrawalYearResponse.of(await query(year))


@router.get("/settings")
async def get_withdrawal_settings(
    query: Annotated[GetWithdrawalSettings, Depends(_get_settings)],
) -> WithdrawalSettingsBody:
    return _settings_body(await query())


@router.put("/settings", responses={422: {"model": ValidationProblem}})
async def put_withdrawal_settings(
    body: WithdrawalSettingsBody,
    command: Annotated[SetValuationScaling, Depends(_set_scaling)],
) -> WithdrawalSettingsBody:
    try:
        settings = await command(**body.scaling.model_dump())
    except InvalidValueError as e:
        raise _unprocessable(e, "scaling") from e
    return _settings_body(settings)
