"""PreToolUse write guard: deny file writes outside the worktree of the hook's cwd.

Input/output contract: see _common.py. Config: guard-config.json (write_guard).

Rules:
  * Write/Edit/MultiEdit/NotebookEdit: realpath(file_path) (symlinks followed, `..` collapsed)
    must be under the worktree root (nearest `.git` above cwd) or a scratchpad root.
  * Bash: the shared tokenizer (_common) splits the command; `cd`/`pushd` are tracked, so a
    relative target must be allowed from every directory the command may be in. Targets of
    `>`/`>>` redirections and of tee/cp/mv/rm/touch/mkdir/sed -i|--in-place/ln/install/rmdir/
    truncate (also behind env/timeout/xargs/sudo) must resolve inside the allowed roots.
    $(...) and `...` bodies are checked as commands; heredoc bodies are data.
Known limits (the sandbox is the real backstop): writes hidden in `bash -c`, scripts,
`python -c`, `dd of=`, `curl -o`, `git` subcommands, or variables other than $HOME/$TMPDIR are
not seen; unresolved `$VAR`/substitution targets in matched positions are denied because they
cannot be verified.
"""

from __future__ import annotations

import fnmatch
import os
import sys
from collections.abc import Sequence

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _common as common

COPY_LIKE = ("cp", "ln", "install")  # only the last operand is written
TARGET_DIRECTORY_FLAGS = ("-t", "--target-directory")


class WriteScope:
    """Where a write may land: the worktree, the scratchpad roots and fixed device paths."""

    def __init__(self, call: common.HookCall) -> None:
        self._call = call
        self._config = call.config["write_guard"]

    @property
    def root(self) -> str:
        return self._call.top_level

    def allows(self, target: str, directory: str | None) -> bool:
        """Whether target (relative to directory; None = unknown directory) may be written."""
        raw = target.strip("'\"")
        if raw == "":
            return True
        expanded = common.expand_home(raw)
        if "$" in expanded or "`" in raw or common.SUBSTITUTION in raw:
            return False
        if directory is None and not os.path.isabs(expanded):
            return False
        full = common.resolve(expanded, directory or "/")
        always = [os.path.realpath(p) for p in self._config["always_allowed_paths"]]
        return full in always or common.is_under(full, self.root) or self._in_scratchpad(full)

    def _in_scratchpad(self, full: str) -> bool:
        for pattern in self._config["extra_write_roots"]:
            expanded = common.expand_home(pattern)
            base = os.path.join(
                os.path.realpath(os.path.dirname(expanded)), os.path.basename(expanded)
            )
            depth = base.count("/")
            if fnmatch.fnmatch("/".join(full.split("/")[: depth + 1]), base):
                return True
        return False


def sed_in_place(args: Sequence[str]) -> bool:
    for arg in args:
        if arg.startswith("--in-place"):
            return True
        if arg.startswith("-") and not arg.startswith("--") and "i" in arg[1:]:
            return True
    return False


def command_targets(name: str, args: Sequence[str]) -> list[str]:
    """Paths a write command (from the config list) writes."""
    if name == "sed" and not sed_in_place(args):
        return []
    found = [args[i + 1] for i, a in enumerate(args[:-1]) if a in TARGET_DIRECTORY_FLAGS]
    found += [a.split("=", 1)[1] for a in args if a.startswith("--target-directory=")]
    operands = [a for a in args if not a.startswith("-")]
    if name in COPY_LIKE:
        operands = operands[-1:]
    return found + operands


def is_descriptor(operator: str, target: str) -> bool:
    return "&" in operator and (target.isdigit() or target == "-")


def segment_targets(segment: common.Segment, write_commands: Sequence[str]) -> list[str]:
    found = [
        target
        for operator, target in segment.redirects
        if ">" in operator and not is_descriptor(operator, target)
    ]
    words = common.command_words(segment.words)
    if words and os.path.basename(words[0]) in write_commands:
        found += command_targets(os.path.basename(words[0]), words[1:])
    return found


def bash_violation(call: common.HookCall, scope: WriteScope) -> str | None:
    write_commands = call.config["write_guard"]["bash_write_commands"]
    clean, substitutions = common.split_substitutions(call.command())
    for text in [clean, *substitutions]:
        directories = common.WorkingDirectories(call.cwd)
        for segment in common.segments(text):
            for target in segment_targets(segment, write_commands):
                if not all(scope.allows(target, d) for d in directories.candidates):
                    return (
                        f"shell write target {target!r} is outside the worktree ({scope.root}) "
                        "or cannot be "
                        "verified. Write only inside your own worktree or the session "
                        "scratchpad."
                    )
            directories.track(common.command_words(segment.words))
    return None


def tool_violation(call: common.HookCall, scope: WriteScope) -> str | None:
    path_keys = call.config["write_guard"]["path_keys"]
    key = next((k for k in path_keys if call.tool_input.get(k)), None)
    if key is None:
        return f"{call.tool} call has no file path; cannot verify it stays inside the worktree"
    target = str(call.tool_input[key])
    if scope.allows(target, call.cwd):
        return None
    return (
        f"{call.tool} to {common.resolve(target, call.cwd)} is outside the worktree "
        f"({scope.root}). Write only inside your own worktree or the "
        "session scratchpad."
    )


def check(call: common.HookCall) -> str | None:
    if call.tool in call.config["write_guard"]["tools"]:
        return tool_violation(call, WriteScope(call))
    if call.tool == "Bash":
        return bash_violation(call, WriteScope(call))
    return None


if __name__ == "__main__":
    common.run_guards([("write-guard", check)])
