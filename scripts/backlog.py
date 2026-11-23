#!/usr/bin/env python3
"""Backlog run state: frontier, outcomes, silence and milestones for `/build` (spec 00e, ticket 02).

  backlog.py approved <spec>                 may `/build` start? (BACKLOG row, approval, Foundation)
  backlog.py init <spec>                     validate the plan; create or resume the run state
  backlog.py next <spec>                     tasks to start now (W9 limits, free slots), held tasks
  backlog.py mark <spec> <NN> <state> [--slot N] [--agent ID] [--note TEXT]
                                             (--slot is required for an in-flight state when
                                             the task has no slot yet, except `hard-stop`)
  backlog.py activity <spec> <NN>            refresh a task's last activity
  backlog.py stale <spec> [--minutes 60]     tasks with a running agent (implementing, reviewing,
                                             documenting; needs-repair with an agent) silent
                                             for longer than the limit
  backlog.py sync <spec>                     read the merge queue's outcomes into task states
  backlog.py add-task <spec> --slug S --title T --milestone M [--blocked-by NN,..]
             [--complexity standard|complex] [--ui] [--schema] [--lines N] [--new-milestone]
             --ticket FILE
  backlog.py milestone <spec> [--milestone M]  milestone tasks, `closed`, actual changed lines,
                                             commit `range` of its landings
  backlog.py gate-result <spec> --milestone M --sha SHA --pass|--fail [--report PATH]

The contract (state layout, task states, every command) is the "Shared contract for tickets
02-05" in docs/plans/00e-project-skills-orchestration/plan.md; that plan.md also fixes the plan
format read here (approval line, Milestones, Task graph and Decision log tables). Task IDs 00
(the docs task) and 99 (the closing task) are reserved; a blocker may not sit in a later
milestone than its task.

Places. Run state lives in the main checkout (the parent of `git rev-parse --git-common-dir`)
under `.backlog/<spec>/`, whichever worktree runs the script: `state.json`, written atomically
(temp file + rename) under an flock on `state.lock`, and `tasks/<NN>-<slug>.md` for run-time
tasks. The plan and `docs/BACKLOG.md` are read from the current checkout (`git rev-parse
--show-toplevel`). The merge queue's outcomes are read from the main checkout's `.backlog/`:
`landing.log`, `queue/*.json`, `parked/*.json` (ADR 0008, ADR 0012) and `slots.json` (ADR 0011).
A landing-log entry or parked file counts for a task only when its `branch` is the task's
`task/<spec>-<NN>-<slug>`, so a stray record of another branch with the same task id is ignored.

Output. Every command prints one JSON object as its last stdout line; human lines go to stderr.
Exit 0 ok, 1 refused (`approved` failed; the JSON lists the reasons), 2 usage or input error
(the JSON is {"error": ...}).

Importable helpers (scripts/backlog_report.py, ticket 04; importing runs no git):
  main_checkout(), current_checkout(), backlog_dir()   paths (Path)
  state_dir(spec)                                      `<main>/.backlog/<spec>`
  find_plan(spec) -> Path                              `docs/plans/<spec>-*/plan.md`
  parse_plan(path) -> Plan                             {"path", "approved", "milestones", "tasks"}
  load_state(spec) -> State | None                     None when there is no run state
  save_state(spec, state)                              atomic, under the state lock
  state_lock(spec), write_state(spec, state)           for a read-modify-write of your own
  run_tasks(plan, state) -> [Task]                     plan tasks + run-time tasks, validated
  milestone_order(plan, tasks), milestone_status(spec, m, tasks, state, landings)
  hold_roots(tasks, state), settled(tid, state, roots)  held tasks; settled = terminal or held
                                                       behind a parked or abandoned task
  read_landing_log(), landings(spec, tasks) -> {task_id: last landed entry of its branch}
  backlog_statuses(root) -> {spec: status}             from docs/BACKLOG.md
  task_name(spec, task) -> "<spec>-<NN>-<slug>"; InputError (exit 2)
Run-time tasks (`add-task`) live in the state's `extra_tasks`. A plan row with the ID and slug
of a run-time task is that task (the closing task copied it into the plan) and replaces it; a
plan row with a run-time task's ID but another slug (the plan gained a row after an `add-task`)
is a duplicate ID: exit 2.

A Task (plan row) is {"id", "slug", "title", "blocked_by": [ids], "complexity", "ui", "schema",
"lines", "milestone"}; a Milestone is {"id", "goal", "lines"}.

Stdlib only, Python 3.9+ (system python3).
"""

from __future__ import annotations

import argparse
import fcntl
import json
import os
import re
import subprocess
import sys
from collections.abc import Generator, Iterable
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, NoReturn, cast

SPEC_RE = re.compile(r"^[0-9]{2}[a-z]?\Z")
ID_RE = re.compile(r"^[0-9]{2}\Z")
SLUG_RE = re.compile(r"^[a-z0-9][a-z0-9-]*\Z")
SHA_RE = re.compile(r"^[0-9a-f]{7,40}\Z")
APPROVAL_RE = re.compile(r"^Approved by the owner on ([0-9]{4}-[0-9]{2}-[0-9]{2})\.\s*$", re.M)
BACKLOG_SPEC_RE = re.compile(r"^\[([0-9]{2}[a-z]?) ")
TIME_FORMAT = "%Y-%m-%dT%H:%M:%SZ"

