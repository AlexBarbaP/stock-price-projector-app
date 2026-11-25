"""RFC 9457 problem details handlers."""

from collections.abc import Mapping
from http import HTTPStatus
from typing import Any

import structlog
from fastapi import FastAPI, Request
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.platform.middleware import CORRELATION_HEADER, CORRELATION_STATE_KEY

MEDIA_TYPE = "application/problem+json"
log = structlog.get_logger("errors")


class ProblemDetails(BaseModel):
    """RFC 9457 problem details, as every error response carries them (OpenAPI schema)."""

    type: str
    title: str
    status: int
    detail: str
    instance: str


class FieldError(BaseModel):
    """One invalid input: `loc` is the path (e.g. ["body", "password"]), `msg` is user-facing."""

    loc: list[str | int]
    msg: str
    type: str


class ValidationProblem(ProblemDetails):
    """A 422 problem listing the invalid fields."""

    errors: list[FieldError]


class ProblemError(Exception):
    """Raise from an inbound adapter to answer with a problem-details response.

    Raising (instead of returning a response) lets the request's transaction roll back.
    """

    def __init__(
        self,
        status: int,
        detail: str,
        headers: Mapping[str, str] | None = None,
        **extensions: Any,
    ) -> None:
        super().__init__(detail)
        self.status = status
        self.detail = detail
        self.headers = headers
        self.extensions = extensions


def validation_problem(field: str | None, msg: str, kind: str) -> ProblemError:
    """A 422 for one request-body field (`None`: the body as a whole), shaped like the
    framework's validation problems."""
    loc = ["body"] if field is None else ["body", field]
    return ProblemError(
        422,
        "Request validation failed.",
        errors=[{"loc": loc, "msg": msg, "type": kind}],
    )


def invalid_cursor_problem() -> ProblemError:
    """A 422 for a `cursor` query parameter no list endpoint of this API produced."""
    return ProblemError(
        422,
        "Request validation failed.",
        errors=[{"loc": ["query", "cursor"], "msg": "Invalid cursor.", "type": "cursor"}],
    )


def problem(
    request: Request,
    status: int,
    detail: str,
    headers: Mapping[str, str] | None = None,
    **extensions: Any,
) -> JSONResponse:
    body = {
        "type": "about:blank",
        "title": HTTPStatus(status).phrase,
        "status": status,
        "detail": detail,
        "instance": request.url.path,
        **extensions,
    }
    return JSONResponse(
        jsonable_encoder(body), status_code=status, media_type=MEDIA_TYPE, headers=headers
    )


def register_problem_handlers(app: FastAPI) -> None:
    @app.exception_handler(StarletteHTTPException)
    async def http_exc(request: Request, exc: StarletteHTTPException) -> JSONResponse:
        return problem(request, exc.status_code, str(exc.detail), headers=exc.headers)

    @app.exception_handler(ProblemError)
    async def problem_exc(request: Request, exc: ProblemError) -> JSONResponse:
        return problem(request, exc.status, exc.detail, headers=exc.headers, **exc.extensions)

    @app.exception_handler(RequestValidationError)
    async def validation_exc(request: Request, exc: RequestValidationError) -> JSONResponse:
        errors = [{"loc": list(e["loc"]), "msg": e["msg"], "type": e["type"]} for e in exc.errors()]
        return problem(request, 422, "Request validation failed.", errors=errors)

    @app.exception_handler(Exception)
    async def unhandled(request: Request, exc: Exception) -> JSONResponse:
        # Read from the request scope: ServerErrorMiddleware runs this handler outside
        # `CorrelationIdMiddleware`, whose log context is already cleared.
        reference_id = str(request.scope.get("state", {}).get(CORRELATION_STATE_KEY, ""))
        reference_id = reference_id or str(request.app.state.ids.new_id())
        route = request.scope.get("route")
        template = getattr(route, "path", None) or request.url.path
        log.error(
            "unhandled_exception",
            path=request.url.path,
            correlation_id=reference_id,
            exc_info=exc,
        )
        await request.app.state.error_reporter.report(
            exc, f"{request.method} {template}", reference_id
        )
        return problem(
            request,
            500,
            "An unexpected error occurred.",
            {CORRELATION_HEADER: reference_id},
            reference_id=reference_id,
        )
