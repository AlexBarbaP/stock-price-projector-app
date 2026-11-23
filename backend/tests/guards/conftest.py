"""Isolation for the guards suite: throwaway repos must never reach the real repository.

Two defences, both session-wide and autouse:

* `GIT_*` variables that point git at a repository (set when pytest runs under a git hook or a
  `make` started from one) are removed, so `git -C <tmp repo>` and the ticket hook helpers
  resolve the throwaway repository and not the outer one.
* After the session, the real repository's `.backlog/queue`, `.backlog/parked`, `landing.log` and
  `slots.json` must hold no change a live branch does not explain (rules: `backlog_isolation.py`).
  A leak fails the suite and names the files.
"""

from __future__ import annotations

import os
import subprocess
from collections.abc import Iterator
from pathlib import Path

import pytest

from tests.guards.backlog_isolation import leaks, snapshot

REPO = Path(__file__).resolve().parents[3]
LOCATION_VARS = (
    "GIT_DIR",
    "GIT_WORK_TREE",
    "GIT_INDEX_FILE",
    "GIT_COMMON_DIR",
    "GIT_PREFIX",
    "GIT_OBJECT_DIRECTORY",
    "GIT_ALTERNATE_OBJECT_DIRECTORIES",
    "GIT_NAMESPACE",
)


def real_backlog() -> Path | None:
    """`<git-common-dir parent>/.backlog` of the repository this suite runs from."""
    result = subprocess.run(  # noqa: S603 (fixed argv, no shell)
        ["git", "-C", str(REPO), "rev-parse", "--path-format=absolute", "--git-common-dir"],  # noqa: S607
        capture_output=True,
        text=True,
        check=False,
        timeout=60,
    )
    if result.returncode != 0 or not result.stdout.strip():
        return None
    return Path(result.stdout.strip()).parent / ".backlog"


@pytest.fixture(scope="session", autouse=True)
def isolate_git_environment() -> Iterator[None]:
    saved = {name: os.environ.pop(name) for name in LOCATION_VARS if name in os.environ}
    yield
    os.environ.update(saved)


@pytest.fixture(scope="session", autouse=True)
def real_backlog_stays_untouched(isolate_git_environment: None) -> Iterator[None]:
    backlog = real_backlog()
    before = snapshot(backlog) if backlog else {}
    yield
    if backlog is None:
        return
    leaked = leaks(before, backlog)
    assert not leaked, (
        "the guards tests wrote into the real repository's .backlog (isolation leak): "
        + ", ".join(str(p) for p in leaked)
    )
