"""Task stacks: `make task-up` / `make task-down` (spec 00d, ticket 01), in throwaway git repos.

Each test copies the real Makefile, `scripts/task_stack.py`, `.env.example`, `.gitignore` and
`compose.yaml` into a fresh repository and drives the make targets, checking only effects:
worktrees, branches, env files, the slot registry and (one test) Docker containers and volumes.
"""

import fcntl
import json
import os
import shutil
import subprocess
import time
import uuid
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[3]
COPIED = ("Makefile", "scripts/task_stack.py", ".env.example", ".gitignore", "compose.yaml")
TASK = "00d-01-task-stacks"


def git(cwd: Path, *args: str) -> str:
    result = subprocess.run(  # noqa: S603 (fixed argv, no shell)
        ["git", "-C", str(cwd), *args],  # noqa: S607
        capture_output=True,
        text=True,
        check=True,
        timeout=60,
    )
    return result.stdout.strip()


def make(cwd: Path, target: str, **variables: str) -> subprocess.CompletedProcess[str]:
    args = [f"{name}={value}" for name, value in variables.items()]
    return subprocess.run(  # noqa: S603 (fixed argv, no shell)
        ["make", "--no-print-directory", target, *args],  # noqa: S607
        cwd=cwd,
        capture_output=True,
        text=True,
        check=False,
        timeout=180,
    )


def init_repo(root: Path) -> Path:
    root.mkdir()
    git(root, "init", "-q", "-b", "main")
    git(root, "config", "user.email", "t@example.com")
    git(root, "config", "user.name", "t")
    git(root, "config", "commit.gpgsign", "false")
    for name in COPIED:
        target = root / name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(REPO / name, target)
    git(root, "add", ".")
    git(root, "commit", "-q", "-m", "seed")
    hook = Path(git(root, "rev-parse", "--path-format=absolute", "--git-path", "hooks"))
    hook.mkdir(parents=True, exist_ok=True)
    (hook / "post-commit").write_text("#!/bin/sh\nexit 0\n")
    (hook / "post-commit").chmod(0o755)
    return root


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    return init_repo((tmp_path / "main-repo").resolve())


def env_file(path: Path) -> dict[str, str]:
    values: dict[str, str] = {}
    for line in path.read_text().splitlines():
        if line and not line.startswith("#") and "=" in line:
            key, value = line.split("=", 1)
            values[key] = value
    return values


def slots(repo: Path) -> dict[str, dict[str, str]]:
    path = repo / ".backlog" / "slots.json"
    return json.loads(path.read_text()) if path.exists() else {}


def up(repo: Path, task: str = TASK, slot: str = "1") -> subprocess.CompletedProcess[str]:
    return make(repo, "task-up", TASK=task, SLOT=slot)


# --- task-up ---------------------------------------------------------------------------------


def test_task_up_creates_worktree_on_task_branch_from_main_tip(repo: Path) -> None:
    main_tip = git(repo, "rev-parse", "main")
    git(repo, "switch", "-q", "-c", "elsewhere")
    (repo / "x").write_text("x")
    git(repo, "add", "x")
    git(repo, "commit", "-q", "-m", "not on main")

    result = up(repo)

    assert result.returncode == 0, result.stderr
    wt = repo / ".worktrees" / "00d-01"
    assert wt.is_dir()
    assert git(wt, "rev-parse", "--abbrev-ref", "HEAD") == "task/00d-01-task-stacks"
    assert git(wt, "rev-parse", "HEAD") == main_tip
    assert not (wt / "x").exists()


