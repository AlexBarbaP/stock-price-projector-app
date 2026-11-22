"""Shared helpers for the Claude Code PreToolUse guards. Stdlib only, Python 3.9+.

Interpreter: hooks run with plain `python3` (system 3.10 here). The code stays
3.9-compatible so the hook command needs no uv, venv or network and starts fast
(W22: hooks are light). Registered by ticket 04 as e.g.
`python3 "$CLAUDE_PROJECT_DIR/.claude/hooks/write_guard.py"`.

Hook I/O contract (https://code.claude.com/docs/en/hooks, PreToolUse):
  stdin JSON fields relied on:
    tool_name                      "Write" | "Edit" | "MultiEdit" | "NotebookEdit" |
                                   "Read" | "Grep" | "Glob" | "Bash" | ...
    tool_input.file_path           Write/Edit/MultiEdit/Read (absolute; ~ expanded by Claude Code)
    tool_input.notebook_path       NotebookEdit (not in the docs excerpt; accepted defensively)
    tool_input.path                Grep/Glob (optional; default is cwd)
    tool_input.pattern / .glob     Grep/Glob patterns (checked for secret names)
    tool_input.command             Bash
    cwd                            working directory of the hook call; git top level is derived from it
    agent_id                       present only when the hook fires inside a subagent (or an
                                   in-process teammate): "Unique identifier for the subagent or
                                   in-process teammate the hook fires in." git_guard.py treats a
                                   non-empty agent_id as "subagent". agent_type is NOT used for
                                   this: the docs say it is also present when the main session runs
                                   with --agent. (Verified against the hooks page, "Common input
                                   fields", 2026-11-22.)
  Fields present but not relied on: session_id, agent_type, permission_mode, tool_use_id.
  Deny output (stdout, exit 0):
    {"hookSpecificOutput": {"hookEventName": "PreToolUse",
      "permissionDecision": "deny", "permissionDecisionReason": "<why>"}}
  Allow: exit 0 with no output. (Exit 2 + stderr also blocks; exit 1 does NOT block,
  so we never use it.) Any exception denies (fail closed).
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
from typing import Any, Callable, Dict, Optional

CONFIG_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "guard-config.json")


def load_config() -> Dict[str, Any]:
    with open(CONFIG_PATH, encoding="utf-8") as fh:
        return json.load(fh)


def expand(path: str) -> str:
    """Expand ~, $HOME, ${HOME}, $TMPDIR, ${TMPDIR}."""
    home = os.path.expanduser("~")
    tmp = os.environ.get("TMPDIR", "/tmp")
    for var, val in (("HOME", home), ("TMPDIR", tmp.rstrip("/"))):
        path = path.replace("${%s}" % var, val).replace("$" + var, val)
    if path == "~" or path.startswith("~/"):
        path = home + path[1:]
    return path


def resolve(path: str, cwd: str) -> str:
    path = expand(path)
    if not os.path.isabs(path):
        path = os.path.join(cwd, path)
    return os.path.realpath(path)


def git_top_level(cwd: str) -> str:
    out = subprocess.run(
        ["git", "rev-parse", "--show-toplevel"],
        cwd=cwd, capture_output=True, text=True, timeout=10,
    )
    if out.returncode != 0 or not out.stdout.strip():
        raise RuntimeError("cannot determine git top level from cwd %r: %s" % (cwd, out.stderr.strip()))
    return os.path.realpath(out.stdout.strip())


def under(path: str, root: str) -> bool:
    return path == root or path.startswith(root.rstrip("/") + "/")


def deny_output(reason: str) -> str:
    return json.dumps({
        "hookSpecificOutput": {
            "hookEventName": "PreToolUse",
            "permissionDecision": "deny",
            "permissionDecisionReason": reason,
        }
    })


def run_hook(name: str, check: Callable[[Dict[str, Any]], Optional[str]]) -> None:
    """Read hook JSON from stdin, call check(payload) -> deny reason or None. Fails closed."""
    try:
        payload = json.load(sys.stdin)
        if not isinstance(payload, dict):
            raise ValueError("hook input is not a JSON object")
        reason = check(payload)
    except BaseException as exc:  # noqa: BLE001 - fail closed on anything
        reason = "%s failed closed: %s: %s" % (name, type(exc).__name__, exc)
    if reason:
        print(deny_output("%s: %s" % (name, reason)))
    sys.exit(0)
