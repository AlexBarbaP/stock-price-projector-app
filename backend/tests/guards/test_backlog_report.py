"""Leftovers, decisions, status and closing: `scripts/backlog_report.py` (spec 00e, ticket 04).

Each test builds a throwaway git repository (the fixture of `test_backlog.py`: BACKLOG, a plan in
the 00e format) and runs the real script with subprocess. Run state is created with the real
`scripts/backlog.py`. Hard stop files are fixtures written here in the format of ticket 03.
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest

from tests.guards.test_backlog import (
    SPEC,
    git,
    log_landing,
    row,
    set_plan,
)
from tests.guards.test_backlog import repo as repo

REPO = Path(__file__).resolve().parents[3]
SCRIPT = REPO / "scripts" / "backlog_report.py"
BACKLOG_SCRIPT = REPO / "scripts" / "backlog.py"


def call(script: Path, cwd: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(  # noqa: S603 (fixed argv, no shell)
        [sys.executable, str(script), *args],
        cwd=cwd,
        capture_output=True,
        text=True,
        check=False,
        timeout=60,
    )


def run(cwd: Path, *args: str) -> tuple[int, dict[str, Any]]:
    result = call(SCRIPT, cwd, *args)
    lines = result.stdout.strip().splitlines()
    assert lines, f"no stdout; stderr: {result.stderr}"
    return result.returncode, json.loads(lines[-1])


def ok(cwd: Path, *args: str) -> dict[str, Any]:
    code, data = run(cwd, *args)
    assert code == 0, data
    return data


def backlog(cwd: Path, *args: str) -> dict[str, Any]:
    result = call(BACKLOG_SCRIPT, cwd, *args)
    assert result.returncode == 0, result.stdout + result.stderr
    return json.loads(result.stdout.strip().splitlines()[-1])


def run_dir(root: Path) -> Path:
    return root / ".backlog" / SPEC


def jsonl(root: Path, name: str) -> list[dict[str, Any]]:
    path = run_dir(root) / name
    return [json.loads(line) for line in path.read_text().splitlines()]


def leftover(root: Path, what: str, lines: int, *flags: str) -> None:
    ok(root, "leftover", SPEC, "--what", what, "--where", "a.py", "--why", "why",
       "--lines", str(lines), *flags)  # fmt: skip


def land_all(root: Path, *tids: str) -> None:
    for tid in tids:
        log_landing(root, tid)
    backlog(root, "sync", SPEC)


def write_hard_stop(root: Path, name: str, body: str) -> None:
    path = run_dir(root) / "hard-stops" / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(body)


# --- leftovers -------------------------------------------------------------------------------


def test_leftover_is_appended_with_all_fields(repo: Path) -> None:
    leftover(repo, "tidy x", 30, "--schema", "--task", "02")
    [item] = jsonl(repo, "leftovers.jsonl")
    assert item["what"] == "tidy x"
    assert item["where"] == "a.py"
    assert item["why"] == "why"
    assert item["lines"] == 30
    assert item["schema"] is True
    assert item["dependency"] is False
    assert item["task"] == "02"
    assert item["time"]


@pytest.mark.parametrize(
    "extra",
    [["--lines", "-1"], ["--lines", "x"], ["--lines", "1", "--task", "2"]],
)
def test_leftover_rejects_bad_input(repo: Path, extra: list[str]) -> None:
    code, data = run(repo, "leftover", SPEC, "--what", "w", "--where", "p", "--why", "y", *extra)
    assert code == 2
    assert "error" in data
    assert not (run_dir(repo) / "leftovers.jsonl").exists()


def test_leftovers_split_into_auto_and_owner(repo: Path) -> None:
    leftover(repo, "small", 200)
    leftover(repo, "big", 201)
    leftover(repo, "schema", 5, "--schema")
    leftover(repo, "dep", 5, "--dependency")
    data = ok(repo, "leftovers", SPEC)
    assert [i["what"] for i in data["auto"]] == ["small"]
    assert [i["what"] for i in data["owner"]] == ["big", "schema", "dep"]


def test_leftovers_without_any_is_empty(repo: Path) -> None:
    data = ok(repo, "leftovers", SPEC)
    assert data["auto"] == []
    assert data["owner"] == []


# --- decisions -------------------------------------------------------------------------------


def test_decision_is_appended(repo: Path) -> None:
    args = ("--task", "02", "--question", "Q?", "--options", "a; b", "--choice", "a",
            "--reason", "because")  # fmt: skip
    ok(repo, "decision", SPEC, *args)
    ok(repo, "decision", SPEC, *args, "--adr", "13")
    first, second = jsonl(repo, "decisions.jsonl")
    assert first["task"] == "02"
    assert first["choice"] == "a"
    assert first["options"] == "a; b"
    assert len(first["date"]) == 10
    assert "adr" not in first
    assert second["adr"] == 13


def test_decision_needs_every_field(repo: Path) -> None:
    code, _ = run(repo, "decision", SPEC, "--task", "02", "--question", "Q?")
    assert code == 2
    code, _ = run(repo, "decision", SPEC, "--task", "02", "--question", "Q?", "--options", "a",
                  "--choice", "a", "--reason", " ")  # fmt: skip
    assert code == 2


# --- set-status ------------------------------------------------------------------------------


def test_set_status_edits_only_the_status_cell_of_the_row(repo: Path) -> None:
    path = repo / "docs" / "BACKLOG.md"
    before = path.read_text().split("\n")
    data = ok(repo, "set-status", SPEC, "building")
    assert data["old"] == "planned"
    after = path.read_text().split("\n")
    changed = [(b, a) for b, a in zip(before, after, strict=False) if b != a]
    assert len(before) == len(after)
    assert changed == [(changed[0][0], changed[0][0].replace("planned", "building"))]
    assert f"[{SPEC} Some spec]" in changed[0][1]


def test_set_status_unknown_status_or_spec_exits_2(repo: Path) -> None:
    path = repo / "docs" / "BACKLOG.md"
    before = path.read_text()
    assert run(repo, "set-status", SPEC, "finished")[0] == 2
    assert run(repo, "set-status", "77", "done")[0] == 2
    assert path.read_text() == before


def test_set_status_works_in_the_current_checkout(repo: Path) -> None:
    worktree = repo / ".worktrees" / f"{SPEC}-00"
    git(repo, "worktree", "add", "-q", "-b", "task/docs", str(worktree), "main")
    ok(worktree, "set-status", SPEC, "approved")
    assert "approved" in (worktree / "docs" / "BACKLOG.md").read_text()
    assert "planned" in (repo / "docs" / "BACKLOG.md").read_text()


# --- status ----------------------------------------------------------------------------------


def test_status_json_reports_progress_in_flight_and_parked(repo: Path) -> None:
    set_plan(repo, [row("01"), row("02", blocked="01"), row("03"), row("04")])
    backlog(repo, "init", SPEC)
    land_all(repo, "01")
    backlog(repo, "mark", SPEC, "02", "implementing", "--slot", "1")
    backlog(repo, "mark", SPEC, "03", "parked", "--slot", "2")
    leftover(repo, "small", 5)
    leftover(repo, "big", 500)
    item = ok(repo, "status", SPEC, "--json")["specs"][0]
    assert item["spec"] == SPEC
    assert item["status"] == "building"
    assert item["progress"] == [{"milestone": "M1", "landed": 1, "total": 4}]
    assert [s["id"] for s in item["in_flight"]] == ["02"]
    assert [s["id"] for s in item["parked"]] == ["03"]
    assert item["leftovers"] == {"total": 2, "auto": 1, "owner": 1, "built": 0}
    assert item["last_gate"] is None
    assert item["hard_stops"] == []


def test_status_reads_open_hard_stops_leniently(repo: Path) -> None:
    backlog(repo, "init", SPEC)
    first = (
        '---\ntask: "02"\nkind: "dependency"\nstatus: "open"\n'
        'file: "backend/pyproject.toml"\nline: 12\ndetail: "adds foo"\n---\nbody\n'
    )
    write_hard_stop(repo, "02-1.md", first)
    write_hard_stop(
        repo, "02-2.md", "---\ntask: 02\nkind: host\nstatus: answered\nanswer: ok\n---\n"
    )
    write_hard_stop(repo, "02-3.md", "---\nkind: agent\nquestion: Which?\nweird line\n---\n")
    write_hard_stop(repo, "02-4.md", "no front matter at all\n")
    stops = ok(repo, "status", SPEC, "--json")["specs"][0]["hard_stops"]
    assert [s["stop"] for s in stops] == ["02-1.md", "02-3.md", "02-4.md"]
    assert stops[0]["kind"] == "dependency"
    assert stops[0]["detail"] == "adds foo"
    assert stops[0]["file"] == "backend/pyproject.toml"
    assert stops[1]["status"] == "open"


def test_status_live_status_is_building_until_every_task_is_terminal(repo: Path) -> None:
    set_plan(repo, [row("01")])
    backlog(repo, "init", SPEC)
    assert ok(repo, "status", SPEC, "--json")["specs"][0]["status"] == "building"
    land_all(repo, "01")
    # All terminal: the committed BACKLOG status (planned) shows again.
    assert ok(repo, "status", SPEC, "--json")["specs"][0]["status"] == "planned"


def test_status_last_gate_and_whether_it_is_the_current_main(repo: Path) -> None:
    set_plan(repo, [row("01")])
    backlog(repo, "init", SPEC)
    head = git(repo, "rev-parse", "HEAD")
    backlog(repo, "gate-result", SPEC, "--milestone", "M1", "--sha", head, "--pass")
    gate = ok(repo, "status", SPEC, "--json")["specs"][0]["last_gate"]
    assert (gate["milestone"], gate["result"], gate["sha"]) == ("M1", "pass", head)
    assert gate["is_main"] is True
    (repo / "x.txt").write_text("x")
    git(repo, "add", "x.txt")
    git(repo, "commit", "-q", "-m", "more")
    assert ok(repo, "status", SPEC, "--json")["specs"][0]["last_gate"]["is_main"] is False


def test_status_human_output_and_all_specs(repo: Path) -> None:
    backlog(repo, "init", SPEC)
    result = call(SCRIPT, repo, "status")
    assert result.returncode == 0
    assert f"Spec {SPEC}: building" in result.stdout
    assert "M1: 0/2 landed" in result.stdout
    assert "last gate: none" in result.stdout
    empty = call(SCRIPT, repo / "docs", "status", "--json")
    assert [s["spec"] for s in json.loads(empty.stdout)["specs"]] == [SPEC]


def test_status_without_state_for_a_named_spec_is_an_input_error(repo: Path) -> None:
    code, data = run(repo, "status", SPEC)
    assert code == 2
    assert "run state" in data["error"]


# --- report ----------------------------------------------------------------------------------


def make_ticket(root: Path, tmp_path: Path) -> Path:
    ticket = tmp_path / "fix.md"
    ticket.write_text("# Fix the gate\n\nDo it.\n")
    return ticket


def test_report_writes_the_milestone_report(repo: Path, tmp_path: Path) -> None:
    backlog(repo, "init", SPEC)
    ticket = make_ticket(repo, tmp_path)
    backlog(repo, "add-task", SPEC, "--slug", "fix-gate", "--title", "Fix the gate",
            "--milestone", "M1", "--lines", "12", "--ticket", str(ticket))  # fmt: skip
    head = git(repo, "rev-parse", "HEAD")
    backlog(repo, "gate-result", SPEC, "--milestone", "M1", "--sha", head, "--pass")
    gate = tmp_path / "gate-report.md"
    gate.write_text("# Gate\n\nProjection timing: 1.2s\n\nCVE: none\n")
    findings = tmp_path / "findings.md"
    findings.write_text("- blocking: a thing\n")
    data = ok(repo, "report", SPEC, "--milestone", "M1", "--gate-report", str(gate),
              "--findings", str(findings))  # fmt: skip
    text = (run_dir(repo) / "reports" / "M1.md").read_text()
    assert data["fix_forward"] == ["03"]
    assert data["est_lines"] == 100
    assert data["actual_lines"] == 0
    assert "Projection timing: 1.2s" in text
    assert "CVE: none" in text
    assert "- blocking: a thing" in text
    assert f"{SPEC}-03-fix-gate" in text
    assert "Estimated: 100" in text
    assert "Actual (landed commits): 0" in text
    assert head in text


def test_report_counts_the_lines_of_landed_commits(repo: Path, tmp_path: Path) -> None:
    backlog(repo, "init", SPEC)
    old = git(repo, "rev-parse", "HEAD")
    (repo / "scripts").mkdir()
    (repo / "scripts" / "a.py").write_text("a\nb\nc\n")
    git(repo, "add", "scripts/a.py")
    git(repo, "commit", "-q", "-m", "work")
    log_landing(repo, "01", old=old, new=git(repo, "rev-parse", "HEAD"))
    backlog(repo, "sync", SPEC)
    gate = tmp_path / "g.md"
    gate.write_text("gate\n")
    data = ok(repo, "report", SPEC, "--milestone", "M1", "--gate-report", str(gate),
              "--findings", str(tmp_path / "none.md"))  # fmt: skip
    assert data["actual_lines"] == 3
    assert "No findings file." in (run_dir(repo) / "reports" / "M1.md").read_text()


def test_report_refuses_a_missing_gate_report_or_unknown_milestone(
    repo: Path, tmp_path: Path
) -> None:
    backlog(repo, "init", SPEC)
    gate = tmp_path / "g.md"
    gate.write_text("gate\n")
    findings = tmp_path / "f.md"
    findings.write_text("f\n")
    code, _ = run(repo, "report", SPEC, "--milestone", "M1", "--gate-report",
                  str(tmp_path / "missing.md"), "--findings", str(findings))  # fmt: skip
    assert code == 2
    code, _ = run(repo, "report", SPEC, "--milestone", "M9", "--gate-report", str(gate),
                  "--findings", str(findings))  # fmt: skip
    assert code == 2
    assert not (run_dir(repo) / "reports").exists()


# --- close -----------------------------------------------------------------------------------


@pytest.fixture
def closing(repo: Path, tmp_path: Path) -> Path:
    """A settled run with one run-time task in a new milestone, and the closing worktree."""
    backlog(repo, "init", SPEC)
    ticket = make_ticket(repo, tmp_path)
    backlog(repo, "add-task", SPEC, "--slug", "tidy-up", "--title", "Tidy up | now",
            "--milestone", "cleanup", "--new-milestone", "--blocked-by", "01", "--lines", "20",
            "--ticket", str(ticket))  # fmt: skip
    log_landing(repo, "03", slug="tidy-up")
    land_all(repo, "01")
    backlog(repo, "mark", SPEC, "02", "abandoned", "--slot", "1")
    ok(repo, "decision", SPEC, "--task", "01", "--question", "Q | x?", "--options", "a, b",
       "--choice", "a", "--reason", "r", "--adr", "9")  # fmt: skip
    leftover(repo, "owner thing", 900)
    leftover(repo, "auto thing", 10)
    ok(repo, "mark-built", SPEC, "2", "--task", "03")  # the cleanup task 03 built it
    write_hard_stop(repo, "02-1.md", "---\ntask: 02\nkind: host\nstatus: answered\n---\n")
    worktree = repo / ".worktrees" / f"{SPEC}-99"
    git(repo, "worktree", "add", "-q", "-b", "task/close", str(worktree), "main")
    return worktree


def test_close_writes_plan_tickets_backlog_and_end_report(closing: Path, repo: Path) -> None:
    data = ok(closing, "close", SPEC)
    assert data["added"] == {"milestones": 1, "tasks": 1, "decisions": 1, "leftovers": 1}
    assert data["tickets"] == ["03-tidy-up.md"]
    plan = (closing / "docs" / "plans" / f"{SPEC}-fixture" / "plan.md").read_text()
    assert "| 03 | tidy-up | Tidy up \\| now | 01 | standard |  |  | 20 | cleanup |" in plan
    assert "| cleanup |" in plan
    log = plan.split("## Decision log")[1]
    assert "| Q \\| x? | a, b | a | r (ADR 9) |" in log
    leftovers = plan.split("## Leftovers")[1]
    assert "| What | Where | Why | Lines | Schema | Dependency |" in leftovers
    assert "| owner thing | a.py | why | 900 |  |  |" in leftovers
    assert "auto thing" not in leftovers
    ticket = closing / "docs" / "plans" / f"{SPEC}-fixture" / "issues" / "03-tidy-up.md"
    assert ticket.read_text() == "# Fix the gate\n\nDo it.\n"
    assert "| done |" in (closing / "docs" / "BACKLOG.md").read_text()
    assert "planned" in (repo / "docs" / "BACKLOG.md").read_text()
    report = (run_dir(repo) / "reports" / "end-of-spec.md").read_text()
    assert f"{SPEC}-01-task-01" in report
    assert f"{SPEC}-02-task-02 (abandoned)" in report
    assert "owner thing" in report
    assert "auto thing" not in report
    assert "02-1.md" in report
    assert "1 recorded" in report
    assert (data["landed"], data["owner_leftovers"], data["hard_stops"]) == (2, 1, 1)


def test_close_twice_adds_nothing_again(closing: Path) -> None:
    ok(closing, "close", SPEC)
    plan_path = closing / "docs" / "plans" / f"{SPEC}-fixture" / "plan.md"
    first = plan_path.read_text()
    backlog_path = closing / "docs" / "BACKLOG.md"
    backlog_text = backlog_path.read_text()
    data = ok(closing, "close", SPEC)
    assert data["added"] == {"milestones": 0, "tasks": 0, "decisions": 0, "leftovers": 0}
    assert plan_path.read_text() == first
    assert backlog_path.read_text() == backlog_text


def test_close_refuses_in_the_main_checkout(closing: Path, repo: Path) -> None:
    code, data = run(repo, "close", SPEC)
    assert code == 1
    assert "worktree" in data["refused"][0]
    assert "planned" in (repo / "docs" / "BACKLOG.md").read_text()


def test_close_refuses_while_a_task_is_not_terminal(repo: Path) -> None:
    backlog(repo, "init", SPEC)
    land_all(repo, "01")
    worktree = repo / ".worktrees" / f"{SPEC}-99"
    git(repo, "worktree", "add", "-q", "-b", "task/close", str(worktree), "main")
    plan = worktree / "docs" / "plans" / f"{SPEC}-fixture" / "plan.md"
    before = plan.read_text()
    code, data = run(worktree, "close", SPEC)
    assert code == 1
    assert "02" in data["refused"][0]
    assert plan.read_text() == before
    assert "planned" in (worktree / "docs" / "BACKLOG.md").read_text()


def test_close_with_a_missing_ticket_changes_nothing(closing: Path, repo: Path) -> None:
    (run_dir(repo) / "tasks" / "03-tidy-up.md").unlink()
    plan = closing / "docs" / "plans" / f"{SPEC}-fixture" / "plan.md"
    before = plan.read_text()
    code, _ = run(closing, "close", SPEC)
    assert code == 2
    assert plan.read_text() == before
    assert "planned" in (closing / "docs" / "BACKLOG.md").read_text()
    assert not (plan.parent / "issues").exists()
    assert not (run_dir(repo) / "reports" / "end-of-spec.md").exists()


def test_after_close_the_other_commands_still_work(closing: Path, repo: Path) -> None:
    before = backlog(repo, "milestone", SPEC, "--milestone", "cleanup")
    ok(closing, "close", SPEC)
    plan = Path("docs") / "plans" / f"{SPEC}-fixture" / "plan.md"
    (repo / plan).write_text((closing / plan).read_text())  # as if the closing task landed
    for spec_args in (("status", SPEC, "--json"), ("status", "--json")):
        item = ok(repo, *spec_args)["specs"][0]
        assert "error" not in item
        assert item["progress"] == [
            {"milestone": "M1", "landed": 1, "total": 2},
            {"milestone": "cleanup", "landed": 1, "total": 1},
        ]
    assert call(BACKLOG_SCRIPT, repo, "sync", SPEC).returncode == 0
    after = backlog(repo, "milestone", SPEC, "--milestone", "cleanup")
    assert [t["id"] for t in after["tasks"]] == [t["id"] for t in before["tasks"]] == ["03"]
    assert after["task_lines"] == before["task_lines"] == 20


def test_multi_spec_status_reports_a_broken_spec_as_an_error_entry(repo: Path) -> None:
    backlog(repo, "init", SPEC)
    other = repo / ".backlog" / "02"
    other.mkdir(parents=True)
    (other / "state.json").write_text('{"spec": "02", "tasks": {}}')
    specs = {s["spec"]: s for s in ok(repo, "status", "--json")["specs"]}
    assert "error" in specs["02"]
    assert "error" not in specs[SPEC]
    assert "Spec 02: error" in call(SCRIPT, repo, "status").stdout
    assert run(repo, "status", "02", "--json")[0] == 2


def test_report_for_a_milestone_of_run_time_tasks_sums_their_lines(
    repo: Path,
    tmp_path: Path,
) -> None:
    backlog(repo, "init", SPEC)
    ticket = make_ticket(repo, tmp_path)
    for slug, lines in (("one", "7"), ("two", "5")):
        backlog(repo, "add-task", SPEC, "--slug", slug, "--title", slug, "--milestone", "cleanup",
                "--new-milestone", "--lines", lines, "--ticket", str(ticket))  # fmt: skip
    gate = tmp_path / "g.md"
    gate.write_text("gate\n")
    data = ok(repo, "report", SPEC, "--milestone", "cleanup", "--gate-report", str(gate),
              "--findings", str(tmp_path / "none.md"))  # fmt: skip
    assert data["est_lines"] == 12
    assert data["fix_forward"] == ["03", "04"]


def test_set_status_keeps_empty_cells_and_spacing(repo: Path) -> None:
    path = repo / "docs" / "BACKLOG.md"
    line = f"|  9 | [{SPEC} Some spec](specs/x.md) |  | planned |  | | — |"
    path.write_text(
        "| Order | Spec | Covers | Status | Readiness | Inputs | Mode |\n"
        "| --- | --- | --- | --- | --- | --- | --- |\n" + line + "\n"
    )
    ok(repo, "set-status", SPEC, "done")
    assert path.read_text().split("\n")[2] == line.replace("planned", "done")


def test_a_non_numeric_lines_in_leftovers_is_an_input_error(repo: Path) -> None:
    leftover(repo, "ok", 5)
    with (run_dir(repo) / "leftovers.jsonl").open("a") as handle:
        handle.write(json.dumps({"what": "bad", "lines": "many"}) + "\n")
    backlog(repo, "init", SPEC)
    for args in (("leftovers", SPEC), ("status", SPEC, "--json")):
        code, data = run(repo, *args)
        assert code == 2
        assert "bad lines" in data["error"]


# --- settled tasks, built leftovers ----------------------------------------------------------


def closing_worktree(repo: Path) -> Path:
    worktree = repo / ".worktrees" / f"{SPEC}-99"
    git(repo, "worktree", "add", "-q", "-b", "task/close", str(worktree), "main")
    return worktree


def test_a_task_held_behind_a_parked_task_settles_the_spec(repo: Path) -> None:
    set_plan(repo, [row("01"), row("02", blocked="01"), row("03", blocked="02"), row("04")])
    git(repo, "commit", "-q", "-am", "plan")  # the closing worktree reads the committed plan
    backlog(repo, "init", SPEC)
    backlog(repo, "mark", SPEC, "01", "parked", "--slot", "1")
    land_all(repo, "04")
    # 02 and 03 can never start: the spec is no longer building and close goes ahead.
    assert ok(repo, "status", SPEC, "--json")["specs"][0]["status"] == "planned"
    data = ok(closing_worktree(repo), "close", SPEC)
    assert data["held"] == 2
    report = (run_dir(repo) / "reports" / "end-of-spec.md").read_text()
    held = report.split("## Held")[1].split("##")[0]
    assert f"- {SPEC}-02-task-02 (held by 01)" in held
    assert f"- {SPEC}-03-task-03 (held by 01)" in held


def test_close_refuses_while_a_hard_stop_holds_tasks(repo: Path) -> None:
    backlog(repo, "init", SPEC)
    backlog(repo, "mark", SPEC, "01", "hard-stop")
    code, data = run(closing_worktree(repo), "close", SPEC)
    assert code == 1
    assert "not settled: 01, 02" in data["refused"][0]
    assert ok(repo, "status", SPEC, "--json")["specs"][0]["status"] == "building"


def test_mark_built_takes_leftovers_out_of_the_lists(repo: Path) -> None:
    backlog(repo, "init", SPEC)
    leftover(repo, "one", 5)
    leftover(repo, "two", 5)
    leftover(repo, "big", 900)
    data = ok(repo, "leftovers", SPEC)
    assert [(i["n"], i["what"]) for i in data["auto"]] == [(1, "one"), (2, "two")]
    marked = ok(repo, "mark-built", SPEC, "1,3", "--task", "02")
    assert marked["marked"] == [1, 3]
    data = ok(repo, "leftovers", SPEC)
    assert [i["what"] for i in data["auto"]] == ["two"]
    assert data["owner"] == []
    assert [(i["what"], i["built"]) for i in data["built"]] == [("one", "02"), ("big", "02")]
    left = ok(repo, "status", SPEC, "--json")["specs"][0]["leftovers"]
    assert left == {"total": 3, "auto": 1, "owner": 0, "built": 2}


@pytest.mark.parametrize(
    ("args", "needle"),
    [(["4", "--task", "01"], "no leftover 4"), (["1", "--task", "42"], "unknown task"),
     (["x", "--task", "01"], "leftover number")],
)  # fmt: skip
def test_mark_built_rejects_bad_input(repo: Path, args: list[str], needle: str) -> None:
    backlog(repo, "init", SPEC)
    leftover(repo, "one", 5)
    before = (run_dir(repo) / "leftovers.jsonl").read_text()
    code, data = run(repo, "mark-built", SPEC, *args)
    assert code == 2
    assert needle in data["error"]
    assert (run_dir(repo) / "leftovers.jsonl").read_text() == before


def test_end_of_spec_lists_every_leftover_not_built_by_a_landed_task(repo: Path) -> None:
    backlog(repo, "init", SPEC)
    land_all(repo, "01")
    backlog(repo, "mark", SPEC, "02", "abandoned")
    leftover(repo, "never built", 10)
    leftover(repo, "built by abandoned", 10)
    leftover(repo, "built", 10)
    ok(repo, "mark-built", SPEC, "2", "--task", "02")
    ok(repo, "mark-built", SPEC, "3", "--task", "01")
    worktree = closing_worktree(repo)
    data = ok(worktree, "close", SPEC)
    assert data["owner_leftovers"] == 2
    report = (run_dir(repo) / "reports" / "end-of-spec.md").read_text()
    assert "never built" in report
    assert "built by abandoned" in report
    assert "- built (" not in report
    plan = (worktree / "docs" / "plans" / f"{SPEC}-fixture" / "plan.md").read_text()
    assert "| never built | a.py | why | 10 |  |  |" in plan
    assert "| built by abandoned |" in plan
    assert "| built |" not in plan


def test_mark_built_keeps_unreadable_lines_and_refuses_another_task(repo: Path) -> None:
    backlog(repo, "init", SPEC)
    leftover(repo, "one", 5)
    path = run_dir(repo) / "leftovers.jsonl"
    with path.open("a") as handle:
        handle.write("not json\n")
    leftover(repo, "two", 5)
    ok(repo, "mark-built", SPEC, "2", "--task", "01")
    lines = path.read_text().splitlines()
    assert lines[1] == "not json"
    assert json.loads(lines[2])["built"] == "01"
    ok(repo, "mark-built", SPEC, "2", "--task", "01")  # same task again: no change
    before = path.read_text()
    code, data = run(repo, "mark-built", SPEC, "1,2", "--task", "02")
    assert code == 2
    assert "already built by 01" in data["error"]
    assert path.read_text() == before