@pytest.mark.parametrize(
    ("slot", "db", "api", "web"),
    [("1", "5532", "8100", "8180"), ("2", "5632", "8200", "8280"), ("3", "5732", "8300", "8380")],
)
def test_task_up_writes_env_with_project_volume_and_slot_ports(
    repo: Path, slot: str, db: str, api: str, web: str
) -> None:
    assert up(repo, slot=slot).returncode == 0
    env = env_file(repo / ".worktrees" / "00d-01" / ".env")
    assert env["COMPOSE_PROJECT_NAME"] == "stock-projector-00d-01"
    assert env["DB_VOLUME"] == "stock-projector-00d-01-db-data"
    assert (env["DB_PORT"], env["API_PORT"], env["WEB_PORT"]) == (db, api, web)
    assert env["DB_NAME"] == "projector"  # other values come from .env.example unchanged


def test_three_slots_never_clash(repo: Path) -> None:
    for number, task in enumerate(("01-01-a", "01-02-b", "02-01-c"), start=1):
        assert up(repo, task, str(number)).returncode == 0
    envs = [env_file(p / ".env") for p in sorted((repo / ".worktrees").iterdir())]
    for key in ("COMPOSE_PROJECT_NAME", "DB_VOLUME", "DB_PORT", "API_PORT", "WEB_PORT"):
        assert len({env[key] for env in envs}) == 3, key
    ports = [env[k] for env in envs for k in ("DB_PORT", "API_PORT", "WEB_PORT")]
    assert not {"5432", "8000", "8080"} & set(ports)  # slot 0 is the owner's checkout


def test_env_file_is_git_ignored_and_worktree_is_clean(repo: Path) -> None:
    assert up(repo).returncode == 0
    wt = repo / ".worktrees" / "00d-01"
    assert git(wt, "status", "--porcelain") == ""
    assert git(repo, "status", "--porcelain") == ""  # .worktrees/ and .backlog/ are ignored


def test_task_up_starts_no_stack_and_records_the_slot(repo: Path) -> None:
    result = up(repo, slot="2")
    assert result.returncode == 0
    entry = slots(repo)["2"]
    assert entry["task"] == TASK
    assert entry["task_id"] == "00d-01"
    assert entry["worktree"] == str(repo / ".worktrees" / "00d-01")
    assert entry["project"] == "stock-projector-00d-01"
    assert "docker" not in result.stdout + result.stderr


@pytest.mark.parametrize(
    "task",
    [
        "",
        "00d-01",  # slug required for task-up
        "task/00d-01-x",
        "0d-01-x",
        "00d-1-x",
        "00d-01-Upper",
        "00d-01--x;rm -rf",
        "00d-01-x y",
        "../00d-01-x",
    ],
)
def test_task_up_refuses_bad_task_names(repo: Path, task: str) -> None:
    result = up(repo, task=task)
    assert result.returncode != 0
    assert "TASK" in result.stderr
    assert not (repo / ".worktrees").exists()


@pytest.mark.parametrize("slot", ["", "0", "4", "-1", "1x", "one"])
def test_task_up_refuses_slots_outside_1_to_3(repo: Path, slot: str) -> None:
    result = up(repo, slot=slot)
    assert result.returncode != 0
    assert "SLOT" in result.stderr
    assert not (repo / ".worktrees").exists()


def test_task_up_refuses_a_used_slot(repo: Path) -> None:
    assert up(repo, slot="1").returncode == 0
    result = up(repo, task="01-01-other", slot="1")
    assert result.returncode != 0
    assert "slot 1" in result.stderr and "00d-01" in result.stderr
    assert not (repo / ".worktrees" / "01-01").exists()
    assert git(repo, "branch", "--list", "task/01-01-other") == ""


def test_task_up_refuses_a_task_that_already_has_a_stack(repo: Path) -> None:
    assert up(repo, slot="1").returncode == 0
    result = up(repo, task="00d-01-other-slug", slot="2")
    assert result.returncode != 0
    assert "00d-01" in result.stderr
    assert "2" not in slots(repo)


def test_task_up_refuses_an_existing_branch(repo: Path) -> None:
    git(repo, "branch", "task/00d-01-task-stacks")
    result = up(repo)
    assert result.returncode != 0
    assert "branch" in result.stderr
    assert slots(repo) == {}
    assert not (repo / ".worktrees" / "00d-01").exists()