STATES = (
    "pending", "implementing", "reviewing", "documenting", "committed", "ready", "landed",
    "needs-repair", "parked", "hard-stop", "abandoned",
)  # fmt: skip
TERMINAL = frozenset({"landed", "parked", "abandoned"})
HOLDING = frozenset({"parked", "hard-stop", "abandoned"})  # their dependents are held
GIVEN_UP = frozenset({"parked", "abandoned"})  # dependents held by these never run: settled
AGENT_STATES = frozenset({"implementing", "reviewing", "documenting"})  # an agent is running
FOUNDATION = ("00a", "00b", "00c", "00d", "00e")
RUNNABLE_STATUSES = ("planned", "building")
COMPLEXITIES = ("standard", "complex")
MAX_IN_FLIGHT, MAX_UI, MAX_SCHEMA = 3, 1, 1  # W9
SLOTS = (1, 2, 3)
CLOSING_ID = 99  # `<spec>-99-close` is the closing task; never a run-time task id
RESERVED_IDS = ("00", "99")  # `<spec>-00-docs` and `<spec>-99-close`: never plan rows
STALE_MINUTES = 60

NONE_CELL, CHECK_CELL = "—", "✓"  # em dash, check mark
MILESTONES_HEADING, TASKS_HEADING = "## Milestones", "## Task graph"
DECISION_LOG_HEADING = "## Decision log"
DECISION_HEADER = ("Date", "Task", "Question", "Options", "Choice", "Reason")
MILESTONE_HEADER = ("Milestone", "Goal", "Est. lines")
TASK_HEADER = ("ID", "Slug", "Title", "Blocked by", "Complexity", "UI", "Schema", "Lines",
               "Milestone")  # fmt: skip

Task = dict[str, Any]
Milestone = dict[str, Any]
Plan = dict[str, Any]
State = dict[str, Any]


class InputError(Exception):
    """Bad usage or input (exit 2), with a one-line reason."""


# --- processes and places --------------------------------------------------------------------


def git(*args: str) -> str:
    result = subprocess.run(  # noqa: S603 (fixed argv, no shell)
        ["git", *args],  # noqa: S607
        capture_output=True,
        text=True,
        check=False,
    )
    if result.returncode != 0:
        raise InputError(f"`git {' '.join(args)}` failed: {result.stderr.strip()}")
    return result.stdout.strip()


def git_quiet(*args: str) -> str | None:
    """Output of a git command, or None when it fails (missing ref and the like)."""
    try:
        return git(*args)
    except InputError:
        return None


def main_checkout() -> Path:
    """The main checkout: parent of the common git dir, from any worktree."""
    return Path(git("rev-parse", "--path-format=absolute", "--git-common-dir")).parent


def current_checkout() -> Path:
    return Path(git("rev-parse", "--show-toplevel"))


def backlog_dir() -> Path:
    return main_checkout() / ".backlog"


def state_dir(spec: str) -> Path:
    return backlog_dir() / spec


def now() -> str:
    return datetime.now(timezone.utc).strftime(TIME_FORMAT)


def epoch(stamp: str) -> float:
    return datetime.strptime(stamp, TIME_FORMAT).replace(tzinfo=timezone.utc).timestamp()


def say(message: str) -> None:
    print(f"backlog: {message}", file=sys.stderr)


def check_spec(spec: str) -> str:
    if not SPEC_RE.match(spec):
        raise InputError(f"spec {spec!r} is not a spec id (two digits and an optional letter)")
    return spec


def task_name(spec: str, task: Task) -> str:
    return f"{spec}-{task['id']}-{task['slug']}"


# --- markdown tables -------------------------------------------------------------------------


def cells(line: str) -> list[str]:
    body = line.strip()
    body = body[1:] if body.startswith("|") else body
    body = body[:-1] if body.endswith("|") and not body.endswith("\\|") else body
    return [c.strip().replace("\\|", "|") for c in re.split(r"(?<!\\)\|", body)]


def table_after(lines: list[str], heading: str, header: tuple[str, ...], where: str
                ) -> list[tuple[int, list[str]]]:  # fmt: skip
    """(line number, cells) of the rows of the first table under `heading`."""
    stripped = [line.rstrip() for line in lines]
    if heading not in stripped:
        raise InputError(f"{where}: no '{heading}' section")
    i = stripped.index(heading) + 1
    while i < len(lines) and not stripped[i].startswith("|"):
        if stripped[i].startswith("## "):
            break
        i += 1
    if i >= len(lines) or not stripped[i].startswith("|"):
        raise InputError(f"{where}: no table under '{heading}'")
    if tuple(cells(stripped[i])) != header:
        raise InputError(
            f"{where}:{i + 1}: the '{heading}' table header must be | {' | '.join(header)} |"
        )
    rows: list[tuple[int, list[str]]] = []
    i += 2  # header and separator
    while i < len(lines) and stripped[i].startswith("|"):
        rows.append((i + 1, cells(stripped[i])))
        i += 1
    return rows


def whole_number(value: str, column: str, where: str) -> int:
    if not value.isdigit():
        raise InputError(f"{where}: {column} {value!r} is not a whole number")
    return int(value)


def flag_cell(value: str, column: str, where: str) -> bool:
    if value not in ("", CHECK_CELL):
        raise InputError(f"{where}: {column} {value!r} must be {CHECK_CELL} or empty")
    return value == CHECK_CELL


def blockers_cell(value: str, where: str) -> list[str]:
    if value == NONE_CELL:
        return []
    found = [part.strip() for part in value.split(",")]
    if not all(ID_RE.match(part) for part in found):
        raise InputError(f"{where}: Blocked by {value!r} must be {NONE_CELL} or IDs like 01, 02")
    return found


# --- plan ------------------------------------------------------------------------------------


def find_plan(spec: str) -> Path:
    """`docs/plans/<spec>-*/plan.md` in the current checkout (exactly one folder)."""
    plans = current_checkout() / "docs" / "plans"
    found = sorted(p for p in plans.glob(f"{check_spec(spec)}-*/plan.md") if p.is_file())
    if not found:
        raise InputError(f"no plan for spec {spec}: no {plans}/{spec}-*/plan.md")
    if len(found) > 1:
        raise InputError(f"several plans for spec {spec}: {', '.join(str(p) for p in found)}")
    return found[0]


