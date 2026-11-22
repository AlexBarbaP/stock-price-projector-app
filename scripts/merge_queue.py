#!/usr/bin/env python3
"""Merge queue: land ready task tickets on main, one at a time (spec 00d, tickets 02 and 03).

  merge_queue.py run      `make queue`: process ready tickets, then exit
  merge_queue.py status   `make queue-status`: show tickets, parked tasks and the lock holder

Per ticket (format: docs/adr/0008-merge-queue-ticket-format.md), in order: the branch tip must
equal the ticket's `head_sha` (else `stale`, skipped) -> `git rebase main` in the task worktree,
rerere off -> codegen (`QUEUE_CODEGEN_CMD`, default `make codegen`), any diff committed on the
task branch -> ADRs that clash with main renumbered and committed (heuristic above
`renumber_adrs`) -> the gate in the worktree (`QUEUE_GATE_CMD`, default `make check`) ->
`make merge-ff` -> remove the ticket -> `make task-down` -> one line in `.backlog/landing.log`.

A conflict, codegen, renumber-commit or gate failure records `failure` in the ticket, sets
`ready: false` and increments `attempt_count`. A ticket with `attempt_count > 0` blocks the
queue: nothing else lands until it lands or is parked (after the initial attempt and 2 repair
rounds failed it moves to `.backlog/parked/`, its worktree kept, and the queue continues).

One queue per machine: an flock on `<git-common-dir>/merge-queue.lock`, held for the whole run
(the OS drops it when the process dies, so a dead owner never blocks). `main` moves only through
`make merge-ff` at the end of a ticket, so a crash earlier leaves it unchanged; the next run aborts
a rebase the crashed run left in progress and reprocesses that ticket.

The last stdout line is a JSON summary: {"landed", "needs_repair", "parked", "stale", "errors",
"blocked", "lock_held"}. Exit 0 when nothing needs repair, 1 when blocked or a ticket needs repair,
2 on an error (for example `make merge-ff` refused), 3 when another queue holds the lock. Through
`make queue` every failure exits 2, so callers read the summary.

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
from collections.abc import Generator
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import IO, Any, Optional, cast

MAIN = "main"
MAX_ATTEMPTS = 2  # repair rounds after the initial attempt; one more failure parks the ticket
TAIL_LINES = 200
DEFAULT_GATE = "make --no-print-directory check"
DEFAULT_CODEGEN = "make --no-print-directory codegen"
QUEUE_SUBJECTS = ("chore(queue): ", "docs(queue): ")  # the queue's own commits on a task branch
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


# --- crash recovery --------------------------------------------------------------------------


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


def recover() -> None:
    """Undo what a crashed run left mid-ticket; the ticket is then processed from the rebase."""
    marker = load(INFLIGHT)
    if marker is None:
        return
    task_id, branch = str(marker.get("task_id")), str(marker.get("branch"))
    worktree = Path(str(marker.get("worktree")))
    if worktree.is_dir() and rebase_in_progress(worktree):
        run("git", "-C", str(worktree), "rebase", "--abort")
        say(f"{task_id}: aborted the rebase a crashed run left in progress")
    tip = rev(f"refs/heads/{branch}")
    with ticket_lock():
        ticket = load(ticket_path(task_id))
        # The post-rewrite or post-commit hook withdrew readiness after the crashed run's own
        # rebase or derive commits; the task's patches (queue commits aside) must be unchanged.
        withdrawn = ticket and ticket.get("branch") == branch and not ticket.get("ready")
        own = without_queue_commits(tip) if tip else None
        if ticket and withdrawn and own and same_patches(str(marker.get("head_sha")), own):
            ticket.update(head_sha=tip, ready=True, timestamp=now())
            save(ticket_path(task_id), ticket)
    INFLIGHT.unlink()
    say(f"{task_id}: resuming the ticket a crashed run left in flight")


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
    save(INFLIGHT, {"task_id": task_id, "branch": branch, "worktree": str(worktree),
                    "head_sha": head, "started": now()})  # fmt: skip
    try:
        gated = rebase_and_gate(task_id, branch, worktree)
    except TicketOutcomeError as failure:
        INFLIGHT.unlink()
        return record_failure(task_id, branch, failure, summary)
    try:
        land(task_id, branch, gated)
    except QueueError as exc:
        INFLIGHT.unlink()
        say(f"{task_id}: not landed: {exc}")
        summary["errors"].append({"task_id": task_id, "error": str(exc)})
        append_log({"task_id": task_id, "branch": branch, "outcome": "error", "error": str(exc),
                    "attempt_count": attempts(ticket)})  # fmt: skip
        return "error"
    INFLIGHT.unlink()
    new_main = str(rev(MAIN))
    teardown = task_down(task_id)
    say(f"{task_id}: landed, {MAIN} {old_main[:12]} -> {new_main[:12]}")
    summary["landed"].append({"task_id": task_id, "branch": branch, "old_main": old_main,
                              "new_main": new_main})  # fmt: skip
    append_log({"task_id": task_id, "branch": branch, "outcome": "landed", "old_main": old_main,
                "new_main": new_main, "attempt_count": attempts(ticket),
                "teardown": teardown})  # fmt: skip
    return "landed"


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
    dirty = run("git", "-C", str(worktree), "status", "--porcelain").stdout.splitlines()
    if dirty:
        raise TicketOutcomeError("dirty", {"files": [line[3:] for line in dirty]})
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
    head = git("-C", str(worktree), "rev-parse", "HEAD")
    refresh_after_rebase(task_id, branch, head)  # the post-commit hook saw the queue's commits
    gate = os.environ.get("QUEUE_GATE_CMD") or DEFAULT_GATE
    say(f"{task_id}: gate `{gate}`")
    result = subprocess.run(  # noqa: S603 (the operator's gate command)
        ["/bin/sh", "-c", gate],
        cwd=worktree,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        check=False,
    )
    if result.returncode != 0:
        raise TicketOutcomeError("gate", {"exit_code": result.returncode,
                                          "output": tail(result.stdout)})  # fmt: skip
    return head


def shell(command: str, worktree: Path) -> subprocess.CompletedProcess[str]:
    return subprocess.run(  # noqa: S603 (the operator's command)
        ["/bin/sh", "-c", command],
        cwd=worktree,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        check=False,
    )


def shelve(worktree: Path, why: str) -> None:
    """Stash what a failed derive step left behind, so the worktree is clean for the repair."""
    run("git", "-C", str(worktree), "stash", "push", "-q", "--include-untracked", "-m",
        f"queue: {why}")  # fmt: skip


def commit_all(worktree: Path, kind: str, message: str) -> None:
    """Commit every change in the worktree on the task branch (the hooks run as usual)."""
    run("git", "-C", str(worktree), "add", "-A")
    result = run("git", "-C", str(worktree), "commit", "-q", "-m", message)
    if result.returncode != 0:
        shelve(worktree, f"{kind} commit failed")
        raise TicketOutcomeError(kind, {"exit_code": result.returncode,
                                        "output": tail(result.stdout + result.stderr)})  # fmt: skip


def regenerate(task_id: str, worktree: Path) -> None:
    """Derived files (openapi.json, the TS client) follow the rebased code: regenerate them and
    commit any difference, so the gate's codegen check passes and main needs no follow-up."""
    command = os.environ.get("QUEUE_CODEGEN_CMD") or DEFAULT_CODEGEN
    say(f"{task_id}: codegen `{command}`")
    result = shell(command, worktree)
    if result.returncode != 0:
        shelve(worktree, "codegen output")
        raise TicketOutcomeError("codegen", {"exit_code": result.returncode,
                                             "output": tail(result.stdout)})  # fmt: skip
    if run("git", "-C", str(worktree), "status", "--porcelain").stdout.strip():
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
    message = f"docs(queue): renumber {plural}{', '.join(olds)} to {', '.join(news)}"
    commit_all(worktree, "renumber", message)
    say(f"{task_id}: {message[13:]}")


