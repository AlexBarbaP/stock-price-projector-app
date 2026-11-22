#!/usr/bin/env python3
"""Task stacks: one git worktree, branch, env file and port slot per task (spec 00d, ticket 01).

  task_stack.py up      `make task-up TASK=<spec-id>-<NN>-<slug> SLOT=<1..3>`
  task_stack.py down    `make task-down TASK=<spec-id>-<NN>[-<slug>] [FORCE=1]`
  task_stack.py list    `make task-list`: print the slot registry
  task_stack.py clean   `make task-clean`: drop registry entries whose worktree is gone

`up` creates `.worktrees/<task-id>/` on a new branch `task/<TASK>` (ADR 0008) from the tip of
`main`, writes the worktree's git-ignored `.env` from `.env.example` (compose project and volume
named after the task, every *_PORT = default + 100 x slot) and records the slot. It starts no
stack. `down` stops the task's Compose stack if one exists, removes its volume, the worktree and
the slot entry. It never deletes the branch (agents never delete refs; the owner prunes, ADR 0011).
A parked task (`.backlog/parked/<task-id>.json`) is refused unless FORCE=1, which abandons it:
the parked record is removed with the worktree.

Inputs come from the environment (make exports command-line variables), never from the recipe
text, so a hostile value cannot inject shell. Stdlib only, Python 3.9+ (system python3).
The registry `.backlog/slots.json` in the main checkout is read and written under an exclusive
flock on `.backlog/slots.lock`, like the merge-queue tickets (ADR 0008).
"""

from __future__ import annotations

import fcntl
import json
import os
import re
import shutil
import subprocess
import sys
from collections.abc import Generator
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Optional, cast

# <spec-id>-<NN>-<slug>: ADR 0008's branch convention without the `task/` prefix.
TASK_RE = re.compile(r"^(?P<id>[0-9]{2}[a-z]?-[0-9]{2})-(?P<slug>[a-z0-9][a-z0-9-]*)\Z")
TASK_ID_RE = re.compile(r"^(?P<id>[0-9]{2}[a-z]?-[0-9]{2})\Z")
SLOTS = ("1", "2", "3")
PORT_STEP = 100
MAIN = "main"
WORKTREES = ".worktrees"
PROJECT_KEY = "COMPOSE_PROJECT_NAME"
VOLUME_KEY = "DB_VOLUME"

Entry = dict[str, Any]
Registry = dict[str, Entry]


class RefusalError(Exception):
    """The command refuses, with a one-line reason for the user."""


def run(*argv: str, cwd: Path | None = None) -> str:
    result = subprocess.run(  # noqa: S603 (fixed argv, no shell)
        list(argv), cwd=cwd, capture_output=True, text=True, check=True
    )
    return result.stdout.strip()


def git(*args: str) -> str:
    return run("git", *args)


def now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def main_root() -> Path:
    """The main checkout: parent of the common git dir, from any worktree."""
    return Path(git("rev-parse", "--path-format=absolute", "--git-common-dir")).parent


def backlog() -> Path:
    return main_root() / ".backlog"


# --- registry --------------------------------------------------------------------------------


@contextmanager
def registry() -> Generator[Registry, None, None]:
    """Load the slot registry under its lock; save it on normal exit."""
    directory = backlog()
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / "slots.json"
    with (directory / "slots.lock").open("a") as handle:
        fcntl.flock(handle.fileno(), fcntl.LOCK_EX)
        try:
            slots = load(path)
            yield slots
            tmp = path.with_name(f"{path.name}.tmp{os.getpid()}")
            tmp.write_text(json.dumps(slots, indent=2, sort_keys=True) + "\n")
            os.replace(tmp, path)
        finally:
            fcntl.flock(handle.fileno(), fcntl.LOCK_UN)


def load(path: Path) -> Registry:
    try:
        data = json.loads(path.read_text())
    except FileNotFoundError:
        return {}
    except ValueError as exc:
        raise RefusalError(f"{path} is not valid JSON ({exc}); fix or remove it") from exc
    if not isinstance(data, dict):
        raise RefusalError(f"{path} is not a JSON object; fix or remove it")
    return cast(Registry, data)


def slot_of(slots: Registry, task_id: str) -> str | None:
    return next((slot for slot, entry in slots.items() if entry.get("task_id") == task_id), None)


# --- inputs ----------------------------------------------------------------------------------


