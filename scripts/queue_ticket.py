#!/usr/bin/env python3
"""Merge-queue ticket writer (spec 00c; format in docs/adr/0008-merge-queue-ticket-format.md).

  queue_ticket.py write   post-commit and post-rewrite hooks: write or replace this branch's
                          ticket (ready=false); never for a task parked in .backlog/parked/
  queue_ticket.py ready   `make ready`: mark the ticket ready if its head is the current HEAD
                          and HEAD merges into main without conflict (`git merge-tree
                          --write-tree`, git 2.38+; read-only for refs, index and worktree);
                          otherwise refuse and name the conflicting files

Stdlib only, Python 3.9+ (runs under the system python3 from git hooks and make).
`write` never fails a commit: it always exits 0, and says loudly on stderr when it could not
write the ticket. Both commands hold the queue lock (flock on .backlog/queue/.lock) for their
read-modify-write; the 00d queue takes the same lock.
"""

from __future__ import annotations

import fcntl
import json
import os
import re
import subprocess
import sys
from collections.abc import Generator
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Optional, cast

# task/<spec-id>-<NN>-<slug>, e.g. task/00c-03-ticket-hook -> spec 00c, task 00c-03
BRANCH_RE = re.compile(
    r"^task/(?P<spec>[0-9]{2}[a-z]?)-(?P<num>[0-9]{2})-(?P<slug>[a-z0-9][a-z0-9-]*)$"
)
LOCK_NAME = ".lock"
DETACHED = "HEAD"  # what `rev-parse --abbrev-ref HEAD` prints mid-rebase
MAIN_REF = "refs/heads/main"

Ticket = dict[str, Any]


class RefusalError(Exception):
    """`make ready` refuses, with a message for the user."""


def git(*args: str) -> str:
    result = subprocess.run(  # noqa: S603 (fixed argv, no shell)
        ["git", *args],  # noqa: S607
        capture_output=True,
        text=True,
        check=True,
    )
    return result.stdout.strip()


def now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def queue_dir() -> Path:
    common = Path(git("rev-parse", "--path-format=absolute", "--git-common-dir"))
    return common.parent / ".backlog" / "queue"


def parse_branch(branch: str) -> tuple[str, str] | None:
    """(spec id, task id) of a task branch, else None."""
    match = BRANCH_RE.match(branch)
    if not match:
        return None
    return match.group("spec"), "{}-{}".format(match.group("spec"), match.group("num"))


@contextmanager
def queue_lock(directory: Path) -> Generator[None, None, None]:
    """Exclusive advisory lock over the queue directory (shared with the 00d queue)."""
    directory.mkdir(parents=True, exist_ok=True)
    with (directory / LOCK_NAME).open("a") as handle:
        fcntl.flock(handle.fileno(), fcntl.LOCK_EX)
        try:
            yield
        finally:
            fcntl.flock(handle.fileno(), fcntl.LOCK_UN)


def save(path: Path, ticket: Ticket) -> None:
    tmp = path.with_name(f"{path.name}.tmp{os.getpid()}")
    tmp.write_text(json.dumps(ticket, indent=2) + "\n")
    os.replace(tmp, path)


def load(path: Path) -> Ticket | None:
    try:
        data = json.loads(path.read_text())
    except (OSError, ValueError):
        return None
    return cast(Ticket, data) if isinstance(data, dict) else None


def warn(message: str) -> None:
    print(f"queue_ticket: WARNING: {message}", file=sys.stderr)


def write() -> int:
    branch = git("rev-parse", "--abbrev-ref", "HEAD")
    if branch == DETACHED:
        return 0  # mid-rebase: post-rewrite writes the ticket once the branch is updated
    parsed = parse_branch(branch)
    if parsed is None:
        print(
            f"queue_ticket: no ticket for branch '{branch}' (not task/<spec>-<NN>-<slug>)",
            file=sys.stderr,
        )
        return 0
    spec_id, task_id = parsed
    path = queue_dir() / (task_id + ".json")
    try:
        with queue_lock(path.parent):
            write_locked(path, branch, spec_id, task_id)
    except OSError as exc:
        warn(f"merge-queue ticket NOT written to {path}: {exc}")
    return 0


