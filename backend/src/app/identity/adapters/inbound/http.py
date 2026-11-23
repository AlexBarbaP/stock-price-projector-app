"""HTTP adapter of the identity module: the public auth routes."""

from typing import Annotated

import structlog
from fastapi import APIRouter, Depends, Request, Response, status
from pydantic import BaseModel

from app.identity.adapters.outbound.accounts import (
    SqlAccountRepository,
    SqlRegistrationStatusReader,
)
from app.identity.adapters.outbound.password_hasher import Argon2idPasswordHasher
from app.identity.application.commands.register_account import RegisterAccount
from app.identity.application.errors import RegistrationClosedError
from app.identity.application.queries.registration_status import GetRegistrationStatus
from app.identity.domain.account import InvalidIdentifierError, PasswordPolicyError
from app.platform.database import DbSession
from app.platform.problems import (
    ProblemDetails,
    ProblemError,
    ValidationProblem,
    validation_problem,
)

log = structlog.get_logger("auth")

# Operation IDs reachable without a session; every other operation requires one (ticket 03).
PUBLIC_OPERATIONS = frozenset({"getRegistrationStatus", "registerAccount"})

public_router = APIRouter(prefix="/auth", tags=["auth"])

_hasher = Argon2idPasswordHasher()


class RegistrationStatusResponse(BaseModel):
    open: bool


class RegisterAccountRequest(BaseModel):
    identifier: str
    password: str


def _register_account(request: Request, session: DbSession) -> RegisterAccount:
    state = request.app.state
    return RegisterAccount(SqlAccountRepository(session), _hasher, state.clock, state.ids)


def _get_registration_status(session: DbSession) -> GetRegistrationStatus:
    return GetRegistrationStatus(SqlRegistrationStatusReader(session))


@public_router.get("/registration")
async def get_registration_status(
    query: Annotated[GetRegistrationStatus, Depends(_get_registration_status)],
) -> RegistrationStatusResponse:
    return RegistrationStatusResponse(open=(await query()).open)


@public_router.post(
    "/register",
    status_code=status.HTTP_201_CREATED,
    response_class=Response,
    responses={
        409: {"model": ProblemDetails, "description": "An account already exists"},
        422: {"model": ValidationProblem, "description": "Invalid identifier or password"},
    },
)
async def register_account(
    body: RegisterAccountRequest,
    command: Annotated[RegisterAccount, Depends(_register_account)],
) -> Response:
    try:
        await command(body.identifier, body.password)
    except InvalidIdentifierError as e:
        raise validation_problem("identifier", str(e), "identifier") from e
    except PasswordPolicyError as e:
        raise validation_problem("password", str(e), "password_policy") from e
    except RegistrationClosedError as e:
        raise ProblemError(409, "Registration is closed: the account already exists.") from e
    log.info("auth.registered")
    return Response(status_code=status.HTTP_201_CREATED)
