"""Isolation for the guards suite: throwaway repos must never reach the real repository.

Two defences, both session-wide and autouse:

* `GIT_*` variables that point git at a repository (set when pytest runs under a git hook or a
  `make` started from one) are removed, so `git -C <tmp repo>` and the ticket hook helpers
  resolve the throwaway repository and not the outer one.
* After the session, the real repository's `.backlog/queue` and `.backlog/parked` must not hold
  a file the session added, unless it belongs to a branch that really exists there (a live queue
  run by the owner is not a leak). A leak fails the suite and names the files.
"""

from __future__ import annotations

import json
import os
import subprocess
from collections.abc import Iterator
from pathlib import Path

import pytest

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
WATCHED = ("queue", "parked")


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


def snapshot(backlog: Path) -> set[Path]:
    return {p for name in WATCHED for p in (backlog / name).glob("*.json")}


def branch_exists(common_parent: Path, branch: str) -> bool:
    result = subprocess.run(  # noqa: S603 (fixed argv, no shell)
        ["git", "-C", str(common_parent), "rev-parse", "--verify", "-q", f"refs/heads/{branch}"],  # noqa: S607
        capture_output=True,
        text=True,
        check=False,
        timeout=60,
    )
    return result.returncode == 0


def is_live(path: Path, backlog: Path) -> bool:
    try:
        branch = json.loads(path.read_text()).get("branch")
    except OSError, ValueError, AttributeError:
        return False
    return isinstance(branch, str) and branch_exists(backlog.parent, branch)


@pytest.fixture(scope="session", autouse=True)
def isolate_git_environment() -> Iterator[None]:
    saved = {name: os.environ.pop(name) for name in LOCATION_VARS if name in os.environ}
    yield
    os.environ.update(saved)


@pytest.fixture(scope="session", autouse=True)
def real_backlog_stays_untouched(isolate_git_environment: None) -> Iterator[None]:
    backlog = real_backlog()
    before: set[Path] = snapshot(backlog) if backlog else set[Path]()
    yield
    if backlog is None:
        return
    leaked = sorted(p for p in snapshot(backlog) - before if not is_live(p, backlog))
    assert not leaked, (
        "the guards tests wrote into the real repository's .backlog (isolation leak): "
        + ", ".join(str(p) for p in leaked)
    )
