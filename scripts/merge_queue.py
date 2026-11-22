#!/usr/bin/env python3
"""Merge queue: land ready task tickets on main, one at a time (spec 00d, tickets 02 and 03).

  merge_queue.py run      `make queue`: process ready tickets, then exit
  merge_queue.py status   `make queue-status`: show tickets, parked tasks and the lock holder

Per ticket (format: docs/adr/0008-merge-queue-ticket-format.md; steps: ADR 0012), in order: the
branch tip must equal the ticket's `head_sha` (else `stale`, skipped) -> the worktree must be clean
(else `dirty`) -> in-flight marker -> `git rebase main` in the task worktree, rerere off -> `make
codegen`, any diff committed on the task branch -> ADRs that clash with main renumbered and
committed (heuristic above `renumber_adrs`), then the ADR index checked -> the gate: main's
committed `scripts/check.sh` (read with `git show main:...`, never the branch's copy) run against
the worktree -> landing intent in the marker -> `make merge-ff EXPECT=<gated sha>` -> remove the
ticket -> landing log -> `make task-down` -> remove the marker.

The queue takes no command from its environment: the gate and codegen are fixed, so neither a
variable nor a branch can swap or weaken them.

A conflict, codegen, renumber or gate failure records `failure` in the ticket, sets
`ready: false` and increments `attempt_count`. A ticket with `attempt_count > 0` blocks the
queue: nothing else lands until it lands or is parked (after the initial attempt and 2 repair
rounds failed it moves to `.backlog/parked/`, its worktree kept, and the queue continues; a
blocker whose branch or worktree is gone is parked as `stale-blocker`). A queue fault (a git step
failing, `make merge-ff` refusing, the branch moving during the gate) is an `error`: the worktree
is restored, no attempt is counted and the run stops.

One queue per machine: an flock on `<git-common-dir>/merge-queue.lock`, held for the whole run
(the OS drops it when the process dies, so a dead owner never blocks). `main` moves only through
`make merge-ff`; the in-flight marker records the landing intent first, so the next run finishes
a landing whose fast-forward happened before a crash, and otherwise aborts a rebase the crashed
run left in progress, stashes its leftovers and reprocesses that ticket.

The last stdout line is a JSON summary: {"landed", "needs_repair", "parked", "stale", "errors",
"blocked", "blocked_by", "lock_held"}. Exit 0 when nothing needs repair, 1 when blocked or a
ticket needs repair, 2 on an error, 3 when another queue holds the lock. Through `make queue`
every failure exits 2, so callers read the summary.

Stdlib only, Python 3.9+ (system python3). Every ticket read-modify-write holds the ticket lock
(flock on `.backlog/queue/.lock`) shared with scripts/queue_ticket.py.
"""

from __future__ import annotations

import fcntl
import json
import os
import re
import subprocess
import sys
import tempfile
from collections.abc import Generator
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import IO, Any, Optional, cast

MAIN = "main"
MAX_ATTEMPTS = 2  # repair rounds after the initial attempt; one more failure parks the ticket
TAIL_LINES = 200
SUMMARY_TAIL_LINES = 40
GATE_SCRIPT = "scripts/check.sh"  # always main's copy, run against the worktree (CHECK_ROOT)
CODEGEN = ("make", "--no-print-directory", "codegen")
RENUMBER_PREFIX = "docs(queue): "
QUEUE_SUBJECTS = ("chore(queue): ", RENUMBER_PREFIX)  # the queue's own commits on a task branch
STASH_PREFIX = "queue: "  # message prefix of every stash the queue makes
EXIT_OK, EXIT_BLOCKED, EXIT_ERROR, EXIT_LOCK_HELD = 0, 1, 2, 3

Ticket = dict[str, Any]
Summary = dict[str, Any]


class TicketOutcomeError(Exception):
    """A ticket step failed in a way the ticket owns (conflict, gate, dirty worktree)."""

    def __init__(self, kind: str, detail: dict[str, Any]) -> None:
        super().__init__(kind)
        self.kind = kind
        self.detail = detail


class QueueError(Exception):
    """The queue cannot go on (not the ticket's fault), with a one-line reason."""


# --- processes -------------------------------------------------------------------------------


def run(*argv: str, cwd: Path | None = None) -> subprocess.CompletedProcess[str]:
    return subprocess.run(  # noqa: S603 (fixed argv, no shell)
        list(argv),
        cwd=cwd,
        env={**os.environ, "GIT_EDITOR": ":"},
        capture_output=True,
        text=True,
        check=False,
    )


def git(*args: str) -> str:
    result = run("git", *args)
    if result.returncode != 0:
        raise QueueError(f"`git {' '.join(args)}` failed: {result.stderr.strip()}")
    return result.stdout.strip()


