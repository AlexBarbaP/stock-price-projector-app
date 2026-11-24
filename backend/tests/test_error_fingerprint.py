"""The fingerprint names the failure's place, never its message (spec 02, Grill Decision 12)."""

import json
from collections.abc import Generator
from contextlib import contextmanager

from app.platform.errors import fingerprint


def _raise_in_one(message: str) -> None:
    raise ValueError(message)


def _raise_in_another(message: str) -> None:
    raise ValueError(message)


def _caught(fn: object, message: str) -> BaseException:
    try:
        fn(message)  # type: ignore[operator]  # pyright: ignore[reportCallIssue]
    except ValueError as exc:
        return exc
    raise AssertionError("did not raise")


def test_the_message_does_not_change_the_fingerprint():
    first = _caught(_raise_in_one, "balance 1234.50 too low")
    second = _caught(_raise_in_one, "balance 99.00 too low")
    assert fingerprint(first) == fingerprint(second)


def test_a_different_raising_function_gives_a_different_fingerprint():
    assert fingerprint(_caught(_raise_in_one, "x")) != fingerprint(_caught(_raise_in_another, "x"))


def test_a_different_exception_class_gives_a_different_fingerprint():
    try:
        raise KeyError("x")
    except KeyError as key_error:
        other = key_error
    try:
        raise ValueError("x")
    except ValueError as value_error:
        same_place = value_error
    assert fingerprint(other) != fingerprint(same_place)


def test_an_exception_that_was_never_raised_still_has_a_fingerprint():
    assert fingerprint(RuntimeError("x")) == fingerprint(RuntimeError("y"))


def _app_helper(text: str) -> None:
    json.loads(text)  # raises inside a library frame


def _caught_via_app_frame(text: str) -> BaseException:
    try:
        _app_helper(text)
    except ValueError as exc:
        return exc
    raise AssertionError("did not raise")


@contextmanager
def _posing_as_app() -> Generator[None]:
    """Frames are named by `__name__`; pose this test module as `app.fake`."""
    original = globals()["__name__"]
    globals()["__name__"] = "app.fake"
    try:
        yield
    finally:
        globals()["__name__"] = original


def test_the_innermost_app_frame_wins_over_library_frames():
    exc = _caught_via_app_frame("not json")
    library_only = fingerprint(exc)  # no app frame: falls back to the library's raising frame

    with _posing_as_app():
        in_app = fingerprint(exc)
        same_place = fingerprint(_caught_via_app_frame("other text"))

    assert in_app != library_only
    assert in_app == same_place
