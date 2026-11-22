#!/usr/bin/env python3
"""Merge-queue ticket writer (spec 00c; format in docs/adr/0008-merge-queue-ticket-format.md).

  queue_ticket.py write   post-commit hook: write or replace this branch's ticket (ready=false)
  queue_ticket.py ready   `make ready`: mark the ticket ready if its head is the current HEAD

Stdlib only, Python 3.9+. `write` never fails a commit: it always exits 0.
"""

import json
import os
import re
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

# task/<spec-id>-<NN>-<slug>, e.g. task/00c-03-ticket-hook -> spec 00c, task 00c-03
BRANCH_RE = re.compile(r"^task/(?P<spec>[0-9]{2}[a-z]?)-(?P<num>[0-9]{2})-(?P<slug>[a-z0-9][a-z0-9-]*)$")


def git(*args: str) -> str:
    out = subprocess.run(["git", *args], capture_output=True, text=True, check=True)
    return out.stdout.strip()


def queue_dir() -> Path:
    common = Path(git("rev-parse", "--path-format=absolute", "--git-common-dir"))
    return common.parent / ".backlog" / "queue"


def parse_branch(branch: str):
    match = BRANCH_RE.match(branch)
    if not match:
        return None
    return match.group("spec"), "%s-%s" % (match.group("spec"), match.group("num"))


def save(path: Path, ticket: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name("%s.tmp%d" % (path.name, os.getpid()))
    tmp.write_text(json.dumps(ticket, indent=2) + "\n")
    os.replace(tmp, path)


def load(path: Path):
    try:
        return json.loads(path.read_text())
    except (OSError, ValueError):
        return None


def write() -> int:
    branch = git("rev-parse", "--abbrev-ref", "HEAD")
    parsed = parse_branch(branch)
    if parsed is None:
        print("queue_ticket: no ticket for branch '%s' (not task/<spec>-<NN>-<slug>)" % branch, file=sys.stderr)
        return 0
    spec_id, task_id = parsed
    path = queue_dir() / (task_id + ".json")
    previous = load(path) or {}
    attempts = previous.get("attempt_count", 0)
    save(path, {
        "task_id": task_id,
        "spec_id": spec_id,
        "branch": branch,
        "worktree_path": git("rev-parse", "--show-toplevel"),
        "head_sha": git("rev-parse", "HEAD"),
        "ready": False,
        "timestamp": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "attempt_count": attempts if isinstance(attempts, int) else 0,
    })
    return 0


def ready() -> int:
    branch = git("rev-parse", "--abbrev-ref", "HEAD")
    parsed = parse_branch(branch)
    if parsed is None:
        print("make ready: branch '%s' is not task/<spec>-<NN>-<slug>; no ticket for this branch" % branch, file=sys.stderr)
        return 1
    path = queue_dir() / (parsed[1] + ".json")
    ticket = load(path)
    if ticket is None:
        print("make ready: no ticket for this branch; commit first", file=sys.stderr)
        return 1
    head = git("rev-parse", "HEAD")
    if ticket.get("head_sha") != head:
        print("make ready: ticket is for %s, HEAD is %s; commit first (the post-commit hook refreshes the ticket)"
              % (str(ticket.get("head_sha"))[:10], head[:10]), file=sys.stderr)
        return 1
    ticket["ready"] = True
    save(path, ticket)
    print("make ready: %s ready at %s" % (parsed[1], head[:10]))
    return 0


def main(argv) -> int:
    if len(argv) != 2 or argv[1] not in ("write", "ready"):
        print(__doc__, file=sys.stderr)
        return 2
    if argv[1] == "ready":
        return ready()
    try:
        return write()
    except Exception as exc:  # a post-commit hook must never fail the commit
        print("queue_ticket: ticket not written: %s" % exc, file=sys.stderr)
        return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
