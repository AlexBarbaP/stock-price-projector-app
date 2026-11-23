"""`scripts/check.sh` names the step that failed (spec 00b, W25)."""

import os
import subprocess
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[3]

# Set by `make gate` around its own check.sh run; a nested check.sh must not see them.
GATE_VARS = ("STEP_LOG_DIR", "BACKEND_TEST", "FRONTEND_TEST")


def clean_env(**extra: str) -> dict[str, str]:
    """The test process env minus the gate's variables, plus `extra`."""
    base = {k: v for k, v in os.environ.items() if k not in GATE_VARS}
    return {**base, **extra}


def test_forced_failure_exits_non_zero_and_names_the_step() -> None:
    # CHECK_FAIL_STEP swaps the first step's command for `false`, so no real tool runs.
    result = subprocess.run(  # noqa: S603 (fixed argv, no shell)
        ["bash", str(REPO / "scripts" / "check.sh")],  # noqa: S607
        cwd=REPO,
        env=clean_env(CHECK_FAIL_STEP="lint"),
        capture_output=True,
        text=True,
        check=False,
        timeout=30,
    )
    assert result.returncode != 0
    assert "FAIL [check] step 'lint'" in result.stderr + result.stdout
    assert "[check] typecheck" not in result.stdout  # stopped at the first failure


def test_check_root_sets_the_tree_checked_so_the_queue_can_run_mains_copy(tmp_path: Path) -> None:
    """The merge queue runs main's check.sh from a temp file against a task worktree."""
    copy = tmp_path / "check.sh"
    copy.write_text((REPO / "scripts" / "check.sh").read_text())
    missing = tmp_path / "no-such-worktree"
    result = subprocess.run(  # noqa: S603 (fixed argv, no shell)
        ["bash", str(copy)],  # noqa: S607
        cwd=tmp_path,
        env=clean_env(CHECK_ROOT=str(missing), CHECK_FAIL_STEP="lint"),
        capture_output=True,
        text=True,
        check=False,
        timeout=30,
    )
    assert result.returncode != 0
    assert str(missing) in result.stderr
    assert "[check] lint" not in result.stdout  # no step ran outside the named tree


def test_nested_run_leaves_an_enclosing_gates_step_log_untouched(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Under `make gate` STEP_LOG_DIR is inherited; the nested run must not rewrite steps.tsv."""
    logs = tmp_path / "logs"
    logs.mkdir()
    sentinel = "lint\tpass\t1\n"
    (logs / "steps.tsv").write_text(sentinel)
    monkeypatch.setenv("STEP_LOG_DIR", str(logs))
    monkeypatch.setenv("BACKEND_TEST", "false")
    monkeypatch.setenv("FRONTEND_TEST", "false")
    subprocess.run(  # noqa: S603 (fixed argv, no shell)
        ["bash", str(REPO / "scripts" / "check.sh")],  # noqa: S607
        cwd=REPO,
        env=clean_env(CHECK_FAIL_STEP="lint"),
        capture_output=True,
        text=True,
        check=False,
        timeout=30,
    )
    assert (logs / "steps.tsv").read_text() == sentinel
    assert sorted(p.name for p in logs.iterdir()) == ["steps.tsv"]
