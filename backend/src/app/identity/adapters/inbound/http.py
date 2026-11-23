"""HTTP adapter of the identity module: the auth routes and the session cookie.

Collaborators that live for the whole app (Clock, ID and token generators, password hasher,
idle timeout) come from `app.state`, set by the composition root (`create_app`).
"""

from typing import Annotated

import structlog
from fastapi import APIRouter, Depends, Request, Response, status
from pydantic import BaseModel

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
from app.identity.application.commands.log_in import LogIn
from app.identity.application.commands.log_out import LogOut
from app.identity.application.commands.register_account import RegisterAccount
from app.identity.application.errors import RegistrationClosedError, WrongCredentialsError
from app.identity.application.queries.current_account import GetCurrentAccount
from app.identity.application.queries.registration_status import GetRegistrationStatus
from app.identity.domain.account import InvalidIdentifierError, PasswordPolicyError
from app.platform.database import DbSession
from app.platform.problems import (
    ProblemDetails,
    ProblemError,
    ValidationProblem,
    problem,
    validation_problem,
)

log = structlog.get_logger("auth")

# Operation IDs reachable without a session; every other operation requires one (ticket 03).
PUBLIC_OPERATIONS = frozenset({"getRegistrationStatus", "registerAccount", "logIn"})

SESSION_COOKIE = "spp_session"
WRONG_CREDENTIALS = "Wrong username or password."
AUTHENTICATION_REQUIRED = "Authentication required."

public_router = APIRouter(prefix="/auth", tags=["auth"])
# Needs a session: mounted on `api_v1`, which ticket 03 protects with `require_session`.
session_router = APIRouter(prefix="/auth", tags=["auth"])


class RegistrationStatusResponse(BaseModel):
    open: bool


class RegisterAccountRequest(BaseModel):
    identifier: str
    password: str


class LogInRequest(BaseModel):
    identifier: str
    password: str


class SessionResponse(BaseModel):
    identifier: str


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


def _authenticate_session(request: Request, session: DbSession) -> AuthenticateSession:
    state = request.app.state
    return AuthenticateSession(
        SqlSessionRepository(session), state.clock, state.session_idle_timeout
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
        raise ProblemError(401, WRONG_CREDENTIALS) from e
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


@session_router.get(
    "/session",
    response_model=SessionResponse,
    responses={401: {"model": ProblemDetails, "description": "No live session"}},
)
async def get_session(
    request: Request,
    authenticate: Annotated[AuthenticateSession, Depends(_authenticate_session)],
    current_account: Annotated[GetCurrentAccount, Depends(_get_current_account)],
) -> Response | SessionResponse:
    """The identifier of the logged-in account; touches the session."""
    account_id = await authenticate(_presented_token(request))
    if account_id is NoSession.EXPIRED:
        log.info("auth.session_expired")
    account = None if isinstance(account_id, NoSession) else await current_account(account_id)
    if account is None:
        # Returned, not raised: the transaction must commit an expired session's deletion.
        return problem(request, 401, AUTHENTICATION_REQUIRED)
    return SessionResponse(identifier=account.identifier)
