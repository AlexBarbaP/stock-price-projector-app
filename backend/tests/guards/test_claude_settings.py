"""Schema check of the committed .claude/settings.json (spec 00c ticket 04, W21/W22).

Proves the activation contract: one PreToolUse dispatcher (guard.py) is registered for every
guarded tool and fails closed, the permission deny rules are exactly push, secrets and the
protected files, the sandbox is on and strict with only the listed extra paths, and the network
allowlist equals the single source in guard-config.json and the table in ADR 0010.
A last smoke test runs the registered command the way Claude Code would, so a mistyped path
cannot pass.
"""

import json
import os
import re
import subprocess
from pathlib import Path
from typing import Any, cast

import pytest

REPO = Path(__file__).resolve().parents[3]
SETTINGS: dict[str, Any] = json.loads((REPO / ".claude" / "settings.json").read_text())
CONFIG: dict[str, Any] = json.loads((REPO / ".claude" / "hooks" / "guard-config.json").read_text())
ADR_ALLOWLIST = REPO / "docs" / "adr" / "0010-network-allowlist.md"

GUARD = "guard.py"
# One dispatcher process per tool call runs all three guards (W22); each guard skips the tools
# it does not cover.
GUARDED_TOOLS = {"Write", "Edit", "MultiEdit", "NotebookEdit", "Read", "Grep", "Glob", "Bash"}

EXPECTED_DENY = {
    "Bash(git push *)",
    "Edit(/.claude/settings.json)",
    "Edit(/.claude/settings.local.json)",
    "Edit(/.claude/hooks/**)",
    "Edit(/scripts/**)",
    "Edit(/Makefile)",
    "Edit(/.pre-commit-config.yaml)",
    "Edit(/.git/hooks/**)",
    "Edit(/.gitattributes)",
    "Read(.env)",
    "Read(.env.*)",
    "Read(!.env.example)",
    "Read(/private/**)",
    "Read(~/.ssh/**)",
    "Read(~/.aws/**)",
    "Read(~/.config/gh/**)",
    "Read(~/.docker/config.json)",
    "Read(~/.netrc)",
    "Read(~/.git-credentials)",
    "Read(~/.config/git/credentials)",
}

# Writes outside the worktree that the toolchain genuinely needs (ADR 0009), plus the merge-queue
# directory of a main-checkout session. Anything new here widens the sandbox and needs the ADR
# updated first.
EXPECTED_ALLOW_WRITE = {
    "~/.cache/uv",
    "~/.local/share/uv",
    "~/.cache/pre-commit",
    "~/Library/pnpm",
    "~/Library/Caches/pnpm",
    "~/Library/Caches/ms-playwright",
    "./.backlog/queue",
}
EXPECTED_ALLOW_READ = ["./.env.example"]
EXPECTED_UNIX_SOCKETS = {"/var/run/docker.sock", "~/.docker/run/docker.sock"}


def allowlist() -> list[str]:
    groups = cast(dict[str, list[str]], CONFIG["network_allowlist"]["groups"])
    return [host for hosts in groups.values() for host in hosts]


def pre_tool_use_hooks() -> list[tuple[set[str], dict[str, Any]]]:
    out: list[tuple[set[str], dict[str, Any]]] = []
    for entry in cast(list[dict[str, Any]], SETTINGS["hooks"]["PreToolUse"]):
        tools = set(cast(str, entry["matcher"]).split("|"))
        out.extend((tools, hook) for hook in cast(list[dict[str, Any]], entry["hooks"]))
    return out


def test_schema_declared() -> None:
    assert SETTINGS["$schema"] == "https://json.schemastore.org/claude-code-settings.json"


def test_one_dispatcher_hook_for_every_guarded_tool() -> None:
    hooks = pre_tool_use_hooks()
    assert len(hooks) == 1, "one PreToolUse process per tool call (W22)"
    tools, _ = hooks[0]
    assert tools == GUARDED_TOOLS


def test_dispatcher_runs_exec_form_and_fails_closed() -> None:
    _, hook = pre_tool_use_hooks()[0]
    assert hook["type"] == "command"
    assert hook["command"] == "python3"
    assert hook["args"] == ["${CLAUDE_PROJECT_DIR}/.claude/hooks/" + GUARD]
    assert hook["onFailure"] == "block"  # a crash, missing script or timeout blocks the call
    assert hook["timeout"] == 10
    assert (REPO / ".claude" / "hooks" / GUARD).is_file()


