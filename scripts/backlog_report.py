#!/usr/bin/env python3
"""Leftovers, decisions, status and closing a spec for `/build` (spec 00e, ticket 04).

  backlog_report.py leftover <spec> --what W --where P --why Y --lines N [--schema]
             [--dependency] [--task NN]       append a leftover to leftovers.jsonl
  backlog_report.py leftovers <spec>          split the leftovers not marked built into `auto`
                                              (<= 200 lines, no schema, no dependency) and
                                              `owner`; marked ones under `built`; each item
                                              has its number `n` (1 = first recorded)
  backlog_report.py mark-built <spec> <n>[,<n>..] --task NN
                                              mark leftovers as built by task NN (the cleanup
                                              task made from them), so `leftovers` no longer
                                              offers them; refuses one built by another task;
                                              lines it cannot parse are kept as they are
  backlog_report.py decision <spec> --task NN --question Q --options O --choice C --reason R
             [--adr N]                        append a decision to decisions.jsonl
  backlog_report.py status [<spec>] [--json]  progress, in flight, parked, open hard stops,
                                              leftovers, last gate and live status
  backlog_report.py report <spec> --milestone M --gate-report PATH --findings FILE
                                              write reports/M.md
  backlog_report.py close <spec>              run in the closing task's worktree: decision log,
                                              run-time tasks and owner leftovers into plan.md,
                                              tickets into issues/, BACKLOG row `done`,
                                              reports/end-of-spec.md
  backlog_report.py set-status <spec> <status>  set the spec's BACKLOG row status (current checkout)

The contract is the "Shared contract for tickets 02-05" in
docs/plans/00e-project-skills-orchestration/plan.md. Run state lives in the main checkout under
`.backlog/<spec>/`; the plan and BACKLOG come from the current checkout. The helpers come from
scripts/backlog.py. Output: one JSON object as the last stdout line (`status` without --json
prints text); exit 0 ok, 1 refused (the JSON says why), 2 usage or input error.

Hard stop files (`hard-stops/<NN>-<n>.md`, written by backlog_check.py) are read leniently:
front matter between `---` lines, `key: value` with JSON-quoted or bare values; a file without a
readable `status` counts as open.

`report`: the findings file may be missing (no findings were written); the gate report must
exist. `close` refuses (exit 1) in the main checkout or while a task is not settled (terminal,
or held behind a parked or abandoned task; a hard stop keeps its dependents open); it is
idempotent: rows, tasks and tickets already present are not added twice. Run-time tasks in a
new milestone (`cleanup`) also get a row in the plan's Milestones table. Leftovers for the
owner are every leftover not built by a landed task (never marked, or marked by a task that
did not land); `close` lists them in the end-of-spec report and in a `## Leftovers` table of
plan.md (added at the end when missing), and lists the held tasks in the report.

Stdlib only, Python 3.9+ (system python3).
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any, NoReturn, cast

import backlog
from backlog import InputError, State, Task

AUTO_MAX_LINES = 200
BACKLOG_STATUSES = ("draft", "grilled", "approved", "planned", "building", "done")
DECISION_LOG_HEADING = backlog.DECISION_LOG_HEADING
LEFTOVERS_HEADING = "## Leftovers"
LEFTOVERS_HEADER = ("What", "Where", "Why", "Lines", "Schema", "Dependency")
EXTRA_MILESTONE_GOAL = "Run-time tasks added during the build"

Item = dict[str, Any]


# --- small helpers ---------------------------------------------------------------------------


def check_task(value: str) -> str:
    if not backlog.ID_RE.match(value):
        raise InputError(f"task {value!r} is not a two-digit task id")
    return value


def require_text(args: argparse.Namespace, *names: str) -> None:
    for name in names:
        if not str(getattr(args, name)).strip():
            raise InputError(f"--{name} must not be empty")


def append_jsonl(spec: str, name: str, item: Item) -> None:
    with backlog.state_lock(spec), (backlog.state_dir(spec) / name).open("a") as handle:
        handle.write(json.dumps(item) + "\n")


def read_lines(spec: str, name: str) -> list[str]:
    try:
        return (backlog.state_dir(spec) / name).read_text().splitlines()
    except OSError:
        return []


def parsed_lines(lines: list[str]) -> list[tuple[int, Item]]:
    """(line index, object) of every line that is a JSON object; other lines are skipped."""
    found: list[tuple[int, Item]] = []
    for index, line in enumerate(lines):
        try:
            item = json.loads(line)
        except ValueError:
            continue
        if isinstance(item, dict):
            found.append((index, cast(Item, item)))
    return found


def read_jsonl(spec: str, name: str) -> list[Item]:
    return [item for _, item in parsed_lines(read_lines(spec, name))]


def read_leftovers(spec: str) -> list[Item]:
    """Every leftover with its number `n` (1 = first recorded)."""
    return [{**item, "n": n} for n, item in enumerate(read_jsonl(spec, "leftovers.jsonl"), 1)]


def split_leftovers(items: list[Item]) -> tuple[list[Item], list[Item]]:
    """(`auto`, `owner`) of the given leftovers by size, schema and dependency."""
    auto: list[Item] = []
    owner: list[Item] = []
    for item in items:
        try:
            small = int(item.get("lines", 0)) <= AUTO_MAX_LINES
        except (TypeError, ValueError) as exc:
            raise InputError(f"leftovers.jsonl: bad lines in {item.get('what')!r}") from exc
        plain = not item.get("schema") and not item.get("dependency")
        (auto if small and plain else owner).append(item)
    return auto, owner


def unbuilt(items: list[Item]) -> list[Item]:
    return [item for item in items if not item.get("built")]


def owner_leftovers(items: list[Item], state: State) -> list[Item]:
    """Leftovers not built by a landed task: never marked, or marked by a task that didn't land."""

    def built(item: Item) -> bool:
        return bool(item.get("built")) and backlog.state_of(state, str(item["built"])) == "landed"

    return [item for item in items if not built(item)]


