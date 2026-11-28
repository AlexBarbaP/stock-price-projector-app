"""HTTP adapter of the identity module: the auth routes and the session cookie.

Collaborators that live for the whole app (Clock, ID and token generators, password hasher,
idle timeout) come from `app.state`, set by the composition root (`create_app`).
"""

from dataclasses import dataclass
from typing import Annotated
from uuid import UUID

import structlog
from fastapi import APIRouter, Depends, Request, Response, status
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.identity.adapters.outbound.accounts import (
    SqlAccountIdentifierReader,
    SqlAccountRepository,
    SqlRegistrationStatusReader,
)
from app.identity.adapters.outbound.sessions import SqlSessionRepository
from app.identity.application.commands.authenticate_session import (
    AuthenticateSession,
    NoSession,
)
from app.identity.application.commands.change_password import ChangePassword
from app.identity.application.commands.log_in import LogIn
from app.identity.application.commands.log_out import LogOut
from app.identity.application.commands.register_account import RegisterAccount
from app.identity.application.errors import (
    RegistrationClosedError,
    WrongCredentialsError,
    WrongCurrentPasswordError,
)
from app.identity.application.queries.current_account import GetCurrentAccount
from app.identity.application.queries.registration_status import GetRegistrationStatus
from app.identity.domain.account import (
    InvalidIdentifierError,
    PasswordPolicy,
    PasswordPolicyError,
)
from app.platform.database import DbSession
from app.platform.problems import (
    ProblemDetails,
    ProblemError,
    ValidationProblem,
    validation_problem,
)

log = structlog.get_logger("auth")

# Operation IDs reachable without a session (the routes on `public_router`); every other
# operation requires one. `tests/identity/test_every_endpoint.py` reads this allowlist.
PUBLIC_OPERATIONS = frozenset({"getRegistrationStatus", "registerAccount", "logIn"})

SESSION_COOKIE = "spp_session"
# RFC 9110: a 401 names a challenge. The credential is the session cookie, so the scheme is
# a private one, "Session".
CHALLENGE = {"WWW-Authenticate": "Session"}
WRONG_CREDENTIALS = "Wrong username or password."
AUTHENTICATION_REQUIRED = "Authentication required."
WRONG_CURRENT_PASSWORD = "Current password is incorrect."  # noqa: S105 - a message, not a secret

public_router = APIRouter(prefix="/auth", tags=["auth"])
# Needs a session: mounted on `api_v1`, which carries `require_session`.
session_router = APIRouter(prefix="/auth", tags=["auth"])


class RegistrationStatusResponse(BaseModel):
    open: bool
    password_min_length: int


class RegisterAccountRequest(BaseModel):
    identifier: str
    password: str


class LogInRequest(BaseModel):
    identifier: str
    password: str


class SessionResponse(BaseModel):
    identifier: str


class ChangePasswordRequest(BaseModel):
    current_password: str
    new_password: str


def _register_account(request: Request, session: DbSession) -> RegisterAccount:
    state = request.app.state
    return RegisterAccount(
        SqlAccountRepository(session), state.password_hasher, state.clock, state.ids
    )


def _log_in(request: Request, session: DbSession) -> LogIn:
    state = request.app.state
    return LogIn(
        SqlAccountRepository(session),
        SqlSessionRepository(session),
        state.password_hasher,
        state.tokens,
        state.clock,
        state.session_idle_timeout,
    )


def _log_out(session: DbSession) -> LogOut:
    return LogOut(SqlSessionRepository(session))


@dataclass(frozen=True)
class AuthenticatedSession:
    """The live session `require_session` verified: its account and the token presented."""

    account_id: UUID
    token: str


async def require_session(request: Request) -> AuthenticatedSession:
    """FastAPI dependency: the request's live session, else a 401 problem.

    `api_v1` carries it, so every router mounted there is protected without opting in. It
    runs in its own transaction, committed before the 401 is raised: the touch of a live
    session and the deletion of an expired one must not roll back with the request.
    The body is the same for a missing, unknown or expired session.
    """
    state = request.app.state
    token = _presented_token(request)
    factory: async_sessionmaker[AsyncSession] = state.session_factory
    async with factory() as session, session.begin():
        authenticate = AuthenticateSession(
            SqlSessionRepository(session), state.clock, state.session_idle_timeout
        )
        account_id = await authenticate(token)
    if isinstance(account_id, NoSession) or not token:
        if token:
            log.info("auth.session_expired")
        raise ProblemError(401, AUTHENTICATION_REQUIRED, headers=CHALLENGE)
    return AuthenticatedSession(account_id, token)


