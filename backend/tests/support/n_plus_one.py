"""N+1 detector (spec 00b, P2): fail a test when one query shape repeats too often in a scope.

A scope is one HTTP request made through the test client (wired by the autouse fixture in
`tests/conftest.py`) or one explicit use-case block (`with query_budget():`). SQL is normalised
to a shape (literals, bind parameters and IN-lists stripped, whitespace collapsed); any shape
executed more than `REPEAT_THRESHOLD` times inside one scope raises `NPlusOneError`.

Savepoint control statements (`SAVEPOINT`, `RELEASE SAVEPOINT`, `ROLLBACK TO SAVEPOINT`) are not
counted. SQLAlchemy restarts its savepoint numbering in each transaction, so a dispatcher with one
savepoint per handler call, one transaction per subscriber module, repeats one shape by design.
This is safe: they are transaction control, and any data query inside a savepoint is still counted.

Test support only: production code must not import this.
"""

import re
from collections import Counter
from collections.abc import Generator
from contextlib import contextmanager
from contextvars import ContextVar
from typing import Any

from sqlalchemy import event
from sqlalchemy.engine import Engine

# Agentic workflow PRD, Parameters table: "N+1 repeat threshold: 3 runs of one query shape
# per request or use case". More than this many runs of one shape fails.
REPEAT_THRESHOLD = 3

_STRING_LITERAL = re.compile(r"'(?:[^']|'')*'")
_BIND_PARAM = re.compile(r"\$\d+(?:::\w+(?:\[\])?)?|%\(\w+\)s|%s|:\w+(?![\w:])")
_NUMBER = re.compile(r"(?<![\w.$])\d+(?:\.\d+)?(?![\w.])")
_IN_LIST = re.compile(r"\bin\s*\(\s*\?(?:\s*,\s*\?)*\s*\)")
_WHITESPACE = re.compile(r"\s+")


def normalise_sql(sql: str) -> str:
    """Reduce a statement to its shape so repeats with different values compare equal."""
    shape = _STRING_LITERAL.sub("?", sql)
    shape = _BIND_PARAM.sub("?", shape)
    shape = _NUMBER.sub("?", shape)
    shape = _WHITESPACE.sub(" ", shape).strip().lower()
    return _IN_LIST.sub("in (?)", shape)


class NPlusOneError(AssertionError):
    """One query shape ran more than the threshold in a single scope."""


_current: ContextVar[Counter[str] | None] = ContextVar("n_plus_one_scope", default=None)


# SQLAlchemy numbers savepoints per transaction (`sa_savepoint_1` restarts in each one), so a
# dispatcher with a savepoint per handler call repeats one shape across modules by design. Savepoint
# statements are transaction control, never a data query, so they are not counted.
_SAVEPOINT = re.compile(r"^\s*(?:release\s+)?savepoint\b|^\s*rollback\s+to\s+savepoint\b", re.I)


def _record(
    conn: Any,
    cursor: Any,
    statement: str,
    parameters: Any,
    context: Any,
    executemany: bool,
) -> None:
    scope = _current.get()
    if scope is not None and not _SAVEPOINT.match(statement):
        scope[normalise_sql(statement)] += 1


# Listening on the Engine class covers the sync engine under every AsyncEngine (the app's
# and any test engine); the contextvar decides whether a scope is active.
if not event.contains(Engine, "before_cursor_execute", _record):
    event.listen(Engine, "before_cursor_execute", _record)


def check(counts: Counter[str], threshold: int = REPEAT_THRESHOLD) -> None:
    offenders = [(shape, n) for shape, n in counts.most_common() if n > threshold]
    if offenders:
        lines = "\n".join(f"  {n}x (limit {threshold}): {shape}" for shape, n in offenders)
        raise NPlusOneError(f"Query shape repeated too often in one scope (N+1?):\n{lines}")


@contextmanager
def query_budget(threshold: int = REPEAT_THRESHOLD) -> Generator[Counter[str]]:
    """Count query shapes in this block; raise `NPlusOneError` on exit if one repeats too often."""
    counts: Counter[str] = Counter()
    token = _current.set(counts)
    try:
        yield counts
    finally:
        _current.reset(token)
    check(counts, threshold)