def cell(value: object) -> str:
    return " ".join(str(value).split()).replace("|", "\\|")


def table_row(values: list[object]) -> str:
    return "| " + " | ".join(cell(v) for v in values) + " |"


def plan_ids(plan: backlog.Plan) -> set[str]:
    return {t["id"] for t in cast(list[Task], plan["tasks"])}


# --- hard stops ------------------------------------------------------------------------------


def parse_front_matter(text: str) -> dict[str, str]:
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        return {}
    data: dict[str, str] = {}
    for line in lines[1:]:
        if line.strip() == "---":
            break
        key, sep, value = line.partition(":")
        if not sep or not key.strip():
            continue
        data[key.strip()] = unquote(value.strip())
    return data


def unquote(value: str) -> str:
    try:
        parsed = json.loads(value)
    except ValueError:
        return value
    return parsed if isinstance(parsed, str) else value


def hard_stops(spec: str) -> list[Item]:
    found: list[Item] = []
    for path in sorted((backlog.state_dir(spec) / "hard-stops").glob("*.md")):
        try:
            data = parse_front_matter(path.read_text())
        except OSError:
            continue
        found.append({**data, "stop": path.name, "status": data.get("status") or "open"})
    return found


def open_hard_stops(spec: str) -> list[Item]:
    return [h for h in hard_stops(spec) if h["status"] != "answered"]


# --- status ----------------------------------------------------------------------------------


def last_gate(state: State) -> Item | None:
    gates = cast(list[Item], state.get("gates", []))
    if not gates:
        return None
    gate = dict(gates[-1])
    sha = str(gate.get("sha", ""))
    head = backlog.git_quiet("-C", str(backlog.main_checkout()), "rev-parse", "main")
    gate["is_main"] = bool(sha and head and head.startswith(sha))
    return gate


def unsettled(tasks: list[Task], state: State) -> list[str]:
    """IDs of tasks neither terminal nor held behind a parked or abandoned task."""
    roots = backlog.hold_roots(tasks, state)
    return [t["id"] for t in tasks if not backlog.settled(t["id"], state, roots)]


def live_status(spec: str, tasks: list[Task], state: State) -> str:
    if unsettled(tasks, state):
        return "building"
    try:
        return backlog.backlog_statuses(backlog.current_checkout()).get(spec, "unknown")
    except InputError:
        return "unknown"


def task_summary(spec: str, task: Task, state: State) -> Item:
    entry = state["tasks"].get(task["id"], {})
    return {
        "id": task["id"],
        "task": backlog.task_name(spec, task),
        "state": backlog.state_of(state, task["id"]),
        "slot": entry.get("slot"),
        "note": entry.get("note"),
    }


