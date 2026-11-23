"""Isolation for the guards suite: throwaway repos must never reach the real repository.

Two defences, both session-wide and autouse:

* `GIT_*` variables that point git at a repository (set when pytest runs under a git hook or a
  `make` started from one) are removed, so `git -C <tmp repo>` and the ticket hook helpers
  resolve the throwaway repository and not the outer one.
* After the session, the real repository's `.backlog/queue`, `.backlog/parked`, `landing.log` and
  `slots.json` must not hold a file the session added or overwrote (content hash). A ticket whose
  branch really exists there is not a leak (a live queue run by the owner, for example one parking
  a stale-blocker during a worktree `make check`). A leak fails the suite and names the files.
"""

from __future__ import annotations

import hashlib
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
WATCHED_FILES = ("landing.log", "slots.json")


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


def digest(path: Path) -> str | None:
    try:
        return hashlib.sha256(path.read_bytes()).hexdigest()
    except OSError:
        return None


def snapshot(backlog: Path) -> dict[Path, str | None]:
    """Content hash of every ticket in queue/ and parked/ and of the watched state files."""
    files = [p for name in WATCHED for p in (backlog / name).glob("*.json")]
    files += [backlog / name for name in WATCHED_FILES]
    return {p: digest(p) for p in files}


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


def changed(before: dict[Path, str | None], after: dict[Path, str | None]) -> list[Path]:
    """Files the session added or overwrote (content hash), whatever their kind."""
    return sorted(p for p, h in after.items() if h != before.get(p) and h is not None)


def leaks(before: dict[Path, str | None], backlog: Path) -> list[Path]:
    """Changed files that are not explained by a live branch or by a concurrent queue run.

    Rule: a changed ticket (new or overwritten) counts only if its branch does not exist in the
    repository; a real queue run parking a stale-blocker for an existing branch is not a leak.
    `landing.log` and `slots.json` have no branch: any change to them counts.
    """
    out: list[Path] = []
    for path in changed(before, snapshot(backlog)):
        if path.name in WATCHED_FILES or not is_live(path, backlog):
            out.append(path)
    return out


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