def refresh_after_rebase(task_id: str, branch: str, head: str) -> None:
    """The post-rewrite hook rewrote the ticket (new head, ready false); this rebase is ours."""
    with ticket_lock():
        path = ticket_path(task_id)
        ticket = load(path)
        if ticket and ticket.get("branch") == branch:
            ticket.update(head_sha=head, ready=True, timestamp=now())
            save(path, ticket)


def land(task_id: str, branch: str, gated: str) -> None:
    tip = rev(f"refs/heads/{branch}")
    if tip != gated:
        raise QueueError(f"{branch} moved to {str(tip)[:12]} during the gate; not landing it")
    merge = run("make", "--no-print-directory", "-C", str(ROOT), "merge-ff", f"BRANCH={branch}")
    if merge.returncode != 0:
        raise QueueError(f"make merge-ff failed: {(merge.stdout + merge.stderr).strip()}")
    with ticket_lock():
        ticket_path(task_id).unlink(missing_ok=True)


def task_down(task_id: str) -> str:
    result = run("make", "--no-print-directory", "-C", str(ROOT), "task-down", f"TASK={task_id}")
    if result.returncode == 0:
        return "ok"
    detail = (result.stderr or result.stdout).strip().splitlines()
    say(f"{task_id}: make task-down failed (landed anyway): {detail[-1] if detail else ''}")
    return "failed: " + (detail[-1] if detail else f"exit {result.returncode}")