def parse_milestone(cols: list[str], where: str) -> Milestone:
    if len(cols) != len(MILESTONE_HEADER):
        raise InputError(f"{where}: Milestones row needs {len(MILESTONE_HEADER)} cells")
    if not cols[0]:
        raise InputError(f"{where}: empty Milestone")
    return {"id": cols[0], "goal": cols[1], "lines": whole_number(cols[2], "Est. lines", where)}


def parse_task(cols: list[str], where: str) -> Task:
    if len(cols) != len(TASK_HEADER):
        raise InputError(f"{where}: Task graph row needs {len(TASK_HEADER)} cells")
    tid, slug, title, blocked, complexity, ui, schema, lines, milestone = cols
    if not ID_RE.match(tid):
        raise InputError(f"{where}: ID {tid!r} is not two digits")
    if tid in RESERVED_IDS:
        raise InputError(f"{where}: ID {tid} is reserved (00 docs task, 99 closing task)")
    if not SLUG_RE.match(slug):
        raise InputError(f"{where}: slug {slug!r} must match [a-z0-9][a-z0-9-]*")
    if complexity not in COMPLEXITIES:
        raise InputError(f"{where}: complexity {complexity!r} must be standard or complex")
    return {
        "id": tid, "slug": slug, "title": title, "blocked_by": blockers_cell(blocked, where),
        "complexity": complexity, "ui": flag_cell(ui, "UI", where),
        "schema": flag_cell(schema, "Schema", where), "lines": whole_number(lines, "Lines", where),
        "milestone": milestone,
    }  # fmt: skip


def parse_plan(path: Path) -> Plan:
    """The approval date (or None), milestones and tasks of a plan.md, validated."""
    try:
        text = path.read_text()
    except OSError as exc:
        raise InputError(f"cannot read {path}: {exc}") from exc
    lines = text.splitlines()
    rows = table_after(lines, MILESTONES_HEADING, MILESTONE_HEADER, str(path))
    milestones = [parse_milestone(cols, f"{path}:{n}") for n, cols in rows]
    seen: set[str] = set()
    for milestone in milestones:
        if milestone["id"] in seen:
            raise InputError(f"{path}: duplicate milestone {milestone['id']}")
        seen.add(milestone["id"])
    tasks: list[Task] = []
    for n, cols in table_after(lines, TASKS_HEADING, TASK_HEADER, str(path)):
        task = parse_task(cols, f"{path}:{n}")
        if task["milestone"] not in seen:
            raise InputError(f"{path}:{n}: milestone {task['milestone']!r} is not in Milestones")
        tasks.append(task)
    validate_graph(tasks, str(path), [m["id"] for m in milestones])
    table_after(lines, DECISION_LOG_HEADING, DECISION_HEADER, str(path))  # `close` fills it
    approval = APPROVAL_RE.search(text)
    return {"path": str(path), "approved": approval.group(1) if approval else None,
            "milestones": milestones, "tasks": tasks}  # fmt: skip


def validate_graph(tasks: list[Task], where: str, order: list[str]) -> None:
    """Duplicate IDs, unknown blockers, blockers in a later milestone (by `order`) and cycles
    are input errors."""
    ids: set[str] = set()
    for task in tasks:
        if task["id"] in ids:
            raise InputError(f"{where}: duplicate task ID {task['id']}")
        ids.add(task["id"])
    for task in tasks:
        unknown = [b for b in task["blocked_by"] if b not in ids]
        if unknown:
            raise InputError(f"{where}: task {task['id']} has unknown blocker {', '.join(unknown)}")
    by_id = {t["id"]: t for t in tasks}
    for task in tasks:
        milestone = task["milestone"]
        later = [b for b in task["blocked_by"] if later_milestone(by_id[b], milestone, order)]
        if later:
            raise InputError(
                f"{where}: task {task['id']} is blocked by {', '.join(later)} in a later milestone"
            )
    remaining = {t["id"]: set(t["blocked_by"]) for t in tasks}
    while remaining:
        free = [tid for tid, blockers in remaining.items() if not blockers & remaining.keys()]
        if not free:
            raise InputError(f"{where}: cycle among tasks {', '.join(sorted(remaining))}")
        for tid in free:
            del remaining[tid]


def later_milestone(blocker: Task, milestone: str, order: list[str]) -> bool:
    """Whether `blocker` sits in a milestone after `milestone` (it could never land first)."""
    return order.index(blocker["milestone"]) > order.index(milestone)


def all_milestones(plan: Plan, tasks: list[Task]) -> list[str]:
    """Plan milestones in table order, then new ones from run-time tasks."""
    order = [m["id"] for m in cast(list[Milestone], plan["milestones"])]
    return list(dict.fromkeys(order + [t["milestone"] for t in tasks]))


def run_tasks(plan: Plan, state: State) -> list[Task]:
    """Plan tasks plus the run-time tasks of the state, validated together."""
    # A run-time task the closing task copied into the plan (same ID and slug) is the plan's row.
    planned = {t["id"]: t["slug"] for t in cast(list[Task], plan["tasks"])}
    extras = [
        t
        for t in cast(list[Task], state.get("extra_tasks", []))
        if planned.get(t["id"]) != t["slug"]
    ]
    tasks = [*plan["tasks"], *extras]
    validate_graph(tasks, "plan.md + run-time tasks", all_milestones(plan, tasks))
    return tasks


def milestone_order(plan: Plan, tasks: list[Task]) -> list[str]:
    """Plan milestones in table order, then new ones from run-time tasks; only those with tasks."""
    used = {t["milestone"] for t in tasks}
    return [m for m in all_milestones(plan, tasks) if m in used]


# --- state -----------------------------------------------------------------------------------


def new_task_state() -> dict[str, Any]:
    return {"state": "pending", "slot": None, "model": None, "started": None,
            "last_activity": None, "agent": None, "review_round": 0, "note": None}  # fmt: skip