def spec_status(spec: str) -> Item:
    plan = backlog.parse_plan(backlog.find_plan(spec))
    state = backlog.require_state(spec)
    tasks = backlog.run_tasks(plan, state)
    summaries = [task_summary(spec, t, state) for t in tasks]
    progress: list[Item] = []
    for milestone in backlog.milestone_order(plan, tasks):
        members = [s for s, t in zip(summaries, tasks) if t["milestone"] == milestone]
        landed = sum(1 for s in members if s["state"] == "landed")
        progress.append({"milestone": milestone, "landed": landed, "total": len(members)})
    leftovers = read_leftovers(spec)
    auto, owner = split_leftovers(unbuilt(leftovers))
    built = len(leftovers) - len(auto) - len(owner)
    return {
        "spec": spec,
        "status": live_status(spec, tasks, state),
        "progress": progress,
        "in_flight": [s for s in summaries if backlog.in_flight(s["state"])],
        "parked": [s for s in summaries if s["state"] == "parked"],
        "hard_stops": open_hard_stops(spec),
        "leftovers": {
            "total": len(leftovers),
            "auto": len(auto),
            "owner": len(owner),
            "built": built,
        },
        "last_gate": last_gate(state),
    }


def spec_dirs() -> list[str]:
    root = backlog.backlog_dir()
    names = (p.parent.name for p in root.glob("*/state.json"))
    return sorted(n for n in names if backlog.SPEC_RE.match(n))


def gate_line(gate: Item | None) -> str:
    if not gate:
        return "last gate: none"
    verdict = "is" if gate["is_main"] else "is NOT"
    sha = str(gate["sha"])[:12]
    return f"last gate: {gate['milestone']} {gate['result']} at {sha} ({verdict} the current main)"


def render_status(item: Item) -> list[str]:
    if "error" in item:
        return [f"Spec {item['spec']}: error: {item['error']}"]
    flying = ", ".join(f"{s['task']} ({s['state']})" for s in item["in_flight"])
    parked = ", ".join(s["task"] for s in item["parked"])
    stops = item["hard_stops"]
    left = item["leftovers"]
    lines = [f"Spec {item['spec']}: {item['status']}"]
    lines += [f"  {p['milestone']}: {p['landed']}/{p['total']} landed" for p in item["progress"]]
    lines += [f"  in flight: {flying or 'none'}", f"  parked: {parked or 'none'}"]
    lines.append(f"  open hard stops: {len(stops)}")
    for h in stops:
        lines.append(
            f"    {h['stop']}: {h.get('kind', '?')} {h.get('detail') or h.get('question', '')}"
        )
    lines.append(
        f"  leftovers: {left['total']} ({left['auto']} auto, {left['owner']} for the owner, "
        f"{left['built']} built)"
    )
    lines.append(f"  {gate_line(item['last_gate'])}")
    return lines


def cmd_status(args: argparse.Namespace) -> tuple[int, Item | None]:
    specs = [backlog.check_spec(args.spec)] if args.spec else spec_dirs()
    items: list[Item] = []
    for spec in specs:
        try:
            items.append(spec_status(spec))
        except InputError as exc:
            if args.spec:
                raise
            items.append({"spec": spec, "error": str(exc)})
    if args.json:
        return 0, {"specs": items}
    for item in items:
        print("\n".join(render_status(item)))
    if not items:
        print("No spec has a run state.")
    return 0, None


# --- leftovers and decisions -----------------------------------------------------------------


def cmd_leftover(args: argparse.Namespace) -> tuple[int, Item | None]:
    spec = backlog.check_spec(args.spec)
    if args.lines < 0:
        raise InputError("--lines must not be negative")
    require_text(args, "what", "where", "why")
    item: Item = {
        "what": args.what,
        "where": args.where,
        "why": args.why,
        "lines": args.lines,
        "schema": args.schema,
        "dependency": args.dependency,
        "task": check_task(args.task) if args.task else None,
        "time": backlog.now(),
    }
    append_jsonl(spec, "leftovers.jsonl", item)
    return 0, {"spec": spec, "leftover": item}


def cmd_leftovers(args: argparse.Namespace) -> tuple[int, Item | None]:
    spec = backlog.check_spec(args.spec)
    items = read_leftovers(spec)
    auto, owner = split_leftovers(unbuilt(items))
    built = [item for item in items if item.get("built")]
    return 0, {"spec": spec, "auto": auto, "owner": owner, "built": built}