def rev(ref: str) -> str | None:
    result = run("git", "-C", str(ROOT), "rev-parse", "-q", "--verify", f"{ref}^{{commit}}")
    return result.stdout.strip() if result.returncode == 0 else None


def now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def say(message: str) -> None:
    print(f"queue: {message}", flush=True)


def tail(text: str) -> str:
    return "\n".join(text.splitlines()[-TAIL_LINES:])


# --- places ----------------------------------------------------------------------------------

COMMON = Path(git("rev-parse", "--path-format=absolute", "--git-common-dir"))
ROOT = COMMON.parent
BACKLOG = ROOT / ".backlog"
QUEUE = BACKLOG / "queue"
PARKED = BACKLOG / "parked"
LOG = BACKLOG / "landing.log"
INFLIGHT = BACKLOG / "queue-inflight.json"
QUEUE_LOCK = COMMON / "merge-queue.lock"


# --- tickets ---------------------------------------------------------------------------------


@contextmanager
def ticket_lock() -> Generator[None, None, None]:
    """The ADR 0008 ticket lock, shared with the post-commit hook and `make ready`."""
    QUEUE.mkdir(parents=True, exist_ok=True)
    with (QUEUE / ".lock").open("a") as handle:
        fcntl.flock(handle.fileno(), fcntl.LOCK_EX)
        try:
            yield
        finally:
            fcntl.flock(handle.fileno(), fcntl.LOCK_UN)


def load(path: Path) -> Ticket | None:
    try:
        data = json.loads(path.read_text())
    except (OSError, ValueError):
        return None
    return cast(Ticket, data) if isinstance(data, dict) else None


def save(path: Path, data: Ticket) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f"{path.name}.tmp{os.getpid()}")
    tmp.write_text(json.dumps(data, indent=2) + "\n")
    os.replace(tmp, path)


def ticket_path(task_id: str) -> Path:
    return QUEUE / f"{task_id}.json"


def attempts(ticket: Ticket) -> int:
    value = ticket.get("attempt_count", 0)
    return value if isinstance(value, int) else 0


def snapshot() -> list[Ticket]:
    """All tickets, oldest first (timestamp, then task id)."""
    with ticket_lock():
        tickets = [t for t in (load(p) for p in sorted(QUEUE.glob("*.json"))) if t]
    return sorted(tickets, key=lambda t: (str(t.get("timestamp")), str(t.get("task_id"))))


def append_log(entry: dict[str, Any]) -> None:
    BACKLOG.mkdir(parents=True, exist_ok=True)
    with LOG.open("a") as handle:
        handle.write(json.dumps({"time": now(), **entry}) + "\n")


# --- machine-wide lock -----------------------------------------------------------------------