def record_failure(task_id: str, branch: str, failure: TicketOutcomeError, summary: Summary) -> str:
    """Write the failure into the ticket; park it after the last repair round."""
    path = ticket_path(task_id)
    with ticket_lock():
        ticket = load(path) or {"task_id": task_id, "branch": branch}
        count = attempts(ticket) + 1
        tip = rev(f"refs/heads/{branch}")
        ticket.update(ready=False, attempt_count=count, timestamp=now(),
                      failure={"kind": failure.kind, "at": now(), **failure.detail})  # fmt: skip
        if tip:
            ticket["head_sha"] = tip
        outcome = "parked" if count > MAX_ATTEMPTS else "needs-repair"
        if outcome == "parked":
            save(PARKED / f"{task_id}.json", ticket)
            path.unlink(missing_ok=True)
        else:
            save(path, ticket)
    entry = {"task_id": task_id, "branch": branch, "kind": failure.kind, "attempt_count": count,
             **{k: v for k, v in failure.detail.items() if k != "output"}}  # fmt: skip
    summary["parked" if outcome == "parked" else "needs_repair"].append(entry)
    append_log({**entry, "outcome": outcome})
    where = f".backlog/parked/{task_id}.json" if outcome == "parked" else str(path)
    say(f"{task_id}: {failure.kind} failure, attempt {count}: {outcome} (details in {where})")
    output = str(failure.detail.get("output", ""))
    for line in output.splitlines()[-20:]:
        print(f"  | {line}", flush=True)
    return outcome


# --- the run ---------------------------------------------------------------------------------


def next_ticket(handled: set[str], summary: Summary) -> Ticket | None:
    """The blocking ticket if there is one (None and blocked if it isn't ready), else the
    oldest ready ticket not yet handled in this run."""
    tickets = snapshot()
    blockers = [t for t in tickets if attempts(t) > 0]
    if blockers:
        blocker = blockers[0]
        if blocker.get("ready") is True and str(blocker.get("task_id")) not in handled:
            return blocker
        summary["blocked"] = True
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
                        "blocked": False, "lock_held": False}  # fmt: skip
    lock = take_queue_lock()
    if lock is None:
        summary["lock_held"] = True
        print(json.dumps(summary), flush=True)
        return EXIT_LOCK_HELD
    try:
        recover()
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
        lock.close()
    outcomes = ("landed", "needs_repair", "parked", "stale", "errors", "blocked")
    if not any(summary[k] for k in outcomes):
        say("nothing ready")
    print(json.dumps(summary), flush=True)
    if summary["errors"]:
        return EXIT_ERROR
    return EXIT_BLOCKED if summary["blocked"] else EXIT_OK


def status() -> int:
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
    holder = QUEUE_LOCK.read_text().strip() if QUEUE_LOCK.exists() else ""
    handle = QUEUE_LOCK.open("a")
    try:
        fcntl.flock(handle.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        print("no queue running")
    except BlockingIOError:
        print(f"queue running ({holder})")
    finally:
        handle.close()
    return EXIT_OK


def main(argv: list[str]) -> int:
    commands = {"run": run_queue, "status": status}
    if len(argv) != 2 or argv[1] not in commands:
        print(__doc__, file=sys.stderr)
        return EXIT_ERROR
    return commands[argv[1]]()


if __name__ == "__main__":
    sys.exit(main(sys.argv))