def test_task_up_refuses_an_existing_worktree_directory(repo: Path) -> None:
    (repo / ".worktrees" / "00d-01").mkdir(parents=True)
    result = up(repo)
    assert result.returncode != 0
    assert "exists" in result.stderr
    assert slots(repo) == {}


def test_task_up_refuses_without_installed_hooks(repo: Path) -> None:
    hooks = Path(git(repo, "rev-parse", "--path-format=absolute", "--git-path", "hooks"))
    (hooks / "post-commit").unlink()
    result = up(repo)
    assert result.returncode != 0
    assert "make hooks" in result.stderr
    assert not (repo / ".worktrees").exists()


def test_task_up_works_from_inside_another_worktree(repo: Path) -> None:
    assert up(repo, slot="1").returncode == 0
    result = up(repo / ".worktrees" / "00d-01", task="01-01-b", slot="2")
    assert result.returncode == 0, result.stderr
    assert (repo / ".worktrees" / "01-01").is_dir()
    assert set(slots(repo)) == {"1", "2"}


def test_task_up_waits_for_the_slot_registry_lock(repo: Path) -> None:
    lock = repo / ".backlog" / "slots.lock"
    lock.parent.mkdir(parents=True)
    with lock.open("a") as handle:
        fcntl.flock(handle.fileno(), fcntl.LOCK_EX)
        proc = subprocess.Popen(  # noqa: S603 (fixed argv, no shell)
            ["make", "--no-print-directory", "task-up", f"TASK={TASK}", "SLOT=1"],  # noqa: S607
            cwd=repo,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
        )
        time.sleep(1.0)
        assert proc.poll() is None, "ran without taking the slot registry lock"
        assert not (repo / ".worktrees" / "00d-01").exists()
        fcntl.flock(handle.fileno(), fcntl.LOCK_UN)
    assert proc.wait(timeout=60) == 0
    assert "1" in slots(repo)


# --- hooks in the new worktree ---------------------------------------------------------------


@pytest.mark.skipif(shutil.which("pre-commit") is None, reason="pre-commit not on PATH")
def test_commit_in_new_worktree_writes_its_ticket_to_the_main_repo(
    repo: Path, tmp_path: Path
) -> None:
    import yaml

    shutil.copy(REPO / "scripts" / "queue_ticket.py", repo / "scripts" / "queue_ticket.py")
    config = yaml.safe_load((REPO / ".pre-commit-config.yaml").read_text())
    local = next(r for r in config["repos"] if r["repo"] == "local")
    local["hooks"] = [h for h in local["hooks"] if h["id"] == "queue-ticket"]
    config["repos"] = [local]
    (repo / ".pre-commit-config.yaml").write_text(yaml.safe_dump(config))
    git(repo, "add", ".")
    git(repo, "commit", "-q", "-m", "tooling")
    env = {**os.environ, "PRE_COMMIT_HOME": str(tmp_path / "pc-home")}
    subprocess.run(
        ["pre-commit", "install", "-f", "--config", ".pre-commit-config.yaml"],  # noqa: S607
        cwd=repo,
        env=env,
        check=True,
        capture_output=True,
        timeout=120,
    )
    assert up(repo).returncode == 0
    wt = repo / ".worktrees" / "00d-01"
    (wt / "work").write_text("work")
    git(wt, "add", "work")
    subprocess.run(  # noqa: S603 (fixed argv, no shell)
        ["git", "-C", str(wt), "commit", "-q", "-m", "work"],  # noqa: S607
        env=env,
        check=True,
        capture_output=True,
        timeout=120,
    )
    ticket = json.loads((repo / ".backlog" / "queue" / "00d-01.json").read_text())
    assert ticket["branch"] == "task/00d-01-task-stacks"
    assert ticket["worktree_path"] == str(wt)
    assert ticket["head_sha"] == git(wt, "rev-parse", "HEAD")