def take_queue_lock() -> IO[str] | None:
    """The open, flocked lock file, or None if another queue holds it."""
    handle = QUEUE_LOCK.open("a+")
    try:
        fcntl.flock(handle.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        handle.seek(0)
        holder = handle.read().strip() or "unknown"
        handle.close()
        print(
            f"queue: another merge queue is running ({holder}; lock {QUEUE_LOCK})", file=sys.stderr
        )
        return None
    handle.seek(0)
    handle.truncate()
    handle.write(f"pid {os.getpid()} since {now()}\n")
    handle.flush()
    return handle


def release_queue_lock(handle: IO[str]) -> None:
    """Clear the holder line (so `queue-status` sees no queue), then drop the lock."""
    handle.seek(0)
    handle.truncate()
    handle.flush()
    handle.close()


def lock_holder() -> str | None:
    """The running queue's `pid <n> since <time>` line, read without taking the lock (so
    `queue-status` can never make a starting queue see `lock_held`); None if no queue runs."""
    try:
        holder = QUEUE_LOCK.read_text().strip()
    except OSError:
        return None
    match = re.match(r"pid (\d+)", holder)
    if not match:
        return None
    try:
        os.kill(int(match.group(1)), 0)
    except ProcessLookupError:
        return None  # the holder died; its line is stale
    except PermissionError:
        pass  # alive, owned by someone else
    return holder


# --- the worktree ----------------------------------------------------------------------------


def dirty_files(worktree: Path) -> list[str]:
    status = run("git", "-C", str(worktree), "status", "--porcelain")
    if status.returncode != 0:
        raise QueueError(f"`git status` failed in {worktree}: {status.stderr.strip()}")
    return [line[3:] for line in status.stdout.splitlines()]


def stash_worktree_changes(worktree: Path, why: str) -> str | None:
    """Stash every change (untracked files too) so the worktree is clean; returns the stash
    commit SHA for `git stash apply <sha>`, or None when there was nothing to stash."""
    if not dirty_files(worktree):
        return None
    stash = run("git", "-C", str(worktree), "stash", "push", "-q", "--include-untracked", "-m",
                f"{STASH_PREFIX}{why}")  # fmt: skip
    sha = run("git", "-C", str(worktree), "rev-parse", "-q", "--verify", "refs/stash")
    subject = run("git", "-C", str(worktree), "log", "-1", "--format=%s", "refs/stash")
    if stash.returncode != 0 or sha.returncode != 0 or why not in subject.stdout:
        raise QueueError(f"`git stash` failed in {worktree}: {stash.stderr.strip()}")
    return sha.stdout.strip()


# --- crash recovery and queue faults ---------------------------------------------------------


def rebase_in_progress(worktree: Path) -> bool:
    for name in ("rebase-merge", "rebase-apply"):
        result = run("git", "-C", str(worktree), "rev-parse", "--path-format=absolute",
                     "--git-path", name)  # fmt: skip
        if result.returncode == 0 and Path(result.stdout.strip()).exists():
            return True
    return False


def same_patches(old: str, new: str) -> bool:
    """True when `new` is `old` rebased onto main: the same changes on either side of main."""
    if old == new:
        return True
    for upstream, head in ((old, new), (new, old)):
        result = run("git", "-C", str(ROOT), "cherry", upstream, head, MAIN)
        if result.returncode != 0 or any(
            line.startswith("+") for line in result.stdout.splitlines()
        ):
            return False
    return True


def without_queue_commits(tip: str) -> str:
    """`tip` minus the queue's own commits on top (regenerated files, ADR renumbering)."""
    log = run("git", "-C", str(ROOT), "log", "--format=%H %s", "-20", tip).stdout.splitlines()
    for line in log:
        sha, _, subject = line.partition(" ")
        if not subject.startswith(QUEUE_SUBJECTS):
            return sha
    return tip


def recover(summary: Summary) -> None:
    """A leftover in-flight marker means a crashed run: finish or undo that ticket."""
    marker = load(INFLIGHT)
    if marker is None:
        return
    task_id = str(marker.get("task_id"))
    landing = cast(Optional[dict[str, Any]], marker.get("landing"))
    if landing and rev(MAIN) == landing.get("gated"):
        say(f"{task_id}: finishing the landing a crashed run fast-forwarded")
        finish_landing(marker, landing, summary)
        return
    restore(marker)
    say(f"{task_id}: resuming the ticket a crashed run left in flight")


def restore(marker: Ticket) -> None:
    """Put a ticket's worktree and readiness back after a crash or a queue fault: abort a rebase
    in progress (in that worktree only), stash what the queue left there (marked `queue: `, so
    the dirty check never charges the ticket for it), re-mark the ticket ready if the hooks
    withdrew it for the queue's own rebase or commits, then clear the marker."""
    task_id, branch = str(marker.get("task_id")), str(marker.get("branch"))
    worktree = Path(str(marker.get("worktree")))
    if worktree.is_dir():
        if rebase_in_progress(worktree):
            run("git", "-C", str(worktree), "rebase", "--abort")
            say(f"{task_id}: aborted the rebase the queue left in progress")
        sha = stash_worktree_changes(worktree, "leftovers of an interrupted queue step")
        if sha:
            say(f"{task_id}: stashed the queue's leftovers as {sha[:12]} (git stash apply {sha})")
    tip = rev(f"refs/heads/{branch}")
    with ticket_lock():
        ticket = load(ticket_path(task_id))
        # The task's patches (queue commits aside) must be unchanged since the queue took it.
        withdrawn = ticket and ticket.get("branch") == branch and not ticket.get("ready")
        own = without_queue_commits(tip) if tip else None
        if ticket and withdrawn and own and same_patches(str(marker.get("head_sha")), own):
            ticket.update(head_sha=tip, ready=True, timestamp=now())
            save(ticket_path(task_id), ticket)
    INFLIGHT.unlink(missing_ok=True)


# --- one ticket ------------------------------------------------------------------------------


def process(ticket: Ticket, summary: Summary) -> str:
    """Land, fail or skip one ticket; returns the outcome."""
    task_id, branch = str(ticket["task_id"]), str(ticket["branch"])
    worktree = Path(str(ticket.get("worktree_path")))
    head = str(ticket.get("head_sha"))
    reason = stale_reason(branch, worktree, head)
    if reason:
        say(f"{task_id}: stale ({reason}); skipped")
        summary["stale"].append({"task_id": task_id, "reason": reason})
        append_log({"task_id": task_id, "branch": branch, "outcome": "stale", "reason": reason,
                    "attempt_count": attempts(ticket)})  # fmt: skip
        return "stale"
    old_main = str(rev(MAIN))
    marker: Ticket = {"task_id": task_id, "branch": branch, "worktree": str(worktree),
                      "head_sha": head, "started": now()}  # fmt: skip
    try:
        check_clean(worktree)
        save(INFLIGHT, marker)
        gated = rebase_and_gate(task_id, branch, worktree)
        landing = {"gated": gated, "old_main": old_main, "attempt_count": attempts(ticket)}
        save(INFLIGHT, {**marker, "landing": landing})
        land(branch, gated)
    except TicketOutcomeError as failure:
        INFLIGHT.unlink(missing_ok=True)
        return record_failure(ticket, failure, summary)
    except QueueError as exc:
        return record_error(ticket, exc, summary)
    finish_landing({**marker, "landing": landing}, landing, summary)
    return "landed"


def check_clean(worktree: Path) -> None:
    files = dirty_files(worktree)
    if files:
        raise TicketOutcomeError("dirty", {"files": files})


def record_error(ticket: Ticket, exc: QueueError, summary: Summary) -> str:
    """A queue fault: restore the worktree, count no attempt, stop the run."""
    task_id, branch = str(ticket["task_id"]), str(ticket["branch"])
    say(f"{task_id}: not landed: {exc}")
    marker = load(INFLIGHT)
    if marker is not None:
        try:
            restore(marker)
        except QueueError as again:
            say(f"{task_id}: could not restore the worktree: {again}")
    summary["errors"].append({"task_id": task_id, "branch": branch, "error": str(exc)})
    append_log({"task_id": task_id, "branch": branch, "outcome": "error", "error": str(exc),
                "attempt_count": attempts(ticket)})  # fmt: skip
    return "error"


def finish_landing(marker: Ticket, landing: dict[str, Any], summary: Summary) -> None:
    """After the fast-forward: remove the ticket, log, tear down, and clear the marker last, so
    a crash anywhere in here is finished by the next run (each step is idempotent)."""
    task_id, branch = str(marker.get("task_id")), str(marker.get("branch"))
    old_main, new_main = str(landing.get("old_main")), str(landing.get("gated"))
    with ticket_lock():
        path = ticket_path(task_id)
        current = load(path)
        if current is not None and current.get("branch") == branch:
            path.unlink()
    commits = git("-C", str(ROOT), "rev-list", "--reverse", f"{old_main}..{new_main}").split()
    entry = {"task_id": task_id, "branch": branch, "old_main": old_main, "new_main": new_main,
             "commits": commits, "gate": "pass"}  # fmt: skip
    if not logged_landing(task_id, new_main):
        teardown = task_down(task_id)
        append_log({**entry, "outcome": "landed", "attempt_count": landing.get("attempt_count", 0),
                    "teardown": teardown})  # fmt: skip
    INFLIGHT.unlink(missing_ok=True)
    say(f"{task_id}: landed, {MAIN} {old_main[:12]} -> {new_main[:12]}")
    summary["landed"].append(entry)


def logged_landing(task_id: str, new_main: str) -> bool:
    try:
        lines = LOG.read_text().splitlines()
    except OSError:
        return False
    for line in reversed(lines[-50:]):
        try:
            entry = json.loads(line)
        except ValueError:
            continue
        if entry.get("task_id") == task_id and entry.get("outcome") == "landed":
            return entry.get("new_main") == new_main
    return False


def stale_reason(branch: str, worktree: Path, head: str) -> str | None:
    tip = rev(f"refs/heads/{branch}")
    if tip is None:
        return f"no branch {branch}"
    if tip != head:
        return f"branch tip {tip[:12]} is not the ticket head {head[:12]}; commit and make ready"
    if not worktree.is_dir():
        return f"worktree {worktree} is gone"
    current = run("git", "-C", str(worktree), "symbolic-ref", "-q", "--short", "HEAD")
    if current.stdout.strip() != branch:
        return f"worktree {worktree} is not on {branch}"
    return None


def rebase_and_gate(task_id: str, branch: str, worktree: Path) -> str:
    """Rebase onto main and run the gate; returns the gated head."""
    say(f"{task_id}: rebasing {branch} onto {MAIN}")
    rebase = run("git", "-C", str(worktree), "-c", "rerere.enabled=false", "rebase", MAIN)
    if rebase.returncode != 0:
        files = run("git", "-C", str(worktree), "diff", "--name-only", "--diff-filter=U")
        conflicted = files.stdout.split()
        if rebase_in_progress(worktree):
            run("git", "-C", str(worktree), "rebase", "--abort")
        raise TicketOutcomeError(
            "conflict", {"files": conflicted, "output": tail(rebase.stdout + rebase.stderr)}
        )
    refresh_after_rebase(task_id, branch, git("-C", str(worktree), "rev-parse", "HEAD"))
    regenerate(task_id, worktree)
    renumber_adrs(task_id, worktree)
    check_adr_index(worktree)
    head = git("-C", str(worktree), "rev-parse", "HEAD")
    refresh_after_rebase(task_id, branch, head)  # the post-commit hook saw the queue's commits
    run_gate(task_id, worktree)
    return head


def capture(argv: list[str], worktree: Path, env: dict[str, str] | None = None
            ) -> subprocess.CompletedProcess[str]:  # fmt: skip
    """Run a step in the worktree, stdout and stderr together."""
    return subprocess.run(  # noqa: S603 (fixed argv, no shell)
        argv,
        cwd=worktree,
        env={**os.environ, **(env or {})},
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        check=False,
    )


def run_gate(task_id: str, worktree: Path) -> None:
    """main's committed gate script, run against the worktree: a branch that edits its own
    scripts/check.sh changes nothing about how it is gated."""
    script = run("git", "-C", str(ROOT), "show", f"{MAIN}:{GATE_SCRIPT}")
    if script.returncode != 0:
        raise QueueError(f"cannot read {MAIN}:{GATE_SCRIPT}: {script.stderr.strip()}")
    say(f"{task_id}: gate ({MAIN}:{GATE_SCRIPT})")
    with tempfile.TemporaryDirectory(prefix="merge-queue-gate-") as scratch:
        gate = Path(scratch) / "check.sh"
        gate.write_text(script.stdout)
        result = capture(["bash", str(gate)], worktree, env={"CHECK_ROOT": str(worktree)})
    if result.returncode != 0:
        raise TicketOutcomeError("gate", {"exit_code": result.returncode,
                                          "output": tail(result.stdout)})  # fmt: skip


def commit_all(worktree: Path, kind: str, message: str) -> None:
    """Commit every change in the worktree on the task branch (the hooks run as usual)."""
    run("git", "-C", str(worktree), "add", "-A")
    result = run("git", "-C", str(worktree), "commit", "-q", "-m", message)
    if result.returncode != 0:
        stash = stash_worktree_changes(worktree, f"{kind} commit failed")
        raise TicketOutcomeError(kind, {"exit_code": result.returncode, "stash": stash,
                                        "output": tail(result.stdout + result.stderr)})  # fmt: skip


def regenerate(task_id: str, worktree: Path) -> None:
    """Derived files (openapi.json, the TS client) follow the rebased code: regenerate them and
    commit any difference, so the gate's codegen check passes and main needs no follow-up."""
    say(f"{task_id}: codegen `{' '.join(CODEGEN)}`")
    result = capture(list(CODEGEN), worktree)
    if result.returncode != 0:
        stash = stash_worktree_changes(worktree, "codegen output")
        raise TicketOutcomeError("codegen", {"exit_code": result.returncode, "stash": stash,
                                             "output": tail(result.stdout)})  # fmt: skip
    if dirty_files(worktree):
        commit_all(worktree, "codegen", "chore(queue): regenerate derived files")
        say(f"{task_id}: committed regenerated derived files")


# --- ADR renumbering -------------------------------------------------------------------------
#
# Heuristic (spec 00d, ticket 03). An ADR is `docs/adr/NNNN-slug.md`. The task's ADRs are those
# files on the rebased branch that are not on main. One clashes when main has an ADR with the same
# number that is still on the branch (a task that renamed or removed main's file does not clash).
# From the first clashing ADR on, the task's ADRs (ascending by number, then name) get the next
# free numbers above every other ADR. References are rewritten only in lines the task added
# (`git diff main HEAD`): main's ADR with the same number landed after the task branched, so the
# task's own text can only mean its own ADR, and lines main wrote are never touched. In those
# lines: the old file names, `ADR NNNN` / `ADR-NNNN`, and `[NNNN]` link text on a line that links
# the old file. The moved ADR's `# NNNN.` heading follows, and the index rows (`| [NNNN](...`) in
# docs/adr/README.md are sorted by number (`.gitattributes` union-merges the index, so both rows
# survive the rebase). Limits: a bare number in prose, or a reference in a line the task did not
# add, is not rewritten; two task ADRs sharing a number map `ADR NNNN` to the first of them.

ADR_DIR = "docs/adr"
ADR_INDEX = f"{ADR_DIR}/README.md"
ADR_NAME = re.compile(r"^([0-9]{4})-[^/]+\.md$")
INDEX_ROW = re.compile(r"^\|\s*\[([0-9]{4})\]")
INDEX_LINK = re.compile(r"^\|\s*\[([0-9]{4})\]\(([^)#\s]+)")
HUNK = re.compile(r"^@@ -\S+ \+(\d+)(?:,(\d+))? @@")


def adrs_at(worktree: Path, ref: str) -> dict[str, str]:
    """ADR file name -> number at `ref`."""
    listing = run("git", "-C", str(worktree), "ls-tree", "--name-only", f"{ref}:{ADR_DIR}")
    names = [n for n in listing.stdout.splitlines() if ADR_NAME.match(n)]
    return {n: n[:4] for n in names}


def renumbering(worktree: Path) -> dict[str, str]:
    """Old ADR file name -> new file name for the task's ADRs that must move (maybe none)."""
    on_main, on_branch = adrs_at(worktree, MAIN), adrs_at(worktree, "HEAD")
    taken = {num for name, num in on_main.items() if name in on_branch}
    added = sorted((num, name) for name, num in on_branch.items() if name not in on_main)
    first = next((i for i, (num, _) in enumerate(added) if num in taken), None)
    if first is None:
        return {}
    moving = added[first:]
    staying = {num for name, num in {**on_main, **on_branch}.items()
               if name not in {n for _, n in moving}}  # fmt: skip
    start = max(int(n) for n in staying) + 1
    return {name: f"{start + i:04d}{name[4:]}" for i, (_, name) in enumerate(moving)}


def added_lines(worktree: Path) -> dict[str, set[int]]:
    """Per file the task changed: the 1-based line numbers it added (vs main)."""
    diff = git("-C", str(worktree), "diff", "-U0", "--no-renames", "--no-color", MAIN, "HEAD")
    lines: dict[str, set[int]] = {}
    current: set[int] = set()
    for line in diff.splitlines():
        if line.startswith("+++ "):
            current = lines.setdefault(line[6:], set()) if line != "+++ /dev/null" else set()
        elif match := HUNK.match(line):
            start, count = int(match.group(1)), int(match.group(2) or "1")
            current.update(range(start, start + count))
    return lines


def rewrite_line(line: str, files: dict[str, str], numbers: dict[str, str]) -> str:
    def number(match: re.Match[str]) -> str:
        return match.group(1) + numbers.get(match.group(2), match.group(2)) + match.group(3)

    links_moved_file = any(old in line for old in files)
    pattern = "|".join(re.escape(old) for old in files)
    line = re.sub(rf"(?<![0-9A-Za-z])({pattern})", lambda m: files[m.group(1)], line)
    line = re.sub(r"(\bADR[ -])([0-9]{4})(\b)", number, line)
    if links_moved_file:
        line = re.sub(r"(\[)([0-9]{4})(\])", number, line)
    return line


def sort_index(text: str) -> str:
    lines = text.split("\n")
    rows = [i for i, line in enumerate(lines) if INDEX_ROW.match(line)]
    ordered = sorted((lines[i] for i in rows), key=lambda r: cast(re.Match[str],
                     INDEX_ROW.match(r)).group(1))  # fmt: skip
    for i, row in zip(rows, ordered):
        lines[i] = row
    return "\n".join(lines)


def renumber_adrs(task_id: str, worktree: Path) -> None:
    files = renumbering(worktree)
    if not files:
        return
    numbers: dict[str, str] = {}
    for old, new in files.items():
        numbers.setdefault(old[:4], new[:4])
    touched = added_lines(worktree)
    for old, new in files.items():
        git("-C", str(worktree), "mv", f"{ADR_DIR}/{old}", f"{ADR_DIR}/{new}")
        touched[f"{ADR_DIR}/{new}"] = touched.pop(f"{ADR_DIR}/{old}", set())
    for path, added in touched.items():
        target = worktree / path
        try:
            text = target.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            continue  # deleted or binary
        lines = text.split("\n")
        for i in sorted(n - 1 for n in added if 0 < n <= len(lines)):
            lines[i] = rewrite_line(lines[i], files, numbers)
        if path.startswith(f"{ADR_DIR}/") and Path(path).name in files.values() and lines:
            lines[0] = re.sub(r"^# [0-9]{4}\.", f"# {Path(path).name[:4]}.", lines[0])
        target.write_text("\n".join(lines), encoding="utf-8")
    index = worktree / ADR_INDEX
    if index.is_file():
        index.write_text(sort_index(index.read_text(encoding="utf-8")), encoding="utf-8")
    olds, news = sorted({o[:4] for o in files}), sorted({n[:4] for n in files.values()})
    plural = "ADRs " if len(files) > 1 else "ADR "
    what = f"renumber {plural}{', '.join(olds)} to {', '.join(news)}"
    commit_all(worktree, "renumber", RENUMBER_PREFIX + what)
    say(f"{task_id}: {what}")


def check_adr_index(worktree: Path) -> None:
    """The index is union-merged (.gitattributes), so a rebase can leave two rows with one number
    (both sides edited a row) or a row linking a file that is gone. Never land that silently."""
    index = worktree / ADR_INDEX
    if not index.is_file():
        return
    problems: list[str] = []
    seen: set[str] = set()
    for line in index.read_text(encoding="utf-8").splitlines():
        match = INDEX_LINK.match(line)
        if not match:
            continue
        number, target = match.group(1), match.group(2)
        if number in seen:
            problems.append(f"ADR {number} has more than one index row")
        seen.add(number)
        if not (index.parent / target).is_file():
            problems.append(f"index row {number} links {target}, which does not exist")
    if problems:
        raise TicketOutcomeError("renumber", {"files": [ADR_INDEX], "output": "\n".join(problems)})


def refresh_after_rebase(task_id: str, branch: str, head: str) -> None:
    """The post-rewrite hook rewrote the ticket (new head, ready false); this rebase is ours."""
    with ticket_lock():
        path = ticket_path(task_id)
        ticket = load(path)
        if ticket and ticket.get("branch") == branch:
            ticket.update(head_sha=head, ready=True, timestamp=now())
            save(path, ticket)


def land(branch: str, gated: str) -> None:
    """Fast-forward main to exactly the gated commit (merge-ff refuses if the tip moved)."""
    tip = rev(f"refs/heads/{branch}")
    if tip != gated:
        raise QueueError(f"{branch} moved to {str(tip)[:12]} during the gate; not landing it")
    merge = run("make", "--no-print-directory", "-C", str(ROOT), "merge-ff", f"BRANCH={branch}",
                f"EXPECT={gated}")  # fmt: skip
    if merge.returncode != 0 or rev(MAIN) != gated:
        raise QueueError(f"make merge-ff failed: {(merge.stdout + merge.stderr).strip()}")


def task_down(task_id: str) -> str:
    result = run("make", "--no-print-directory", "-C", str(ROOT), "task-down", f"TASK={task_id}")
    if result.returncode == 0:
        return "ok"
    detail = (result.stderr or result.stdout).strip().splitlines()
    say(f"{task_id}: make task-down failed (landed anyway): {detail[-1] if detail else ''}")
    return "failed: " + (detail[-1] if detail else f"exit {result.returncode}")


def record_failure(ticket: Ticket, failure: TicketOutcomeError, summary: Summary) -> str:
    """Write the failure into the ticket; park it after the last repair round."""
    task_id, branch = str(ticket["task_id"]), str(ticket["branch"])
    path = ticket_path(task_id)
    with ticket_lock():
        current = load(path) or {"task_id": task_id, "branch": branch}
        count = attempts(current) + 1
        tip = rev(f"refs/heads/{branch}")
        current.update(ready=False, attempt_count=count, timestamp=now(),
                       failure={"kind": failure.kind, "at": now(), **failure.detail})  # fmt: skip
        if tip:
            current["head_sha"] = tip
        outcome = "parked" if count > MAX_ATTEMPTS else "needs-repair"
        if outcome == "parked":
            save(PARKED / f"{task_id}.json", current)
            path.unlink(missing_ok=True)
        else:
            save(path, current)
    output = str(failure.detail.get("output", ""))
    entry: dict[str, Any] = {
        "task_id": task_id, "branch": branch, "worktree_path": current.get("worktree_path"),
        "kind": failure.kind, "attempt_count": count, "files": failure.detail.get("files", []),
        "stash": failure.detail.get("stash"),
        **{k: v for k, v in failure.detail.items() if k not in ("output", "files", "stash")},
    }  # fmt: skip
    summary["parked" if outcome == "parked" else "needs_repair"].append(
        {**entry, "output_tail": "\n".join(output.splitlines()[-SUMMARY_TAIL_LINES:])}
    )
    append_log({**entry, "outcome": outcome})
    if outcome == "needs-repair":
        summary["blocked_by"] = blocker_info(current)
    where = f".backlog/parked/{task_id}.json" if outcome == "parked" else str(path)
    say(f"{task_id}: {failure.kind} failure, attempt {count}: {outcome} (details in {where})")
    for line in output.splitlines()[-20:]:
        print(f"  | {line}", flush=True)
    return outcome


# --- the run ---------------------------------------------------------------------------------


def blocker_info(ticket: Ticket) -> dict[str, Any]:
    return {
        "task_id": ticket.get("task_id"),
        "branch": ticket.get("branch"),
        "worktree_path": ticket.get("worktree_path"),
        "ready": ticket.get("ready") is True,
        "attempt_count": attempts(ticket),
    }


def gone_reason(ticket: Ticket) -> str | None:
    """Why a blocking ticket can never be repaired (its branch or worktree is gone), else None."""
    branch = str(ticket.get("branch"))
    if rev(f"refs/heads/{branch}") is None:
        return f"branch {branch} is gone"
    worktree = Path(str(ticket.get("worktree_path")))
    if not worktree.is_dir():
        return f"worktree {worktree} is gone"
    return None


def park_stale_blocker(ticket: Ticket, reason: str, summary: Summary) -> None:
    task_id, branch = str(ticket.get("task_id")), str(ticket.get("branch"))
    with ticket_lock():
        path = ticket_path(task_id)
        current = load(path)
        if current is None or current.get("branch") != branch:
            return
        failure = {"kind": "stale-blocker", "at": now(), "reason": reason}
        current.update(ready=False, timestamp=now(), failure=failure)
        save(PARKED / f"{task_id}.json", current)
        path.unlink()
    entry = {"task_id": task_id, "branch": branch, "worktree_path": ticket.get("worktree_path"),
             "kind": "stale-blocker", "reason": reason,
             "attempt_count": attempts(ticket)}  # fmt: skip
    summary["parked"].append(entry)
    append_log({**entry, "outcome": "parked"})
    say(f"{task_id}: blocking ticket parked as stale-blocker ({reason})")


def next_ticket(handled: set[str], summary: Summary) -> Ticket | None:
    """The blocking ticket if there is one (None and blocked if it isn't ready), else the
    oldest ready ticket not yet handled in this run. A blocker that can never be repaired is
    parked first."""
    while True:
        tickets = snapshot()
        blockers = [t for t in tickets if attempts(t) > 0]
        if not blockers:
            break
        blocker = blockers[0]
        reason = gone_reason(blocker)
        if reason:
            park_stale_blocker(blocker, reason, summary)
            continue
        if blocker.get("ready") is True and str(blocker.get("task_id")) not in handled:
            return blocker
        summary["blocked"] = True
        summary["blocked_by"] = blocker_info(blocker)
        say(
            "blocked by {} (attempt {}, {}): repair it in {}, commit, make ready".format(
                blocker.get("task_id"),
                attempts(blocker),
                cast(dict[str, Any], blocker.get("failure") or {}).get("kind", "not ready"),
                blocker.get("worktree_path"),
            )
        )
        return None
    ready = [t for t in tickets if t.get("ready") is True and str(t.get("task_id")) not in handled]
    return ready[0] if ready else None


def run_queue() -> int:
    summary: Summary = {"landed": [], "needs_repair": [], "parked": [], "stale": [], "errors": [],
                        "blocked": False, "blocked_by": None, "lock_held": False}  # fmt: skip
    lock = take_queue_lock()
    if lock is None:
        summary["lock_held"] = True
        print(json.dumps(summary), flush=True)
        return EXIT_LOCK_HELD
    try:
        recover(summary)
        handled: set[str] = set()
        while True:
            ticket = next_ticket(handled, summary)
            if ticket is None:
                break
            handled.add(str(ticket["task_id"]))
            outcome = process(ticket, summary)
            if outcome == "needs-repair":
                summary["blocked"] = True
                break
            if outcome == "error":
                break
    except QueueError as exc:
        summary["errors"].append({"error": str(exc)})
        say(f"error: {exc}")
    finally:
        release_queue_lock(lock)
    outcomes = ("landed", "needs_repair", "parked", "stale", "errors", "blocked")
    if not any(summary[k] for k in outcomes):
        say("nothing ready")
    print(json.dumps(summary), flush=True)
    if summary["errors"]:
        return EXIT_ERROR
    return EXIT_BLOCKED if summary["blocked"] else EXIT_OK


def status() -> int:
    """Read-only: never takes the queue lock (a concurrent `make queue` must not see it held)."""
    tickets = snapshot()
    for t in tickets:
        failure = cast(Optional[dict[str, Any]], t.get("failure"))
        print("{} {} ready={} attempts={}{}".format(
            t.get("task_id"), t.get("branch"), t.get("ready"), attempts(t),
            f" failure={failure.get('kind')}" if failure else ""))  # fmt: skip
    for path in sorted(PARKED.glob("*.json")):
        print(f"{path.stem} parked ({path})")
    if not tickets and not PARKED.is_dir():
        print("queue empty")
    blockers = [t for t in tickets if attempts(t) > 0]
    if blockers:
        print(f"blocked by {blockers[0].get('task_id')}")
    holder = lock_holder()
    print(f"queue running ({holder})" if holder else "no queue running")
    return EXIT_OK


def main(argv: list[str]) -> int:
    commands = {"run": run_queue, "status": status}
    if len(argv) != 2 or argv[1] not in commands:
        print(__doc__, file=sys.stderr)
        return EXIT_ERROR
    return commands[argv[1]]()


if __name__ == "__main__":
    sys.exit(main(sys.argv))