def load_state(spec: str) -> State | None:
    path = state_dir(spec) / "state.json"
    try:
        data = json.loads(path.read_text())
    except FileNotFoundError:
        return None
    except (OSError, ValueError) as exc:
        raise InputError(f"{path} is not valid JSON ({exc}); fix or remove it") from exc
    if not isinstance(data, dict):
        raise InputError(f"{path} is not a JSON object; fix or remove it")
    return cast(State, data)


def require_state(spec: str) -> State:
    found = load_state(spec)
    if found is None:
        raise InputError(f"no run state for spec {spec}; run `backlog.py init {spec}` first")
    return found


@contextmanager
def state_lock(spec: str) -> Generator[None, None, None]:
    directory = state_dir(spec)
    directory.mkdir(parents=True, exist_ok=True)
    with (directory / "state.lock").open("a") as handle:
        fcntl.flock(handle.fileno(), fcntl.LOCK_EX)
        try:
            yield
        finally:
            fcntl.flock(handle.fileno(), fcntl.LOCK_UN)


def write_state(spec: str, state: State) -> None:
    """Atomic write; call it while holding `state_lock(spec)`."""
    path = state_dir(spec) / "state.json"
    tmp = path.with_name(f"{path.name}.tmp{os.getpid()}")
    tmp.write_text(json.dumps(state, indent=2) + "\n")
    os.replace(tmp, path)


def save_state(spec: str, state: State) -> None:
    with state_lock(spec):
        write_state(spec, state)


@contextmanager
def changing_state(spec: str) -> Generator[State, None, None]:
    """Load the existing state under the lock; save it on normal exit."""
    with state_lock(spec):
        state = require_state(spec)
        yield state
        write_state(spec, state)


def state_of(state: State, tid: str) -> str:
    return str(state["tasks"].get(tid, {}).get("state", "pending"))


def in_flight(value: str) -> bool:
    return value != "pending" and value not in TERMINAL


def holds_place(state: State, tid: str) -> bool:
    """In flight and counted against W9; a hard stop raised before the task got a slot is not."""
    value = state_of(state, tid)
    slot = state["tasks"].get(tid, {}).get("slot")
    return in_flight(value) and not (value == "hard-stop" and slot is None)


def task_by_id(tasks: list[Task], tid: str) -> Task:
    for task in tasks:
        if task["id"] == tid:
            return task
    raise InputError(f"unknown task {tid}")


# --- queue outcomes --------------------------------------------------------------------------


def read_landing_log() -> list[dict[str, Any]]:
    try:
        lines = (backlog_dir() / "landing.log").read_text().splitlines()
    except OSError:
        return []
    entries: list[dict[str, Any]] = []
    for line in lines:
        try:
            entry = json.loads(line)
        except ValueError:
            continue
        if isinstance(entry, dict):
            entries.append(cast(dict[str, Any], entry))
    return entries


def task_branch(spec: str, task: Task) -> str:
    return f"task/{task_name(spec, task)}"


def landings(spec: str, tasks: list[Task]) -> dict[str, dict[str, Any]]:
    """Task id (`<spec>-<NN>`) -> its last `landed` landing-log entry whose `branch` is the
    task's own branch (a stray entry of another branch with the same task id is ignored)."""
    branches = {f"{spec}-{t['id']}": task_branch(spec, t) for t in tasks}
    found: dict[str, dict[str, Any]] = {}
    for entry in read_landing_log():
        task_id = str(entry.get("task_id", ""))
        own = task_id in branches and entry.get("branch") == branches[task_id]
        if entry.get("outcome") == "landed" and own:
            found[task_id] = entry
    return found


def read_json(path: Path) -> dict[str, Any] | None:
    try:
        data = json.loads(path.read_text())
    except (OSError, ValueError):
        return None
    return cast(dict[str, Any], data) if isinstance(data, dict) else None


def used_slots() -> set[int]:
    path = backlog_dir() / "slots.json"
    if not path.exists():
        return set()
    data = read_json(path)
    if data is None:
        raise InputError(f"{path} is not a JSON object; fix it (make task-list)")
    return {int(key) for key in data if key.isdigit()}


# --- milestones ------------------------------------------------------------------------------


def hold_roots(tasks: list[Task], state: State) -> dict[str, set[str]]:
    """Pending task id -> the parked, hard-stopped or abandoned tasks it waits on (directly or
    through other pending tasks); only held tasks appear."""
    by_id = {t["id"]: t for t in tasks}
    memo: dict[str, set[str]] = {}

    def roots(tid: str) -> set[str]:
        if tid not in memo:
            found: set[str] = set()
            for blocker in by_id[tid]["blocked_by"]:
                value = state_of(state, blocker)
                if value in HOLDING:
                    found.add(blocker)
                elif value == "pending":
                    found |= roots(blocker)
            memo[tid] = found
        return memo[tid]

    held = {t["id"]: roots(t["id"]) for t in tasks if state_of(state, t["id"]) == "pending"}
    return {tid: found for tid, found in held.items() if found}


def settled(tid: str, state: State, roots: dict[str, set[str]]) -> bool:
    """Terminal, or held behind a parked or abandoned task (so it can never start). A task held
    only by a hard stop is not settled: the owner's answer can release it."""
    return state_of(state, tid) in TERMINAL or any(
        state_of(state, root) in GIVEN_UP for root in roots.get(tid, set())
    )