def test_hook_tools_cover_the_guard_config() -> None:
    assert set(CONFIG["write_guard"]["tools"]) <= GUARDED_TOOLS
    assert set(CONFIG["secret_read_guard"]["read_tools"]) <= GUARDED_TOOLS


def test_permission_denies_are_exactly_push_secrets_and_protected_files() -> None:
    deny = cast(list[str], SETTINGS["permissions"]["deny"])
    assert len(deny) == len(set(deny))
    assert set(deny) == EXPECTED_DENY


def test_scripts_and_makefile_are_edit_denied() -> None:
    """merge-ff.sh, queue_ticket.py, check.sh and gate.sh are all under /scripts/**."""
    deny = set(cast(list[str], SETTINGS["permissions"]["deny"]))
    assert {"Edit(/scripts/**)", "Edit(/Makefile)"} <= deny
    for script in ("merge-ff.sh", "queue_ticket.py", "check.sh", "gate.sh"):
        assert (REPO / "scripts" / script).is_file()


def test_gitattributes_is_edit_denied() -> None:
    """It union-merges the ADR index, which the merge queue relies on (ADR 0012)."""
    deny = set(cast(list[str], SETTINGS["permissions"]["deny"]))
    assert "Edit(/.gitattributes)" in deny
    assert "merge=union" in (REPO / ".gitattributes").read_text()


def test_env_example_carved_out_after_env_denies() -> None:
    deny = cast(list[str], SETTINGS["permissions"]["deny"])
    # A `!` pattern only carves out of rules listed before it in the same file.
    assert deny.index("Read(!.env.example)") > deny.index("Read(.env.*)")


def test_sandbox_on_and_strict() -> None:
    sandbox = SETTINGS["sandbox"]
    assert sandbox["enabled"] is True
    assert sandbox["failIfUnavailable"] is True
    assert sandbox["allowUnsandboxedCommands"] is False
    assert "excludedCommands" not in sandbox


def test_sandbox_writes_limited_to_toolchain_caches_and_queue() -> None:
    assert set(SETTINGS["sandbox"]["filesystem"]["allowWrite"]) == EXPECTED_ALLOW_WRITE


def test_sandbox_reads_env_example() -> None:
    """The sandbox ignores the Read(!.env.example) carve-out, so it is allowed here (ADR 0009)."""
    assert SETTINGS["sandbox"]["filesystem"]["allowRead"] == EXPECTED_ALLOW_READ


def test_sandbox_sockets_and_local_binding_for_testcontainers() -> None:
    network = SETTINGS["sandbox"]["network"]
    assert set(network["allowUnixSockets"]) == EXPECTED_UNIX_SOCKETS
    assert network["allowLocalBinding"] is True
    assert "allowAllUnixSockets" not in network


def test_network_allowlist_equals_single_source() -> None:
    assert SETTINGS["sandbox"]["network"]["allowedDomains"] == allowlist()


def test_network_allowlist_equals_adr_table() -> None:
    rows = [line for line in ADR_ALLOWLIST.read_text().splitlines() if line.startswith("| ")]
    hosts = [h for row in rows for h in re.findall(r"`([a-z0-9.-]+\.[a-z]+)`", row.split("|")[2])]
    assert hosts == allowlist()


def test_local_overrides_file_is_git_ignored() -> None:
    lines = (REPO / ".gitignore").read_text().splitlines()
    assert ".claude/settings.local.json" in lines


@pytest.mark.parametrize(
    ("tool", "tool_input"),
    [
        ("Bash", {"command": "git push origin main"}),
        ("Write", {"file_path": "/etc/guard-smoke-test", "content": "x"}),
        ("Read", {"file_path": str(REPO / ".env")}),
    ],
)
def test_registered_command_denies(tool: str, tool_input: dict[str, Any]) -> None:
    _, hook = pre_tool_use_hooks()[0]
    argv = [hook["command"], *(a.replace("${CLAUDE_PROJECT_DIR}", str(REPO)) for a in hook["args"])]
    payload = {
        "cwd": str(REPO),
        "hook_event_name": "PreToolUse",
        "tool_name": tool,
        "tool_input": tool_input,
    }
    proc = subprocess.run(  # noqa: S603 (argv from the committed settings file)
        argv,
        input=json.dumps(payload),
        capture_output=True,
        text=True,
        env=dict(os.environ),
        timeout=30,
    )
    assert proc.returncode == 0
    assert json.loads(proc.stdout)["hookSpecificOutput"]["permissionDecision"] == "deny"