def leftover_numbers(value: str) -> list[int]:
    parts = [part.strip() for part in value.split(",")]
    if not all(part.isdigit() and int(part) > 0 for part in parts):
        raise InputError(f"{value!r}: each leftover number must be a whole number from 1")
    return sorted({int(part) for part in parts})


def cmd_mark_built(args: argparse.Namespace) -> tuple[int, Item | None]:
    spec = backlog.check_spec(args.spec)
    numbers = leftover_numbers(args.numbers)
    task = check_task(args.task)
    plan = backlog.parse_plan(backlog.find_plan(spec))
    with backlog.state_lock(spec):
        backlog.task_by_id(backlog.run_tasks(plan, backlog.require_state(spec)), task)
        lines = read_lines(spec, "leftovers.jsonl")
        items = parsed_lines(lines)
        missing = [n for n in numbers if n > len(items)]
        if missing:
            raise InputError(f"no leftover {', '.join(map(str, missing))}; {len(items)} recorded")
        taken = [f"{n} already built by {items[n - 1][1]['built']}" for n in numbers
                 if items[n - 1][1].get("built") not in (None, task)]  # fmt: skip
        if taken:
            raise InputError(f"leftover {'; '.join(taken)}")
        for n in numbers:
            index, item = items[n - 1]
            lines[index] = json.dumps({**item, "built": task})  # unreadable lines stay as they are
        path = backlog.state_dir(spec) / "leftovers.jsonl"
        tmp = path.with_name(f"{path.name}.tmp")
        tmp.write_text("".join(line + "\n" for line in lines))
        tmp.replace(path)
    return 0, {"spec": spec, "task": task, "marked": numbers}


def cmd_decision(args: argparse.Namespace) -> tuple[int, Item | None]:
    spec = backlog.check_spec(args.spec)
    require_text(args, "question", "options", "choice", "reason")
    item: Item = {
        "date": backlog.now()[:10],
        "task": check_task(args.task),
        "question": args.question,
        "options": args.options,
        "choice": args.choice,
        "reason": args.reason,
    }
    if args.adr is not None:
        item["adr"] = args.adr
    append_jsonl(spec, "decisions.jsonl", item)
    return 0, {"spec": spec, "decision": item}


# --- set-status ------------------------------------------------------------------------------


def replace_cell(line: str, index: int, value: str) -> str:
    """`line` with only the text of cell `index` replaced; other cells stay byte for byte."""
    parts = re.split(r"(?<!\\)\|", line)
    seg = parts[index + 1]
    if seg.strip():
        lead = seg[: len(seg) - len(seg.lstrip())]
        trail = seg[len(seg.rstrip()) :]
    else:
        lead, trail = " ", " "
    parts[index + 1] = f"{lead}{value}{trail}"
    return "|".join(parts)


def planned_backlog_status(root: Path, spec: str, status: str) -> tuple[Path, str, str]:
    """(path, new text, old status) with the Status cell of the spec's row replaced; no write."""
    path = root / "docs" / "BACKLOG.md"
    try:
        lines = path.read_text().split("\n")
    except OSError as exc:
        raise InputError(f"cannot read {path}: {exc}") from exc
    header: list[str] | None = None
    for i, line in enumerate(lines):
        if not line.startswith("|"):
            header = None
            continue
        row = backlog.cells(line)
        if header is None:
            header = row
            continue
        if "Spec" not in header or "Status" not in header or len(row) != len(header):
            continue
        match = backlog.BACKLOG_SPEC_RE.match(row[header.index("Spec")])
        if match and match.group(1) == spec:
            lines[i] = replace_cell(line, header.index("Status"), status)
            return path, "\n".join(lines), row[header.index("Status")]
    raise InputError(f"no row for spec {spec} in {path}")


def set_backlog_status(root: Path, spec: str, status: str) -> str:
    """Replace the Status cell of the spec's BACKLOG row; return the old status."""
    path, text, old = planned_backlog_status(root, spec, status)
    path.write_text(text)
    return old


def cmd_set_status(args: argparse.Namespace) -> tuple[int, Item | None]:
    spec = backlog.check_spec(args.spec)
    if args.status not in BACKLOG_STATUSES:
        raise InputError(f"unknown status {args.status!r}; one of {', '.join(BACKLOG_STATUSES)}")
    old = set_backlog_status(backlog.current_checkout(), spec, args.status)
    backlog.say(f"{spec}: {old} -> {args.status}")
    return 0, {"spec": spec, "old": old, "status": args.status}