def task_input(allow_bare_id: bool) -> tuple[str, str]:
    """(TASK, task id) from the environment, validated."""
    task = os.environ.get("TASK", "")
    match = TASK_RE.match(task) or (TASK_ID_RE.match(task) if allow_bare_id else None)
    if not match:
        form = "<spec-id>-<NN>[-<slug>]" if allow_bare_id else "<spec-id>-<NN>-<slug>"
        raise RefusalError(
            f"TASK={task!r} is not {form} (for example 00d-01-task-stacks; ADR 0008)"
        )
    return task, match.group("id")


def slot_input() -> str:
    slot = os.environ.get("SLOT", "")
    if slot not in SLOTS:
        raise RefusalError(f"SLOT={slot!r} must be one of {', '.join(SLOTS)}")
    return slot


def forced() -> bool:
    return os.environ.get("FORCE", "") == "1"


# --- env file --------------------------------------------------------------------------------


def stack_env(example: str, task_id: str, slot: int) -> tuple[str, str, str]:
    """(env text, project, volume) for a task from the text of `.env.example`."""
    base = parse_env(example).get(PROJECT_KEY)
    if not base:
        raise RefusalError(f".env.example has no {PROJECT_KEY}")
    project = f"{base}-{task_id}"
    lines = [f"# Generated by `make task-up` for {task_id}, slot {slot} (spec 00d)."]
    for line in example.splitlines():
        key, sep, value = line.partition("=")
        if sep and not key.startswith("#"):
            key = key.strip()
            if key.endswith("_PORT") and value.strip().isdigit():
                value = str(int(value) + PORT_STEP * slot)
            elif key in (PROJECT_KEY, VOLUME_KEY) and value.startswith(base):
                value = project + value[len(base) :]
            line = f"{key}={value}"
        lines.append(line)
    text = "\n".join(lines) + "\n"
    volume = parse_env(text).get(VOLUME_KEY, f"{project}-db-data")
    return text, project, volume


def parse_env(text: str) -> dict[str, str]:
    values: dict[str, str] = {}
    for line in text.splitlines():
        key, sep, value = line.partition("=")
        if sep and not key.strip().startswith("#"):
            values[key.strip()] = value.strip()
    return values


# --- up --------------------------------------------------------------------------------------


def up() -> str:
    task, task_id = task_input(allow_bare_id=False)
    slot = slot_input()
    root = main_root()
    worktree = root / WORKTREES / task_id
    branch = f"task/{task}"
    check_hooks()
    with registry() as slots:
        check_free(slots, slot, task_id, worktree, branch)
        git("-C", str(root), "worktree", "add", "-q", "-b", branch, str(worktree), MAIN)
        text, project, volume = stack_env(
            (worktree / ".env.example").read_text(), task_id, int(slot)
        )
        (worktree / ".env").write_text(text)
        slots[slot] = {
            "task": task,
            "task_id": task_id,
            "branch": branch,
            "worktree": str(worktree),
            "project": project,
            "volume": volume,
            "created": now(),
        }
    install_frontend(worktree)
    return f"{task_id} on {branch} at {worktree}, slot {slot} (project {project}); no stack started"


def check_hooks() -> None:
    hook = Path(git("rev-parse", "--path-format=absolute", "--git-path", "hooks/post-commit"))
    if not os.access(hook, os.X_OK):
        raise RefusalError(
            f"no git post-commit hook at {hook}: run `make hooks` first, or commits in the "
            "worktree write no merge-queue ticket"
        )


def check_free(slots: Registry, slot: str, task_id: str, worktree: Path, branch: str) -> None:
    holder = slots.get(slot)
    if holder is not None:
        hint = (
            "" if Path(str(holder.get("worktree"))).exists() else "; worktree gone: make task-clean"
        )
        raise RefusalError(f"slot {slot} is used by {holder.get('task_id')}{hint}")
    taken = slot_of(slots, task_id)
    if taken is not None:
        raise RefusalError(f"task {task_id} already has a stack in slot {taken}")
    if worktree.exists():
        raise RefusalError(f"{worktree} already exists")
    if git("branch", "--list", branch):
        raise RefusalError(f"branch {branch} already exists")