# --- task-down, list, clean ------------------------------------------------------------------


def test_task_down_removes_worktree_and_slot_but_keeps_the_branch(repo: Path) -> None:
    assert up(repo).returncode == 0
    result = make(repo, "task-down", TASK=TASK)
    assert result.returncode == 0, result.stderr
    assert not (repo / ".worktrees" / "00d-01").exists()
    assert slots(repo) == {}
    assert "00d-01" not in git(repo, "worktree", "list")
    assert git(repo, "branch", "--list", "task/00d-01-task-stacks") != ""


def test_task_down_accepts_the_bare_task_id(repo: Path) -> None:
    assert up(repo).returncode == 0
    assert make(repo, "task-down", TASK="00d-01").returncode == 0
    assert slots(repo) == {}


def test_slot_is_free_again_after_task_down(repo: Path) -> None:
    assert up(repo, slot="3").returncode == 0
    assert make(repo, "task-down", TASK=TASK).returncode == 0
    assert up(repo, task="01-01-next", slot="3").returncode == 0


def test_task_down_refuses_uncommitted_changes_unless_forced(repo: Path) -> None:
    assert up(repo).returncode == 0
    wt = repo / ".worktrees" / "00d-01"
    (wt / "unsaved").write_text("work in progress")
    refused = make(repo, "task-down", TASK=TASK)
    assert refused.returncode != 0
    assert "uncommitted" in refused.stderr and "FORCE=1" in refused.stderr
    assert wt.is_dir() and "1" in slots(repo)
    assert make(repo, "task-down", TASK=TASK, FORCE="1").returncode == 0
    assert not wt.exists() and slots(repo) == {}


def test_task_down_refuses_a_parked_task_unless_forced(repo: Path) -> None:
    assert up(repo).returncode == 0
    parked = repo / ".backlog" / "parked"
    parked.mkdir(parents=True)
    (parked / "00d-01.json").write_text("{}")
    refused = make(repo, "task-down", TASK=TASK)
    assert refused.returncode != 0
    assert "parked" in refused.stderr and "FORCE=1" in refused.stderr
    assert (repo / ".worktrees" / "00d-01").is_dir()
    assert make(repo, "task-down", TASK=TASK, FORCE="1").returncode == 0
    assert not (repo / ".worktrees" / "00d-01").exists()
    assert not (parked / "00d-01.json").exists()  # forced teardown abandons the parked task


def test_task_up_rewrites_only_the_project_and_volume_names(tmp_path: Path) -> None:
    root = init_repo((tmp_path / "main-repo").resolve())
    example = root / ".env.example"
    example.write_text(example.read_text() + "BACKUP_LABEL=stock-projector-nightly\n")
    git(root, "commit", "-q", "-am", "a value that starts with the project name")

    assert up(root).returncode == 0

    env = env_file(root / ".worktrees" / "00d-01" / ".env")
    assert env["COMPOSE_PROJECT_NAME"] == "stock-projector-00d-01"
    assert env["DB_VOLUME"] == "stock-projector-00d-01-db-data"
    assert env["BACKUP_LABEL"] == "stock-projector-nightly"


def test_task_down_of_an_unknown_task_fails(repo: Path) -> None:
    result = make(repo, "task-down", TASK="09-09-nothing")
    assert result.returncode != 0
    assert "09-09" in result.stderr


def test_task_down_refuses_bad_task_names(repo: Path) -> None:
    result = make(repo, "task-down", TASK="../x")
    assert result.returncode != 0
    assert "TASK" in result.stderr


def test_task_down_frees_the_slot_when_the_worktree_is_already_gone(repo: Path) -> None:
    assert up(repo).returncode == 0
    shutil.rmtree(repo / ".worktrees" / "00d-01")
    result = make(repo, "task-down", TASK=TASK)
    assert result.returncode == 0, result.stderr
    assert slots(repo) == {}
    assert "00d-01" not in git(repo, "worktree", "list")