def milestone_status(spec: str, milestone: str, tasks: list[Task], state: State,
                     landed: dict[str, dict[str, Any]]) -> dict[str, Any]:  # fmt: skip
    """Tasks, `all_terminal`, `held`, `last_landing`, gate records and `closed` of a milestone.

    `all_terminal`: every task is settled (terminal, or held behind a parked or abandoned task;
    those are listed in `held`). Closed: all settled and the newest gate record for it is a pass
    made at or after its last landing (a failing record keeps it open until fix-forward tasks
    land and a new, passing record exists).
    """
    members = [t for t in tasks if t["milestone"] == milestone]
    states = [state_of(state, t["id"]) for t in members]
    roots = hold_roots(tasks, state)
    all_terminal = all(settled(t["id"], state, roots) for t in members)
    held = [{"id": t["id"], "held_by": sorted(roots[t["id"]])} for t in members if t["id"] in roots]
    times = [str(landed[f"{spec}-{t['id']}"].get("time", ""))
             for t in members if f"{spec}-{t['id']}" in landed]  # fmt: skip
    last = max(times, default=None)
    gates = [g for g in cast(list[dict[str, Any]], state.get("gates", []))
             if g.get("milestone") == milestone]  # fmt: skip
    newest = gates[-1] if gates else None
    closed = bool(all_terminal and newest and newest.get("result") == "pass"
                  and (last is None or str(newest.get("time")) >= last))  # fmt: skip
    return {
        "milestone": milestone,
        "tasks": [
            {"id": t["id"], "task": task_name(spec, t), "state": s} for t, s in zip(members, states)
        ],
        "all_terminal": all_terminal,
        "held": held,
        "last_landing": last,
        "gates": gates,
        "closed": closed,
    }


def current_milestone(spec: str, plan: Plan, tasks: list[Task], state: State) -> str | None:
    landed = landings(spec, tasks)
    for milestone in milestone_order(plan, tasks):
        if not milestone_status(spec, milestone, tasks, state, landed)["closed"]:
            return milestone
    return None


def counted(path: str) -> bool:
    """Whether a changed path counts as milestone lines (tests, generated code, docs don't)."""
    parts = path.split("/")
    return not (
        "tests" in parts[:-1]
        or "e2e" in parts[:-1]
        or ".test." in parts[-1]
        or "src/api/generated/" in path
        or parts[-1] == "openapi.json"
        or parts[0] == "docs"
    )


def changed_lines(old: str, new: str) -> int:
    out = git_quiet("-C", str(main_checkout()), "diff", "--numstat", "--no-renames", old, new)
    total = 0
    for line in (out or "").splitlines():
        added, deleted, path = [*line.split("\t"), "", "", ""][:3]
        if added.isdigit() and deleted.isdigit() and counted(path):
            total += int(added) + int(deleted)
    return total


def milestone_range(spec: str, milestone: str, tasks: list[Task],
                    landed: dict[str, dict[str, Any]],
                    order: list[str] | None = None) -> dict[str, str] | None:  # fmt: skip
    """`old_main` of the milestone's first landing to `new_main` of its last, or None.

    Only landings of the milestone's own tasks count, and only those before the first landing
    of a later milestone: fix-forward landing after that point never widens the range."""

    def entry_of(task: Task) -> dict[str, Any] | None:
        return landed.get(f"{spec}-{task['id']}")

    later: set[str] = set()
    if order and milestone in order:
        later = set(order[order.index(milestone) + 1 :])
    cutoff = min((str(e.get("time", "")) for t in tasks
                  if t["milestone"] in later and (e := entry_of(t))), default=None)  # fmt: skip
    entries = [e for t in tasks if t["milestone"] == milestone and (e := entry_of(t))
               and (cutoff is None or str(e.get("time", "")) < cutoff)]  # fmt: skip
    if not entries:
        return None
    entries.sort(key=lambda e: str(e.get("time", "")))
    return {"from": str(entries[0].get("old_main", "")), "to": str(entries[-1].get("new_main", ""))}


def milestone_actual(spec: str, milestone: str, tasks: list[Task],
                     landed: dict[str, dict[str, Any]]) -> int:  # fmt: skip
    """Actual changed lines of the landed commits of a milestone's tasks."""
    actual = 0
    for task in (t for t in tasks if t["milestone"] == milestone):
        entry = landed.get(f"{spec}-{task['id']}")
        if entry and entry.get("old_main") and entry.get("new_main"):
            actual += changed_lines(str(entry["old_main"]), str(entry["new_main"]))
    return actual


# --- commands --------------------------------------------------------------------------------


def backlog_statuses(root: Path) -> dict[str, str]:
    """Spec id -> Status cell of the build-order table(s) of `docs/BACKLOG.md` in `root`."""
    path = root / "docs" / "BACKLOG.md"
    try:
        lines = path.read_text().splitlines()
    except OSError as exc:
        raise InputError(f"cannot read {path}: {exc}") from exc
    statuses: dict[str, str] = {}
    header: list[str] | None = None
    for line in lines:
        if not line.startswith("|"):
            header = None
            continue
        row = cells(line)
        if header is None:
            header = row
            continue
        if "Spec" in header and "Status" in header and len(row) == len(header):
            match = BACKLOG_SPEC_RE.match(row[header.index("Spec")])
            if match:
                statuses[match.group(1)] = row[header.index("Status")]
    return statuses


def cmd_approved(args: argparse.Namespace) -> tuple[int, dict[str, Any]]:
    spec = check_spec(args.spec)
    statuses = backlog_statuses(current_checkout())
    reasons: list[str] = []
    status = statuses.get(spec)
    if status is None:
        reasons.append(f"docs/BACKLOG.md has no row for spec {spec}")
    elif status not in RUNNABLE_STATUSES:
        reasons.append(f"BACKLOG status of {spec} is '{status}', not planned or building")
    try:
        text = find_plan(spec).read_text()
        if not APPROVAL_RE.search(text):
            reasons.append("plan.md has no 'Approved by the owner on <date>.' line")
    except (InputError, OSError) as exc:
        reasons.append(str(exc))
    if spec not in FOUNDATION:
        for foundation in FOUNDATION:
            found = statuses.get(foundation, "missing")
            if found != "done":
                reasons.append(f"Foundation spec {foundation} is '{found}', not done")
    for reason in reasons:
        say(f"not approved: {reason}")
    return (1 if reasons else 0), {"spec": spec, "approved": not reasons, "reasons": reasons}