# --- report ----------------------------------------------------------------------------------


def read_text(path: Path, what: str, required: bool) -> str:
    try:
        return path.read_text().rstrip()
    except OSError as exc:
        if required:
            raise InputError(f"cannot read {what} {path}: {exc}") from exc
        return ""


def report_text(spec: str, milestone: str, parts: Item) -> str:
    extras = cast(list[Task], parts["extras"])
    gates = cast(list[Item], parts["gates"])
    out = [f"# Spec {spec}, {milestone}: milestone report", "", "## Gate", ""]
    out += [f"- {g['result']} at `{g['sha']}` ({g['time']})" for g in gates] or ["- no gate record"]
    out += ["", parts["gate_text"], "", "## Review findings", ""]
    out += [parts["findings"] or "No findings file.", "", "## Fix-forward tasks", ""]
    out += [f"- {spec}-{t['id']}-{t['slug']}: {t['title']} ({t['lines']} lines)" for t in extras]
    out += [] if extras else ["None."]
    out += ["", "## Lines", "", f"- Estimated: {parts['estimated']}"]
    out += [f"- Actual (landed commits): {parts['actual']}", ""]
    return "\n".join(out)


def cmd_report(args: argparse.Namespace) -> tuple[int, Item | None]:
    spec = backlog.check_spec(args.spec)
    plan = backlog.parse_plan(backlog.find_plan(spec))
    state = backlog.require_state(spec)
    tasks = backlog.run_tasks(plan, state)
    milestone = args.milestone
    if milestone not in backlog.milestone_order(plan, tasks):
        raise InputError(f"unknown milestone {milestone!r}")
    gate_text = read_text(Path(args.gate_report), "gate report", True)
    findings = read_text(Path(args.findings), "findings file", False)
    base = plan_ids(plan)
    extras = [t for t in tasks if t["id"] not in base and t["milestone"] == milestone]
    planned = {m["id"]: int(m["lines"]) for m in plan["milestones"]}
    estimated = planned.get(milestone)
    if estimated is None:  # a milestone only run-time tasks belong to: sum their Lines
        estimated = sum(int(t["lines"]) for t in tasks if t["milestone"] == milestone)
    actual = backlog.milestone_actual(spec, milestone, tasks, backlog.landings(spec, tasks))
    parts: Item = {
        "extras": extras,
        "gates": [g for g in state.get("gates", []) if g.get("milestone") == milestone],
        "gate_text": gate_text,
        "findings": findings,
        "estimated": estimated,
        "actual": actual,
    }
    path = backlog.state_dir(spec) / "reports" / f"{milestone}.md"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(report_text(spec, milestone, parts))
    return 0, {
        "spec": spec,
        "report": str(path),
        "fix_forward": [t["id"] for t in extras],
        "est_lines": estimated,
        "actual_lines": actual,
    }


# --- close -----------------------------------------------------------------------------------


def add_rows(lines: list[str], heading: str, rows: list[str]) -> int:
    """Insert the rows not yet present after the last row of the table under `heading`."""
    stripped = [x.rstrip() for x in lines]
    if heading not in stripped:
        raise InputError(f"plan.md: no '{heading}' section")
    fresh = [r for r in dict.fromkeys(rows) if r.rstrip() not in stripped]
    i = stripped.index(heading) + 1
    while i < len(lines) and not lines[i].startswith("|"):
        i += 1
    while i < len(lines) and lines[i].startswith("|"):
        i += 1
    lines[i:i] = fresh
    return len(fresh)


def decision_rows(spec: str) -> list[str]:
    rows: list[str] = []
    for d in read_jsonl(spec, "decisions.jsonl"):
        reason = str(d.get("reason", "")) + (f" (ADR {d['adr']})" if d.get("adr") else "")
        rows.append(
            table_row(
                [
                    d.get("date", ""),
                    d.get("task", ""),
                    d.get("question", ""),
                    d.get("options", ""),
                    d.get("choice", ""),
                    reason,
                ]
            )
        )
    return rows


def task_graph_row(t: Task) -> str:
    check = backlog.CHECK_CELL
    return table_row(
        [
            t["id"],
            t["slug"],
            t["title"],
            ", ".join(t["blocked_by"]) or backlog.NONE_CELL,
            t["complexity"],
            check if t["ui"] else "",
            check if t["schema"] else "",
            t["lines"],
            t["milestone"],
        ]
    )