def test_task_list_shows_slots(repo: Path) -> None:
    assert up(repo, slot="2").returncode == 0
    result = make(repo, "task-list")
    assert result.returncode == 0
    assert "2" in result.stdout and TASK in result.stdout


def test_crashed_entries_survive_and_task_clean_removes_only_stale_ones(repo: Path) -> None:
    assert up(repo, "01-01-a", "1").returncode == 0
    assert up(repo, "01-02-b", "2").returncode == 0
    shutil.rmtree(repo / ".worktrees" / "01-01")  # crash: worktree gone, entry left behind
    refused = up(repo, "01-03-c", "1")
    assert refused.returncode != 0
    assert "task-clean" in refused.stderr
    result = make(repo, "task-clean")
    assert result.returncode == 0, result.stderr
    assert set(slots(repo)) == {"2"}
    assert up(repo, "01-03-c", "1").returncode == 0


# --- running stack teardown (Docker) ---------------------------------------------------------


def _docker_available() -> bool:
    if shutil.which("docker") is None:
        return False
    probe = subprocess.run(
        ["docker", "info", "--format", "{{.ServerVersion}}"],  # noqa: S607
        capture_output=True,
        check=False,
        timeout=30,
    )
    return probe.returncode == 0


TINY_COMPOSE = """\
name: ${COMPOSE_PROJECT_NAME}
services:
  idle:
    image: postgres:18.1
    entrypoint: ["sleep", "600"]
    volumes:
      - data:/data
volumes:
  data:
    name: ${DB_VOLUME}
"""


def docker(*args: str) -> str:
    result = subprocess.run(  # noqa: S603 (fixed argv, no shell)
        ["docker", *args],  # noqa: S607
        capture_output=True,
        text=True,
        check=True,
        timeout=120,
    )
    return result.stdout.strip()


@pytest.mark.skipif(not _docker_available(), reason="Docker is not available")
def test_task_down_removes_a_running_stack_and_its_volume(tmp_path: Path) -> None:
    repo = init_repo((tmp_path / "main-repo").resolve())
    base = f"spp-test-{uuid.uuid4().hex[:8]}"
    example = (repo / ".env.example").read_text()
    example = example.replace(
        "COMPOSE_PROJECT_NAME=stock-projector", f"COMPOSE_PROJECT_NAME={base}"
    )
    example = example.replace("DB_VOLUME=stock-projector-", f"DB_VOLUME={base}-")
    (repo / ".env.example").write_text(example)
    (repo / "compose.yaml").write_text(TINY_COMPOSE)
    git(repo, "commit", "-q", "-am", "tiny stack")
    assert up(repo).returncode == 0
    wt = repo / ".worktrees" / "00d-01"
    project, volume = f"{base}-00d-01", f"{base}-00d-01-db-data"
    try:
        subprocess.run(
            ["docker", "compose", "--env-file", ".env", "up", "-d"],  # noqa: S607
            cwd=wt,
            check=True,
            capture_output=True,
            timeout=300,
        )
        label = f"label=com.docker.compose.project={project}"
        assert docker("ps", "-q", "--filter", label) != ""
        assert docker("volume", "ls", "-q", "--filter", f"name={volume}") != ""

        result = make(repo, "task-down", TASK=TASK)

        assert result.returncode == 0, result.stderr
        assert docker("ps", "-aq", "--filter", label) == ""
        assert volume not in docker("volume", "ls", "-q").splitlines()
        assert not wt.exists() and slots(repo) == {}
    finally:
        subprocess.run(  # noqa: S603 (fixed argv, no shell)
            ["docker", "compose", "-p", project, "down", "-v", "--remove-orphans"],  # noqa: S607
            capture_output=True,
            check=False,
            timeout=120,
        )
        subprocess.run(  # noqa: S603 (fixed argv, no shell)
            ["docker", "volume", "rm", "-f", volume],  # noqa: S607
            capture_output=True,
            check=False,
            timeout=60,
        )