def install_frontend(worktree: Path) -> None:
    """`make check` lints and tests the frontend, which needs node_modules in the worktree."""
    if not (worktree / "frontend" / "package.json").exists():
        return
    try:
        run("pnpm", "--dir", "frontend", "install", "--frozen-lockfile", "--prefer-offline",
            cwd=worktree)  # fmt: skip
    except (OSError, subprocess.CalledProcessError) as exc:
        raise RefusalError(
            f"worktree created, but `pnpm install` failed in {worktree}/frontend ({exc}); "
            "run it there by hand"
        ) from exc


# --- down ------------------------------------------------------------------------------------


def down() -> str:
    _, task_id = task_input(allow_bare_id=True)
    root = main_root()
    worktree = root / WORKTREES / task_id
    parked = backlog() / "parked" / f"{task_id}.json"
    with registry() as slots:
        if parked.exists() and not forced():
            raise RefusalError(
                f"{task_id} is parked (.backlog/parked/{task_id}.json); its worktree is kept for "
                "inspection. Use FORCE=1 to tear it down anyway (abandons the task)"
            )
        slot = slot_of(slots, task_id)
        entry: Entry = slots.get(slot, {}) if slot else {}
        if slot is None and not worktree.exists():
            raise RefusalError(f"no stack for {task_id} (no slot entry, no {worktree})")
        if worktree.exists():
            check_clean(worktree)
        stop_stack(worktree, entry)
        remove_worktree(root, worktree)
        if slot is not None:
            del slots[slot]
        parked.unlink(missing_ok=True)  # forced: the parked task is abandoned
    return f"{task_id} torn down (branch kept; the owner prunes landed task/ branches)"


def check_clean(worktree: Path) -> None:
    if forced():
        return
    dirty = run("git", "status", "--porcelain", cwd=worktree)
    if dirty:
        raise RefusalError(
            f"{worktree} has uncommitted changes; commit them, or use FORCE=1 to discard them"
        )


def stop_stack(worktree: Path, entry: Entry) -> None:
    env_path = worktree / ".env"
    env = parse_env(env_path.read_text()) if env_path.exists() else {}
    project = env.get(PROJECT_KEY) or cast(Optional[str], entry.get("project"))
    volume = env.get(VOLUME_KEY) or cast(Optional[str], entry.get("volume"))
    if not project or shutil.which("docker") is None:
        return
    label = f"label=com.docker.compose.project={project}"
    if run("docker", "ps", "-aq", "--filter", label):
        if env_path.exists() and (worktree / "compose.yaml").exists():
            run("docker", "compose", "--env-file", ".env", "down", "-v", "--remove-orphans",
                cwd=worktree)  # fmt: skip
        else:
            run("docker", "compose", "-p", project, "down", "-v", "--remove-orphans")
    if volume and volume in run("docker", "volume", "ls", "-q").splitlines():
        run("docker", "volume", "rm", volume)


def remove_worktree(root: Path, worktree: Path) -> None:
    if worktree.exists():
        force = ["--force"] if forced() else []
        git("-C", str(root), "worktree", "remove", *force, str(worktree))
    git("-C", str(root), "worktree", "prune")


# --- list, clean -----------------------------------------------------------------------------


def list_slots() -> str:
    with registry() as slots:
        rows = [
            "slot {}: {} {}{}".format(
                slot,
                entry.get("task", entry.get("task_id")),
                entry.get("worktree"),
                "" if Path(str(entry.get("worktree"))).exists() else " (stale: worktree gone)",
            )
            for slot, entry in sorted(slots.items())
        ]
    return "\n".join(rows) if rows else "no task stacks"


def clean() -> str:
    with registry() as slots:
        stale = [s for s, e in slots.items() if not Path(str(e.get("worktree"))).exists()]
        for slot in stale:
            del slots[slot]
    git("-C", str(main_root()), "worktree", "prune")
    return f"removed stale slots: {', '.join(sorted(stale))}" if stale else "no stale slots"


COMMANDS = {"up": up, "down": down, "list": list_slots, "clean": clean}


def main(argv: list[str]) -> int:
    if len(argv) != 2 or argv[1] not in COMMANDS:
        print(__doc__, file=sys.stderr)
        return 2
    name = f"task-{argv[1]}"
    try:
        print(f"{name}: {COMMANDS[argv[1]]()}")
    except RefusalError as exc:
        print(f"{name}: {exc}", file=sys.stderr)
        return 1
    except subprocess.CalledProcessError as exc:
        command = " ".join(cast(list[str], exc.cmd))
        detail = (cast(Optional[str], exc.stderr) or "").strip()
        print(f"{name}: `{command}` failed: {detail}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