def write_locked(path: Path, branch: str, spec_id: str, task_id: str) -> None:
    parked = path.parent.parent / "parked" / path.name
    if parked.exists():
        warn(
            f"{task_id} is parked ({parked}); NO ticket written for {branch}, so this commit "
            "cannot re-enter the merge queue with a fresh attempt count. The owner decides: "
            f"`make task-down TASK={task_id} FORCE=1` abandons the task (removes the worktree "
            "and the parked record; the branch is kept)."
        )
        return
    previous = load(path) or {}
    owner = previous.get("branch")
    if owner and owner != branch:
        warn(
            f"ticket {path} belongs to branch {owner}; NOT overwritten for {branch}. "
            "One branch per task id: "
            "remove the old ticket (or rename this branch) first."
        )
        return
    attempts = previous.get("attempt_count", 0)
    save(
        path,
        {
            "task_id": task_id,
            "spec_id": spec_id,
            "branch": branch,
            "worktree_path": git("rev-parse", "--show-toplevel"),
            "head_sha": git("rev-parse", "HEAD"),
            "ready": False,
            "timestamp": now(),
            "attempt_count": attempts if isinstance(attempts, int) else 0,
        },
    )


def ready() -> int:
    try:
        print(f"make ready: {mark_ready()}")
    except RefusalError as exc:
        print(f"make ready: {exc}", file=sys.stderr)
        return 1
    except subprocess.CalledProcessError as exc:
        command = " ".join(cast(list[str], exc.cmd))
        detail = (cast(Optional[str], exc.stderr) or "").strip()
        print(f"make ready: `{command}` failed: {detail}", file=sys.stderr)
        return 1
    return 0


def merge_conflicts(head: str) -> list[str]:
    """Files that would conflict if `head` were merged into main (empty when it merges
    cleanly). `git merge-tree --write-tree` writes only objects: no ref, index or worktree."""
    result = subprocess.run(  # noqa: S603 (fixed argv, no shell)
        ["git", "merge-tree", "--write-tree", "--name-only", "--no-messages", "-z",  # noqa: S607
         MAIN_REF, head],
        capture_output=True,
        text=True,
        check=False,
    )  # fmt: skip
    if result.returncode == 0:
        return []
    if result.returncode != 1:  # 1 means conflicts; anything else is an error
        raise RefusalError(
            "cannot check for conflicts with main (`git merge-tree --write-tree` needs git "
            f"2.38+): {result.stderr.strip()}"
        )
    # -z --name-only: the tree id, then each conflicted path, NUL-terminated
    names = [name for name in result.stdout.split("\0")[1:] if name]
    return list(dict.fromkeys(names))


def mark_ready() -> str:
    branch = git("rev-parse", "--abbrev-ref", "HEAD")
    parsed = parse_branch(branch)
    if parsed is None:
        raise RefusalError(
            f"branch '{branch}' is not task/<spec>-<NN>-<slug>; no ticket for this branch"
        )
    path = queue_dir() / (parsed[1] + ".json")
    head = git("rev-parse", "HEAD")
    conflicts = merge_conflicts(head)
    if conflicts:
        raise RefusalError(
            "{} would conflict with main in: {}. Resolve them against main (rebase, or merge "
            "main in), commit, then `make ready` again".format(branch, ", ".join(conflicts))
        )
    with queue_lock(path.parent):
        ticket = load(path)
        if ticket is None:
            raise RefusalError("no ticket for this branch; commit first")
        if ticket.get("branch") != branch:
            raise RefusalError(
                "ticket {} belongs to branch {}, not {}".format(path, ticket.get("branch"), branch)
            )
        if ticket.get("head_sha") != head:
            raise RefusalError(
                "ticket is for {}, HEAD is {}; commit first (the post-commit hook refreshes the "
                "ticket)".format(str(ticket.get("head_sha"))[:10], head[:10])
            )
        ticket["ready"] = True
        ticket["timestamp"] = now()
        save(path, ticket)
    return f"{parsed[1]} ready at {head[:10]}"


def main(argv: list[str]) -> int:
    if len(argv) != 2 or argv[1] not in ("write", "ready"):
        print(__doc__, file=sys.stderr)
        return 2
    if argv[1] == "ready":
        return ready()
    try:
        return write()
    except Exception as exc:  # a post-commit hook must never fail the commit
        warn(f"merge-queue ticket NOT written: {type(exc).__name__}: {exc}")
        return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
