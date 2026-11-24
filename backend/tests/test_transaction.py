"""The per-request transaction finishes before the response goes out (review 01-r1, S1).

ASGITransport waits for the whole app call, so an HTTP-client test cannot see the order.
These tests drive the ASGI app by hand and record when the transaction ends relative to
`http.response.start`.
"""

from collections.abc import AsyncGenerator, MutableMapping
from contextlib import asynccontextmanager
from typing import Any

from fastapi import Depends, FastAPI, HTTPException

from app.platform.database import DbSession


class _RecordingSession:
    def __init__(self, events: list[str]) -> None:
        self._events = events

    @asynccontextmanager
    async def begin(self) -> AsyncGenerator[None]:
        try:
            yield
        except BaseException:
            self._events.append("rollback")
            raise
        self._events.append("commit")


def _app_with(events: list[str]) -> FastAPI:
    @asynccontextmanager
    async def factory() -> AsyncGenerator[_RecordingSession]:
        yield _RecordingSession(events)

    app = FastAPI()
    app.state.session_factory = factory

    def use_case(session: DbSession) -> object:
        return session

    @app.post("/direct", status_code=201)
    async def direct(session: DbSession) -> None:  # pyright: ignore[reportUnusedFunction]
        events.append("endpoint")

    @app.post("/nested", status_code=201)
    async def nested(  # pyright: ignore[reportUnusedFunction]
        _: object = Depends(use_case),
    ) -> None:
        events.append("endpoint")

    @app.post("/conflict")
    async def conflict(session: DbSession) -> None:  # pyright: ignore[reportUnusedFunction]
        events.append("endpoint")
        raise HTTPException(409)

    return app


async def _call(app: FastAPI, path: str, events: list[str]) -> None:
    scope: dict[str, Any] = {
        "type": "http",
        "asgi": {"version": "3.0"},
        "http_version": "1.1",
        "method": "POST",
        "path": path,
        "raw_path": path.encode(),
        "root_path": "",
        "scheme": "http",
        "query_string": b"",
        "headers": [],
        "client": ("test", 1),
        "server": ("test", 80),
    }

    async def receive() -> MutableMapping[str, Any]:
        return {"type": "http.request", "body": b"", "more_body": False}

    async def send(message: MutableMapping[str, Any]) -> None:
        if message["type"] == "http.response.start":
            events.append(f"response {message['status']}")

    await app(scope, receive, send)


async def test_transaction_commits_before_the_response_is_sent() -> None:
    events: list[str] = []
    await _call(_app_with(events), "/direct", events)
    assert events == ["endpoint", "commit", "response 201"]


async def test_transaction_used_through_a_use_case_dependency_commits_before_the_response() -> None:
    events: list[str] = []
    await _call(_app_with(events), "/nested", events)
    assert events == ["endpoint", "commit", "response 201"]


async def test_transaction_rolls_back_before_a_409_response_is_sent() -> None:
    events: list[str] = []
    await _call(_app_with(events), "/conflict", events)
    assert events == ["endpoint", "rollback", "response 409"]