def leftover_row(item: Item) -> str:
    check = backlog.CHECK_CELL
    return table_row(
        [
            item.get("what", ""),
            item.get("where", ""),
            item.get("why", ""),
            item.get("lines", ""),
            check if item.get("schema") else "",
            check if item.get("dependency") else "",
        ]
    )


def ensure_leftovers_table(lines: list[str], where: str) -> None:
    """Append an empty `## Leftovers` table at the end when the plan has none; check its header
    when it has one."""
    if LEFTOVERS_HEADING in (x.rstrip() for x in lines):
        backlog.table_after(lines, LEFTOVERS_HEADING, LEFTOVERS_HEADER, where)
        return
    while lines and not lines[-1].strip():
        lines.pop()
    separator = "| " + " | ".join("---" for _ in LEFTOVERS_HEADER) + " |"
    lines += ["", LEFTOVERS_HEADING, "", table_row(list(LEFTOVERS_HEADER)), separator, ""]


def apply_plan_changes(spec: str, plan_path: Path, extras: list[Task], owner: list[Item]) -> Item:
    lines = plan_path.read_text().split("\n")
    known = {m["id"] for m in backlog.parse_plan(plan_path)["milestones"]}
    new = [m for m in dict.fromkeys(t["milestone"] for t in extras) if m not in known]
    milestone_rows = [table_row([m, EXTRA_MILESTONE_GOAL, 0]) for m in new]
    if owner:
        ensure_leftovers_table(lines, str(plan_path))
    return {
        "milestones": add_rows(lines, backlog.MILESTONES_HEADING, milestone_rows),
        "tasks": add_rows(lines, backlog.TASKS_HEADING, [task_graph_row(t) for t in extras]),
        "decisions": add_rows(lines, DECISION_LOG_HEADING, decision_rows(spec)),
        "leftovers": add_rows(lines, LEFTOVERS_HEADING, [leftover_row(x) for x in owner])
        if owner
        else 0,
        "_lines": lines,
    }


def read_tickets(spec: str, extras: list[Task]) -> dict[str, str]:
    """Ticket file name -> text of every run-time task's ticket (all must exist)."""
    tickets: dict[str, str] = {}
    for task in extras:
        name = f"{task['id']}-{task['slug']}.md"
        source = backlog.state_dir(spec) / "tasks" / name
        try:
            tickets[name] = source.read_text()
        except OSError as exc:
            raise InputError(f"missing ticket {source} for run-time task {task['id']}") from exc
    return tickets


def end_of_spec_text(spec: str, tasks: list[Task], state: State, owner: list[Item]
                     ) -> tuple[str, Item]:  # fmt: skip
    by_state: dict[str, list[str]] = {}
    for t in tasks:
        by_state.setdefault(backlog.state_of(state, t["id"]), []).append(backlog.task_name(spec, t))
    roots = backlog.hold_roots(tasks, state)
    held = [f"- {backlog.task_name(spec, t)} (held by {', '.join(sorted(roots[t['id']]))})"
            for t in tasks if t["id"] in roots]  # fmt: skip
    stops = hard_stops(spec)
    decisions = len(read_jsonl(spec, "decisions.jsonl"))
    given_up = [f"- {n} ({s})" for s in ("parked", "abandoned") for n in by_state.get(s, [])]
    out = [f"# Spec {spec}: end of spec", "", "## Landed", ""]
    out += [f"- {n}" for n in by_state.get("landed", [])] or ["None."]
    out += ["", "## Parked or abandoned", ""] + (given_up or ["None."])
    out += ["", "## Held (never started)", ""] + (held or ["None."])
    out += ["", "## Leftovers for the owner", ""]
    out += [f"- {x['what']} ({x['where']}; {x['lines']} lines): {x['why']}" for x in owner]
    out += [] if owner else ["None."]
    out += ["", "## Hard stops", ""]
    out += [f"- {h['stop']}: {h.get('kind', '?')}, {h['status']}" for h in stops] or ["None."]
    out += ["", "## Decisions", "", f"{decisions} recorded; see the Decision log in plan.md.", ""]
    summary: Item = {
        "landed": len(by_state.get("landed", [])),
        "held": len(held),
        "owner_leftovers": len(owner),
        "hard_stops": len(stops),
        "decisions": decisions,
    }
    return "\n".join(out), summary