CurrentSession = Annotated[AuthenticatedSession, Depends(require_session)]


def _current_account_id(session: CurrentSession) -> UUID:
    return session.account_id


CurrentAccountId = Annotated[UUID, Depends(_current_account_id)]


def _change_password(request: Request, session: DbSession) -> ChangePassword:
    return ChangePassword(
        SqlAccountRepository(session),
        SqlSessionRepository(session),
        request.app.state.password_hasher,
    )


def _get_current_account(session: DbSession) -> GetCurrentAccount:
    return GetCurrentAccount(SqlAccountIdentifierReader(session))


def _presented_token(request: Request) -> str | None:
    return request.cookies.get(SESSION_COOKIE)


def _get_registration_status(session: DbSession) -> GetRegistrationStatus:
    return GetRegistrationStatus(SqlRegistrationStatusReader(session))


@public_router.get("/registration")
async def get_registration_status(
    query: Annotated[GetRegistrationStatus, Depends(_get_registration_status)],
) -> RegistrationStatusResponse:
    return RegistrationStatusResponse(
        open=(await query()).open, password_min_length=PasswordPolicy.MIN_LENGTH
    )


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


@public_router.post(
    "/login",
    status_code=status.HTTP_204_NO_CONTENT,
    response_class=Response,
    responses={401: {"model": ProblemDetails, "description": "Wrong username or password"}},
)
async def log_in(
    request: Request,
    body: LogInRequest,
    command: Annotated[LogIn, Depends(_log_in)],
) -> Response:
    """Start a fresh session and set its cookie. A session presented here is ended first."""
    try:
        token = await command(body.identifier, body.password, _presented_token(request))
    except WrongCredentialsError as e:
        log.info("auth.login_failed")
        raise ProblemError(401, WRONG_CREDENTIALS, headers=CHALLENGE) from e
    log.info("auth.login_succeeded")
    response = Response(status_code=status.HTTP_204_NO_CONTENT)
    # No Max-Age: a browser-session cookie; the server decides expiry.
    response.set_cookie(
        SESSION_COOKIE, token, path="/", httponly=True, secure=True, samesite="strict"
    )
    return response


@session_router.post("/logout", status_code=status.HTTP_204_NO_CONTENT, response_class=Response)
async def log_out(request: Request, command: Annotated[LogOut, Depends(_log_out)]) -> Response:
    await command(_presented_token(request))
    log.info("auth.logged_out")
    response = Response(status_code=status.HTTP_204_NO_CONTENT)
    response.delete_cookie(SESSION_COOKIE, path="/", httponly=True, secure=True, samesite="strict")
    return response


@session_router.put(
    "/password",
    status_code=status.HTTP_204_NO_CONTENT,
    response_class=Response,
    responses={
        400: {"model": ProblemDetails, "description": "Current password is incorrect"},
        422: {"model": ValidationProblem, "description": "New password breaks the policy"},
    },
)
async def change_password(
    body: ChangePasswordRequest,
    session: CurrentSession,
    command: Annotated[ChangePassword, Depends(_change_password)],
) -> Response:
    """Replace the password and end every other session; this session stays logged in."""
    try:
        await command(session.account_id, session.token, body.current_password, body.new_password)
    except WrongCurrentPasswordError as e:
        raise ProblemError(400, WRONG_CURRENT_PASSWORD) from e
    except PasswordPolicyError as e:
        raise validation_problem("new_password", str(e), "password_policy") from e
    log.info("auth.password_changed")
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@session_router.get("/session")
async def get_session(
    account_id: CurrentAccountId,
    current_account: Annotated[GetCurrentAccount, Depends(_get_current_account)],
) -> SessionResponse:
    """The identifier of the logged-in account (`require_session` has touched the session)."""
    account = await current_account(account_id)
    if account is None:
        raise ProblemError(401, AUTHENTICATION_REQUIRED, headers=CHALLENGE)
    return SessionResponse(identifier=account.identifier)