def summary(spec: str, plan: Plan, state: State) -> dict[str, Any]:
    tasks = run_tasks(plan, state)
    states = {t["id"]: state_of(state, t["id"]) for t in tasks}
    counts: dict[str, int] = {}
    for value in states.values():
        counts[value] = counts.get(value, 0) + 1
    return {"spec": spec, "milestones": milestone_order(plan, tasks), "counts": counts,
            "tasks": states}  # fmt: skip


def cmd_init(args: argparse.Namespace) -> tuple[int, dict[str, Any]]:
    spec = check_spec(args.spec)
    plan = parse_plan(find_plan(spec))
    with state_lock(spec):
        found = load_state(spec)
        created = found is None
        state: State = found or {"spec": spec, "tasks": {}, "extra_tasks": [], "gates": []}
        tasks = run_tasks(plan, state)
        added = [t["id"] for t in tasks if t["id"] not in state["tasks"]]
        for tid in added:
            state["tasks"][tid] = new_task_state()
        write_state(spec, state)
    say(f"{spec}: {'created' if created else 'resumed'}, {len(added)} task(s) added")
    return 0, {**summary(spec, plan, state), "created": created, "added": added}


def held_tasks(spec: str, tasks: list[Task], state: State) -> list[dict[str, Any]]:
    """Pending tasks behind a parked, hard-stopped or abandoned task (directly or not)."""
    roots = hold_roots(tasks, state)
    return [
        {"id": t["id"], "task": task_name(spec, t), "held_by": sorted(roots[t["id"]])}
        for t in sorted(tasks, key=lambda t: int(t["id"]))
        if t["id"] in roots
    ]


def frontier(spec: str, tasks: list[Task], state: State, milestone: str | None
             ) -> list[dict[str, Any]]:  # fmt: skip
    flying = [t for t in tasks if holds_place(state, t["id"])]
    taken = used_slots() | {int(state["tasks"][t["id"]]["slot"]) for t in flying
                            if state["tasks"][t["id"]].get("slot")}  # fmt: skip
    free = [slot for slot in SLOTS if slot not in taken]
    count = len(flying)
    ui = sum(1 for t in flying if t["ui"])
    schema = sum(1 for t in flying if t["schema"])
    start: list[dict[str, Any]] = []
    for task in sorted(tasks, key=lambda t: int(t["id"])):
        ready = (task["milestone"] == milestone and state_of(state, task["id"]) == "pending"
                 and all(state_of(state, b) == "landed" for b in task["blocked_by"]))  # fmt: skip
        fits = (count < MAX_IN_FLIGHT and free and not (task["ui"] and ui >= MAX_UI)
                and not (task["schema"] and schema >= MAX_SCHEMA))  # fmt: skip
        if ready and fits:
            start.append({"id": task["id"], "task": task_name(spec, task), "slot": free.pop(0),
                          "model": model_for(task), "ui": task["ui"],
                          "schema": task["schema"]})  # fmt: skip
            count, ui, schema = count + 1, ui + task["ui"], schema + task["schema"]
    return start


def model_for(task: Task) -> str:
    return "opus" if task["complexity"] == "complex" else "sonnet"


def cmd_next(args: argparse.Namespace) -> tuple[int, dict[str, Any]]:
    spec = check_spec(args.spec)
    plan = parse_plan(find_plan(spec))
    state = require_state(spec)
    tasks = run_tasks(plan, state)
    milestone = current_milestone(spec, plan, tasks, state)
    gate_due = False
    if milestone is not None:
        status = milestone_status(spec, milestone, tasks, state, landings(spec, tasks))
        gate_due = bool(status["all_terminal"])
    start = frontier(spec, tasks, state, milestone)
    roots = hold_roots(tasks, state)
    return 0, {
        "spec": spec, "milestone": milestone, "gate_due": gate_due, "start": start,
        "held": held_tasks(spec, tasks, state),
        "in_flight": [t["id"] for t in tasks if in_flight(state_of(state, t["id"]))],
        "all_terminal": all(settled(t["id"], state, roots) for t in tasks),
    }  # fmt: skip


def cmd_mark(args: argparse.Namespace) -> tuple[int, dict[str, Any]]:
    spec = check_spec(args.spec)
    if args.state not in STATES:
        raise InputError(f"unknown state {args.state!r}; one of {', '.join(STATES)}")
    if args.slot is not None and args.slot not in SLOTS:
        raise InputError(f"slot {args.slot} must be one of 1, 2, 3")
    plan = parse_plan(find_plan(spec))
    with changing_state(spec) as state:
        task = task_by_id(run_tasks(plan, state), args.id)
        record = state["tasks"].setdefault(args.id, new_task_state())
        before = str(record["state"])
        if before == "landed" and args.state != "landed":
            raise InputError(
                f"task {args.id} has landed; it cannot move to {args.state} "
                "(a gate problem is a milestone-level hard stop, not a task state)"
            )
        needs_slot = in_flight(args.state) and args.state != "hard-stop"
        if needs_slot and args.slot is None and record.get("slot") is None:
            raise InputError(f"task {args.id} has no slot yet; pass --slot N to mark {args.state}")
        if args.state == "implementing":  # a replacement agent keeps the first start time
            record["started"] = record.get("started") or now()
            record["model"] = record.get("model") or model_for(task)
        if args.state == "reviewing" and before != "reviewing":
            record["review_round"] = int(record.get("review_round") or 0) + 1
        record["state"] = args.state
        record["last_activity"] = now()
        for key in ("slot", "agent", "note"):
            if getattr(args, key) is not None:
                record[key] = getattr(args, key)
    say(f"{spec}-{args.id}: {before} -> {args.state}")
    return 0, {"spec": spec, "id": args.id, "from": before, "to": args.state, "task": record}