def close_refusals(tasks: list[Task], state: State) -> list[str]:
    reasons: list[str] = []
    if backlog.current_checkout() == backlog.main_checkout():
        reasons.append("run `close` in the closing task's worktree, not the main checkout")
    open_ids = unsettled(tasks, state)
    if open_ids:
        reasons.append(f"tasks not settled: {', '.join(open_ids)}")
    return reasons


def cmd_close(args: argparse.Namespace) -> tuple[int, Item | None]:
    spec = backlog.check_spec(args.spec)
    plan_path = backlog.find_plan(spec)
    plan = backlog.parse_plan(plan_path)
    state = backlog.require_state(spec)
    tasks = backlog.run_tasks(plan, state)
    reasons = close_refusals(tasks, state)
    if reasons:
        return 1, {"spec": spec, "refused": reasons}
    base = plan_ids(plan)
    extras = [t for t in tasks if t["id"] not in base]
    # Everything is read and checked before the first write.
    tickets = read_tickets(spec, extras)
    owner = owner_leftovers(read_leftovers(spec), state)
    added = apply_plan_changes(spec, plan_path, extras, owner)
    new_plan = "\n".join(added.pop("_lines"))
    backlog_path, backlog_text, _ = planned_backlog_status(backlog.current_checkout(), spec, "done")
    text, summary = end_of_spec_text(spec, tasks, state, owner)
    report = backlog.state_dir(spec) / "reports" / "end-of-spec.md"
    issues = plan_path.parent / "issues"
    issues.mkdir(exist_ok=True)
    for name, ticket in tickets.items():
        (issues / name).write_text(ticket)
    plan_path.write_text(new_plan)
    backlog_path.write_text(backlog_text)
    report.parent.mkdir(parents=True, exist_ok=True)
    report.write_text(text)
    return 0, {
        "spec": spec,
        "added": added,
        "tickets": list(tickets),
        "report": str(report),
        "status": "done",
        **summary,
    }


# --- command line ----------------------------------------------------------------------------


class Parser(argparse.ArgumentParser):
    def error(self, message: str) -> NoReturn:
        self.print_usage(sys.stderr)
        backlog.emit({"error": message})
        sys.exit(2)


def build_parser() -> Parser:
    parser = Parser(prog="backlog_report.py", description=(__doc__ or "").split("\n\n")[0])
    sub = parser.add_subparsers(dest="command", required=True, parser_class=Parser)
    leftover = sub.add_parser("leftover")
    leftover.add_argument("spec")
    for arg in ("--what", "--where", "--why"):
        leftover.add_argument(arg, required=True)
    leftover.add_argument("--lines", type=int, required=True)
    leftover.add_argument("--schema", action="store_true")
    leftover.add_argument("--dependency", action="store_true")
    leftover.add_argument("--task")
    sub.add_parser("leftovers").add_argument("spec")
    mark_built = sub.add_parser("mark-built")
    mark_built.add_argument("spec")
    mark_built.add_argument("numbers")
    mark_built.add_argument("--task", required=True)
    decision = sub.add_parser("decision")
    decision.add_argument("spec")
    for arg in ("--task", "--question", "--options", "--choice", "--reason"):
        decision.add_argument(arg, required=True)
    decision.add_argument("--adr", type=int)
    status = sub.add_parser("status")
    status.add_argument("spec", nargs="?")
    status.add_argument("--json", action="store_true")
    report = sub.add_parser("report")
    report.add_argument("spec")
    for arg in ("--milestone", "--gate-report", "--findings"):
        report.add_argument(arg, required=True)
    sub.add_parser("close").add_argument("spec")
    set_status = sub.add_parser("set-status")
    set_status.add_argument("spec")
    set_status.add_argument("status")
    return parser


COMMANDS = {
    "leftover": cmd_leftover,
    "leftovers": cmd_leftovers,
    "mark-built": cmd_mark_built,
    "decision": cmd_decision,
    "status": cmd_status,
    "report": cmd_report,
    "close": cmd_close,
    "set-status": cmd_set_status,
}


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        code, data = COMMANDS[args.command](args)
    except InputError as exc:
        backlog.say(str(exc))
        backlog.emit({"error": str(exc)})
        return 2
    if data is not None:
        backlog.emit(data)
    return code


if __name__ == "__main__":
    sys.exit(main())
