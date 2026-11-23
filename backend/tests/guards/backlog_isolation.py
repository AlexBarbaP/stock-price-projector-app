"""Helpers of the isolation guard: what the guards session may change in the real `.backlog`.

Rules, one per watched thing. A change counts as a leak only if it is not explained by a live
branch (a branch that exists in the repository), because a concurrent queue run or `task-up` by
the owner legitimately changes these files while a worktree runs `make check`:

* `queue/` and `parked/` tickets: a new or overwritten ticket counts if its branch does not exist.
  Known limit: rewriting a ticket of a live branch goes unnoticed (live commits rewrite tickets).
* `landing.log`: only appended lines count, if unparseable or their `branch` does not exist.
* `slots.json`: only added or changed slots count, if unparseable or their `branch` does not
  exist. Removed slots never count (`task-down`).
"""

from __future__ import annotations

import json
import subprocess
from pathlib import Path
from typing import Any, cast

WATCHED = ("queue", "parked")
LANDING = "landing.log"
SLOTS = "slots.json"

Snapshot = dict[Path, bytes | None]


def read(path: Path) -> bytes | None:
    try:
        return path.read_bytes()
    except OSError:
        return None


def snapshot(backlog: Path) -> Snapshot:
    """Raw content of every ticket in queue/ and parked/ and of the watched state files."""
    files = [p for name in WATCHED for p in (backlog / name).glob("*.json")]
    files += [backlog / LANDING, backlog / SLOTS]
    return {p: read(p) for p in files}


def branch_exists(common_parent: Path, branch: object) -> bool:
    if not isinstance(branch, str) or not branch:
        return False
    result = subprocess.run(  # noqa: S603 (fixed argv, no shell)
        ["git", "-C", str(common_parent), "rev-parse", "--verify", "-q", f"refs/heads/{branch}"],  # noqa: S607
        capture_output=True,
        text=True,
        check=False,
        timeout=60,
    )
    return result.returncode == 0


def _branch_of(raw: str | bytes) -> object:
    try:
        data: Any = json.loads(raw)
    except ValueError:
        return None
    return cast("dict[str, Any]", data).get("branch") if isinstance(data, dict) else None


def _ticket_leaks(before: Snapshot, after: Snapshot, repo: Path) -> list[Path]:
    return sorted(
        p
        for p, content in after.items()
        if p.suffix == ".json"
        and p.name != SLOTS
        and content is not None
        and content != before.get(p)
        and not branch_exists(repo, _branch_of(content))
    )


def _landing_leaks(before: Snapshot, after: Snapshot, repo: Path, path: Path) -> list[Path]:
    old = set((before.get(path) or b"").decode(errors="replace").splitlines())
    new = (after.get(path) or b"").decode(errors="replace").splitlines()
    added = [line for line in new if line.strip() and line not in old]
    return [path] if any(not branch_exists(repo, _branch_of(line)) for line in added) else []


def _slots(content: bytes | None) -> dict[str, Any] | None:
    try:
        data = json.loads(content or b"{}")
    except ValueError:
        return None
    return cast("dict[str, Any]", data) if isinstance(data, dict) else None


def _slot_leaks(before: Snapshot, after: Snapshot, repo: Path, path: Path) -> list[Path]:
    if after.get(path) == before.get(path):
        return []
    new, old = _slots(after.get(path)), _slots(before.get(path)) or {}
    if new is None:
        return [path]
    touched = [entry for slot, entry in new.items() if entry != old.get(slot)]
    bad = any(not branch_exists(repo, _branch_of(json.dumps(entry))) for entry in touched)
    return [path] if bad else []


def leaks(before: Snapshot, backlog: Path) -> list[Path]:
    """Files the session changed that no live branch explains (rules in the module docstring)."""
    after, repo = snapshot(backlog), backlog.parent
    out = _ticket_leaks(before, after, repo)
    out += _landing_leaks(before, after, repo, backlog / LANDING)
    out += _slot_leaks(before, after, repo, backlog / SLOTS)
    return sorted(out)