def cmd_activity(args: argparse.Namespace) -> tuple[int, dict[str, Any]]:
    spec = check_spec(args.spec)
    plan = parse_plan(find_plan(spec))
    with changing_state(spec) as state:
        task_by_id(run_tasks(plan, state), args.id)
        record = state["tasks"].setdefault(args.id, new_task_state())
        record["last_activity"] = now()
    return 0, {"spec": spec, "id": args.id, "last_activity": record["last_activity"]}


def newest_branch_commit(spec: str, task: Task) -> float | None:
    """Commit time of the newest commit on the task branch that is not on main."""
    branch = f"refs/heads/task/{task_name(spec, task)}"
    out = git_quiet("-C", str(main_checkout()), "log", "-1", "--format=%ct",
                    f"refs/heads/main..{branch}")  # fmt: skip
    return float(out) if out and out.isdigit() else None


def cmd_stale(args: argparse.Namespace) -> tuple[int, dict[str, Any]]:
    spec = check_spec(args.spec)
    plan = parse_plan(find_plan(spec))
    state = require_state(spec)
    limit = args.minutes * 60
    current = datetime.now(timezone.utc).timestamp()
    stale: list[dict[str, Any]] = []
    for task in run_tasks(plan, state):
        record = state["tasks"].get(task["id"], {})
        current_state = state_of(state, task["id"])
        if not (current_state in AGENT_STATES
                or (current_state == "needs-repair" and record.get("agent"))):  # fmt: skip
            continue
        stamps = [epoch(record["last_activity"])] if record.get("last_activity") else []
        commit = newest_branch_commit(spec, task)
        stamps += [commit] if commit is not None else []
        last = max(stamps, default=0.0)
        if current - last > limit:
            stale.append({"id": task["id"], "task": task_name(spec, task),
                          "state": record.get("state"), "agent": record.get("agent"),
                          "last_activity": record.get("last_activity"),
                          "silent_minutes": int((current - last) // 60)})  # fmt: skip
    return 0, {"spec": spec, "minutes": args.minutes, "stale": stale}


def queue_outcome(spec: str, task: Task, before: str, landed: dict[str, dict[str, Any]]
                  ) -> str | None:  # fmt: skip
    """The state the merge queue's records give a task in state `before`, or None to keep it.

    Landed and parked are facts and win over any state but `landed` and `abandoned` (a parked
    task may still land). `needs-repair` only for a `ready` task whose ticket carries `failure`
    and `ready: false`: the post-commit hook drops `failure` on a repair commit and keeps
    `attempt_count`, so a task in a repair round is never pushed back.
    """
    task_id = f"{spec}-{task['id']}"
    if before in ("landed", "abandoned"):
        return None
    if task_id in landed:
        return "landed"
    backlog = backlog_dir()
    if before == "parked":
        return None
    parked = read_json(backlog / "parked" / f"{task_id}.json")
    if parked and parked.get("branch") == task_branch(spec, task):
        return "parked"
    ticket = read_json(backlog / "queue" / f"{task_id}.json")
    if before == "ready" and ticket and ticket.get("failure") and ticket.get("ready") is False:
        return "needs-repair"
    return None


def cmd_sync(args: argparse.Namespace) -> tuple[int, dict[str, Any]]:
    spec = check_spec(args.spec)
    plan = parse_plan(find_plan(spec))
    changes: list[dict[str, str]] = []
    with changing_state(spec) as state:
        tasks = run_tasks(plan, state)
        landed = landings(spec, tasks)
        for task in sorted(tasks, key=lambda t: int(t["id"])):
            before = state_of(state, task["id"])
            after = queue_outcome(spec, task, before, landed)
            if after is None or after == before:
                continue
            record = state["tasks"].setdefault(task["id"], new_task_state())
            record.update(state=after, last_activity=now())
            changes.append({"id": task["id"], "from": before, "to": after})
    for change in changes:
        say(f"{spec}-{change['id']}: {change['from']} -> {change['to']}")
    return 0, {"spec": spec, "changes": changes}


def next_task_id(tasks: Iterable[Task]) -> str:
    number = max((int(t["id"]) for t in tasks), default=0) + 1
    if number >= CLOSING_ID:
        raise InputError(f"no free task id: the next would be {number}; 99 is the closing task")
    return f"{number:02d}"


def cmd_add_task(args: argparse.Namespace) -> tuple[int, dict[str, Any]]:
    spec = check_spec(args.spec)
    if not SLUG_RE.match(args.slug):
        raise InputError(f"slug {args.slug!r} must match [a-z0-9][a-z0-9-]*")
    if args.complexity not in COMPLEXITIES:
        raise InputError(f"complexity {args.complexity!r} must be standard or complex")
    if not args.title.strip() or not args.milestone.strip():
        raise InputError("title and milestone must not be empty")
    if args.lines < 0:
        raise InputError(f"--lines {args.lines} must not be negative")
    blocked = blockers_cell(args.blocked_by, "--blocked-by") if args.blocked_by else []
    try:
        ticket = Path(args.ticket).read_text()
    except OSError as exc:
        raise InputError(f"cannot read ticket {args.ticket}: {exc}") from exc
    plan = parse_plan(find_plan(spec))
    with changing_state(spec) as state:
        tasks = run_tasks(plan, state)
        known = {t["id"] for t in tasks}
        unknown = [b for b in blocked if b not in known]
        if unknown:
            raise InputError(f"unknown blocker {', '.join(unknown)}")
        milestones = all_milestones(plan, tasks)
        target_milestone = args.milestone.strip()
        if target_milestone not in milestones and not args.new_milestone:
            raise InputError(
                f"unknown milestone {args.milestone!r}; pass --new-milestone to add it after "
                "the last"
            )
        order = [*milestones, target_milestone]
        by_id = {t["id"]: t for t in tasks}
        later = [b for b in blocked if later_milestone(by_id[b], target_milestone, order)]
        if later:
            raise InputError(
                f"blocker {', '.join(later)} is in a later milestone than {target_milestone}"
            )
        task: Task = {
            "id": next_task_id(tasks), "slug": args.slug, "title": args.title.strip(),
            "blocked_by": blocked, "complexity": args.complexity, "ui": args.ui,
            "schema": args.schema, "lines": args.lines, "milestone": args.milestone.strip(),
        }  # fmt: skip
        target = state_dir(spec) / "tasks" / f"{task['id']}-{task['slug']}.md"
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(ticket)
        state.setdefault("extra_tasks", []).append(task)
        state["tasks"][task["id"]] = new_task_state()
    say(f"{task_name(spec, task)} added to milestone {task['milestone']}")
    return 0, {"spec": spec, "id": task["id"], "task": task_name(spec, task),
               "milestone": task["milestone"], "ticket": str(target)}  # fmt: skip


def cmd_milestone(args: argparse.Namespace) -> tuple[int, dict[str, Any]]:
    spec = check_spec(args.spec)
    plan = parse_plan(find_plan(spec))
    state = require_state(spec)
    tasks = run_tasks(plan, state)
    order = milestone_order(plan, tasks)
    milestone = args.milestone or current_milestone(spec, plan, tasks, state)
    if milestone is None:
        milestone = order[-1] if order else None
    if milestone is None or milestone not in order:
        raise InputError(f"unknown milestone {milestone!r}; one of {', '.join(order)}")
    landed = landings(spec, tasks)
    status = milestone_status(spec, milestone, tasks, state, landed)
    actual = milestone_actual(spec, milestone, tasks, landed)
    goals = {m["id"]: m for m in cast(list[Milestone], plan["milestones"])}
    return 0, {
        "spec": spec, **status, "goal": goals.get(milestone, {}).get("goal"),
        "est_lines": goals.get(milestone, {}).get("lines"),
        "task_lines": sum(int(t["lines"]) for t in tasks if t["milestone"] == milestone),
        "actual_lines": actual, "range": milestone_range(spec, milestone, tasks, landed, order),
    }  # fmt: skip


def cmd_gate_result(args: argparse.Namespace) -> tuple[int, dict[str, Any]]:
    spec = check_spec(args.spec)
    if not SHA_RE.match(args.sha):
        raise InputError(f"sha {args.sha!r} is not a commit SHA (7-40 lowercase hex)")
    plan = parse_plan(find_plan(spec))
    with changing_state(spec) as state:
        order = milestone_order(plan, run_tasks(plan, state))
        if args.milestone not in order:
            raise InputError(f"unknown milestone {args.milestone!r}; one of {', '.join(order)}")
        record = {"milestone": args.milestone, "sha": args.sha, "result": args.result,
                  "time": now(), "report": args.report}  # fmt: skip
        state.setdefault("gates", []).append(record)
    say(f"{spec} {args.milestone}: gate {args.result} at {args.sha[:12]}")
    return 0, {"spec": spec, "gate": record}


# --- command line ----------------------------------------------------------------------------


class Parser(argparse.ArgumentParser):
    def error(self, message: str) -> NoReturn:
        self.print_usage(sys.stderr)
        emit({"error": message})
        sys.exit(2)


def emit(data: dict[str, Any]) -> None:
    print(json.dumps(data), flush=True)


def build_parser() -> Parser:
    parser = Parser(prog="backlog.py", description=__doc__.split("\n\n")[0] if __doc__ else "")
    sub = parser.add_subparsers(dest="command", required=True, parser_class=Parser)
    for name in ("approved", "init", "next", "sync"):
        sub.add_parser(name).add_argument("spec")
    mark = sub.add_parser("mark")
    for arg in ("spec", "id", "state"):
        mark.add_argument(arg)
    mark.add_argument("--slot", type=int)
    mark.add_argument("--agent")
    mark.add_argument("--note")
    activity = sub.add_parser("activity")
    activity.add_argument("spec")
    activity.add_argument("id")
    stale = sub.add_parser("stale")
    stale.add_argument("spec")
    stale.add_argument("--minutes", type=int, default=STALE_MINUTES)
    add = sub.add_parser("add-task")
    add.add_argument("spec")
    for arg in ("--slug", "--title", "--milestone", "--ticket"):
        add.add_argument(arg, required=True)
    add.add_argument("--blocked-by", default="")
    add.add_argument("--complexity", default="standard")
    add.add_argument("--ui", action="store_true")
    add.add_argument("--schema", action="store_true")
    add.add_argument("--lines", type=int, default=0)
    add.add_argument("--new-milestone", action="store_true")
    milestone = sub.add_parser("milestone")
    milestone.add_argument("spec")
    milestone.add_argument("--milestone")
    gate = sub.add_parser("gate-result")
    gate.add_argument("spec")
    gate.add_argument("--milestone", required=True)
    gate.add_argument("--sha", required=True)
    result = gate.add_mutually_exclusive_group(required=True)
    result.add_argument("--pass", dest="result", action="store_const", const="pass")
    result.add_argument("--fail", dest="result", action="store_const", const="fail")
    gate.add_argument("--report")
    return parser


COMMANDS = {
    "approved": cmd_approved, "init": cmd_init, "next": cmd_next, "mark": cmd_mark,
    "activity": cmd_activity, "stale": cmd_stale, "sync": cmd_sync, "add-task": cmd_add_task,
    "milestone": cmd_milestone, "gate-result": cmd_gate_result,
}  # fmt: skip


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        code, data = COMMANDS[args.command](args)
    except InputError as exc:
        say(str(exc))
        emit({"error": str(exc)})
        return 2
    emit(data)
    return code


if __name__ == "__main__":
    sys.exit(main())
