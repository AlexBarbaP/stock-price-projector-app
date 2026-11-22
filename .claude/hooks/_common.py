"""Shared helpers for the Claude Code PreToolUse guards. Stdlib only, Python 3.9+.

Interpreter: hooks run with plain `python3` (the system one), never uv's, so the hook command
needs no venv or network and starts fast (W22). The code stays 3.9-compatible; ruff and pyright
check it as 3.9 (`ruff.toml` here, `executionEnvironments` in backend/pyproject.toml).

Entry point: `guard.py` runs every guard in one process per tool call. Each guard module is
also runnable on its own (`python3 write_guard.py`), which the guard tests use.

Hook I/O contract (https://code.claude.com/docs/en/hooks, PreToolUse):
  stdin JSON fields relied on:
    tool_name                      "Write" | "Edit" | "MultiEdit" | "NotebookEdit" |
                                   "Read" | "Grep" | "Glob" | "Bash" | ...
    tool_input.file_path           Write/Edit/MultiEdit/Read (absolute; ~ expanded by Claude Code)
    tool_input.notebook_path       NotebookEdit (not in the docs excerpt; accepted defensively)
    tool_input.path                Grep/Glob (optional; default is cwd)
    tool_input.pattern / .glob     Grep/Glob patterns (checked for secret names)
    tool_input.command             Bash
    cwd                            working directory of the hook call; the worktree root is the
                                   nearest ancestor holding a `.git` entry (what
                                   `git rev-parse --show-toplevel` answers, without a subprocess)
    agent_id                       present only when the hook fires inside a subagent (or an
                                   in-process teammate). A non-empty agent_id means "subagent".
                                   agent_type is NOT used: it is also present when the main
                                   session runs with --agent. (Hooks page, "Common input fields",
                                   verified 2026-11-22.)
  Fields present but not relied on: session_id, agent_type, permission_mode, tool_use_id.
  Deny output (stdout, exit 0):
    {"hookSpecificOutput": {"hookEventName": "PreToolUse",
      "permissionDecision": "deny", "permissionDecisionReason": "<why>"}}
  Allow: exit 0 with no output. (Exit 2 + stderr also blocks; exit 1 does NOT block, so we never
  use it.) Any exception, including a git query that times out, denies (fail closed).
"""

from __future__ import annotations

import json
import os
import re
import shlex
import subprocess
import sys
from collections.abc import Sequence
from typing import Any, Callable, NamedTuple, Optional, cast

HOOK_DIR = os.path.dirname(os.path.abspath(__file__))
CONFIG_PATH = os.path.join(HOOK_DIR, "guard-config.json")
# Each git query must finish well inside the 10 s hook timeout; a slow git denies.
GIT_TIMEOUT_SECONDS = 2

JsonObject = dict[str, Any]


class GuardError(Exception):
    """The guard cannot decide safely; the call is denied (fail closed)."""


def load_config() -> JsonObject:
    with open(CONFIG_PATH, encoding="utf-8") as handle:
        config = json.load(handle)
    if not isinstance(config, dict):
        raise GuardError("guard-config.json is not a JSON object")
    return cast(JsonObject, config)


# --------------------------------------------------------------------------- paths

_TILDE = re.compile(r"(?<![^\s'\"=:(])~(?=/|$|[\s'\")])")


def expand_home(text: str) -> str:
    """Expand $HOME, ${HOME}, $TMPDIR, ${TMPDIR} anywhere and a `~` that starts a word."""
    home = os.path.expanduser("~")
    tmp = os.environ.get("TMPDIR", "/tmp").rstrip("/")  # noqa: S108 (expansion, not a write)
    for name, value in (("HOME", home), ("TMPDIR", tmp)):
        text = text.replace(f"${{{name}}}", value).replace("$" + name, value)
    return _TILDE.sub(lambda _match: home, text)


def resolve(path: str, cwd: str) -> str:
    """Absolute, symlink-free form of path (relative to cwd)."""
    path = expand_home(path)
    if not os.path.isabs(path):
        path = os.path.join(cwd, path)
    return os.path.realpath(path)


def is_under(path: str, root: str) -> bool:
    return path == root or path.startswith(root.rstrip("/") + "/")


def find_top_level(cwd: str) -> str:
    """The worktree root: nearest ancestor of cwd with a `.git` directory or file."""
    directory = os.path.realpath(cwd)
    if not os.path.isdir(directory):
        raise GuardError(f"cwd {cwd!r} is not a directory")
    while True:
        if os.path.lexists(os.path.join(directory, ".git")):
            return directory
        parent = os.path.dirname(directory)
        if parent == directory:
            raise GuardError(f"cannot determine the git top level: {cwd!r} is not in a repository")
        directory = parent


# --------------------------------------------------------------------------- git queries


class GitQueries:
    """Cached `git -C <dir> ...` queries for one hook call. A timeout raises (fail closed)."""

    def __init__(self) -> None:
        self._cache: dict[tuple[str, ...], str | None] = {}

    def output(self, directory: str, *args: str) -> str | None:
        """Stripped stdout, or None when git exits non-zero or prints nothing."""
        key = (directory, *args)
        if key not in self._cache:
            result = subprocess.run(  # noqa: S603 (fixed argv, no shell)
                ["git", "-C", directory, *args],  # noqa: S607 (git from PATH, like the agent's)
                capture_output=True,
                text=True,
                timeout=GIT_TIMEOUT_SECONDS,
                check=False,
            )
            text = result.stdout.strip()
            self._cache[key] = text if result.returncode == 0 and text else None
        return self._cache[key]


# --------------------------------------------------------------------------- the hook call


class HookCall:
    """One PreToolUse call: the payload plus lazily computed, shared facts about it."""

    def __init__(self, payload: JsonObject) -> None:
        self.tool = str(payload.get("tool_name") or "")
        self.cwd = str(payload.get("cwd") or os.getcwd())
        tool_input = payload.get("tool_input")
        self.tool_input: JsonObject = (
            cast(JsonObject, tool_input) if isinstance(tool_input, dict) else {}
        )
        self.is_subagent = bool(payload.get("agent_id"))
        self.git = GitQueries()
        self._config: JsonObject | None = None
        self._top_level: str | None = None

    @property
    def config(self) -> JsonObject:
        if self._config is None:
            self._config = load_config()
        return self._config

    @property
    def top_level(self) -> str:
        if self._top_level is None:
            self._top_level = find_top_level(self.cwd)
        return self._top_level

    def command(self) -> str:
        command = self.tool_input.get("command")
        if not isinstance(command, str):
            raise GuardError("Bash call has no command string")
        return command


Guard = Callable[[HookCall], Optional[str]]


def deny_output(reason: str) -> str:
    return json.dumps(
        {
            "hookSpecificOutput": {
                "hookEventName": "PreToolUse",
                "permissionDecision": "deny",
                "permissionDecisionReason": reason,
            }
        }
    )


def decide(stdin_text: str, guards: Sequence[tuple[str, Guard]]) -> str | None:
    """The first deny reason of the guards, or None. Any exception denies (fail closed)."""
    name = guards[0][0] if len(guards) == 1 else "guard"
    try:
        payload = json.loads(stdin_text)
        if not isinstance(payload, dict):
            raise GuardError("hook input is not a JSON object")
        call = HookCall(cast(JsonObject, payload))
        for name, guard in guards:
            reason = guard(call)
            if reason:
                return f"{name}: {reason}"
    except BaseException as exc:
        return f"{name}: failed closed: {type(exc).__name__}: {exc}"
    return None


def run_guards(guards: Sequence[tuple[str, Guard]]) -> None:
    """Hook main: read stdin, print a deny decision if any guard denies, always exit 0."""
    reason = decide(sys.stdin.read(), guards)
    if reason:
        print(deny_output(reason))
    sys.exit(0)


# --------------------------------------------------------------------------- shell commands
#
# One small tokenizer shared by the write and git guards. It is not a shell parser: it drops
# heredoc bodies (data; an unquoted delimiter's body still yields its $(...)), pulls every $(...)
# and `...` out as its own command text, and splits the rest into segments on ; && || | & ( ) and
# newlines, keeping each segment's redirections apart from its words.

SUBSTITUTION = "__subst__"  # stands in for a $(...) or `...` in the outer command
OPERATOR_CHARS = ";&|()<>\n"
ASSIGNMENT = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*=")
# Words that run the next word as the command (their own options and counts are skipped too).
WRAPPERS = {
    "sudo",
    "command",
    "builtin",
    "exec",
    "env",
    "xargs",
    "nohup",
    "time",
    "timeout",
    "nice",
}
_HEREDOC = re.compile(r"<<(-?)[ \t]*(?:'([^']*)'|\"([^\"]*)\"|\\?([^\s;&|()<>]+))")


class Segment(NamedTuple):
    words: list[str]
    redirects: list[tuple[str, str]]  # (operator, target), e.g. (">>", "log.txt")


class _Heredoc(NamedTuple):
    delimiter: str
    strip_tabs: bool
    quoted: bool


class _Lexer:
    """Removes heredoc bodies and substitutions from command text, collecting the latter."""

    def __init__(self, text: str, start: int = 0, nested: bool = False) -> None:
        self.text = text
        self.pos = start
        self.nested = nested
        self.out: list[str] = []
        self.substitutions: list[str] = []
        self.depth = 0
        self.quote: str | None = None
        self.pending: list[_Heredoc] = []

    def run(self) -> tuple[str, list[str], int]:
        while self.pos < len(self.text):
            if self._step():
                break
        return "".join(self.out), self.substitutions, self.pos

    def _emit(self, chunk: str) -> None:
        self.out.append(chunk)
        self.pos += len(chunk)

    def _step(self) -> bool:
        """Consume input; True when a nested $(...) has just closed."""
        ch = self.text[self.pos]
        if self.quote == "'":
            self.quote = None if ch == "'" else "'"
            self._emit(ch)
        elif ch == "\\" and self.pos + 1 < len(self.text):
            self._emit(self.text[self.pos : self.pos + 2])
        elif self.text.startswith("$(", self.pos):
            self._dollar_paren()
        elif ch == "`":
            self._backtick()
        elif ch == '"':
            self.quote = None if self.quote == '"' else '"'
            self._emit(ch)
        elif self.quote == '"':
            self._emit(ch)
        elif ch == "'":
            self.quote = "'"
            self._emit(ch)
        else:
            return self._unquoted(ch)
        return False

    def _add_substitution(self, inner: str, inner_substitutions: list[str]) -> None:
        self.substitutions.append(inner)
        self.substitutions.extend(inner_substitutions)
        self.out.append(SUBSTITUTION)

    def _dollar_paren(self) -> None:
        inner, inner_substitutions, end = _Lexer(self.text, self.pos + 2, nested=True).run()
        self._add_substitution(inner, inner_substitutions)
        self.pos = end

    def _backtick(self) -> None:
        end = self.text.find("`", self.pos + 1)
        end = len(self.text) if end < 0 else end
        inner, inner_substitutions, _ = _Lexer(self.text[self.pos + 1 : end]).run()
        self._add_substitution(inner, inner_substitutions)
        self.pos = end + 1

    def _unquoted(self, ch: str) -> bool:
        if self.nested and ch == "(":
            self.depth += 1
        elif self.nested and ch == ")":
            if self.depth == 0:
                self.pos += 1
                return True
            self.depth -= 1
        elif ch == "<" and self._heredoc_start():
            return False
        elif ch == "\n" and self.pending:
            self._emit("\n")
            self._heredoc_bodies()
            return False
        self._emit(ch)
        return False

    def _heredoc_start(self) -> bool:
        text, pos = self.text, self.pos
        if not text.startswith("<<", pos) or text.startswith("<<<", pos):
            return False
        if pos > 0 and text[pos - 1] == "<":
            return False
        match = _HEREDOC.match(text, pos)
        if not match:
            return False
        groups = match.groups()
        delimiter = next(g for g in groups[1:] if g is not None)
        quoted = groups[3] is None or "\\" in match.group(0)
        self.pending.append(_Heredoc(delimiter, groups[0] == "-", quoted))
        self._emit(match.group(0))
        return True

    def _heredoc_bodies(self) -> None:
        for heredoc in self.pending:
            body: list[str] = []
            while self.pos < len(self.text):
                end = self.text.find("\n", self.pos)
                end = len(self.text) if end < 0 else end
                line = self.text[self.pos : end]
                self.pos = end + 1
                if (line.lstrip("\t") if heredoc.strip_tabs else line) == heredoc.delimiter:
                    break
                body.append(line)
            if not heredoc.quoted:
                self.substitutions.extend(_Lexer("\n".join(body)).run()[1])
        self.pending = []
        self.pos = min(self.pos, len(self.text))


def split_substitutions(text: str) -> tuple[str, list[str]]:
    """(text without heredoc bodies, with each substitution replaced; every substitution's
    own text, nested ones included, each already cleaned the same way)."""
    clean, substitutions, _ = _Lexer(text).run()
    return clean, substitutions


def tokens(text: str) -> list[str]:
    def split(source: str) -> list[str]:
        lexer = shlex.shlex(source, posix=True, punctuation_chars=OPERATOR_CHARS)
        lexer.whitespace = " \t\r"
        lexer.whitespace_split = True
        lexer.commenters = ""
        return list(lexer)

    try:
        return split(text)
    except ValueError:  # unbalanced quotes: over-approximate by dropping quoting
        return split(text.replace("'", " ").replace('"', " ").replace("\\", " "))


def _is_operator(token: str) -> bool:
    return bool(token) and all(ch in OPERATOR_CHARS for ch in token)


def segments(clean_text: str) -> list[Segment]:
    """Simple commands of already-cleaned text (see split_substitutions)."""
    result: list[Segment] = []
    words: list[str] = []
    redirects: list[tuple[str, str]] = []
    toks = tokens(clean_text)
    index = 0
    while index < len(toks):
        token = toks[index]
        if not _is_operator(token):
            words.append(token)
        elif "<" in token or ">" in token:
            if words and words[-1].isdigit():
                words.pop()  # fd number of a redirection (2>&1)
            redirects.append((token, toks[index + 1] if index + 1 < len(toks) else ""))
            index += 1
        elif words or redirects:
            result.append(Segment(words, redirects))
            words, redirects = [], []
        index += 1
    if words or redirects:
        result.append(Segment(words, redirects))
    return result


def command_words(words: Sequence[str]) -> list[str]:
    """The words from the command name on: leading VAR=val, wrappers (env, timeout 5, xargs -n1,
    sudo, ...) and the wrappers' options and counts are dropped."""
    index = 0
    after_wrapper = False
    while index < len(words):
        word = words[index]
        is_wrapper_arg = after_wrapper and (word.startswith("-") or word[:1].isdigit())
        if ASSIGNMENT.match(word) or is_wrapper_arg:
            index += 1
        elif os.path.basename(word) in WRAPPERS:
            after_wrapper = True
            index += 1
        else:
            break
    return list(words[index:])


def first_operand(args: Sequence[str]) -> str | None:
    """First argument that is not an option (after `--`, the next one)."""
    for index, arg in enumerate(args):
        if arg == "--":
            return args[index + 1] if index + 1 < len(args) else None
        if not arg.startswith("-") or arg == "-":
            return arg
    return None


class WorkingDirectories:
    """Every directory a command may be in after `cd`/`pushd` (None: cannot tell).

    Targets accumulate: after `cd a && x; cd b && y`, both a and b count, because a failed cd
    or a subshell leaves the shell elsewhere. Over-approximates; prefer absolute paths.
    """

    def __init__(self, cwd: str) -> None:
        self.candidates: list[str | None] = [os.path.realpath(cwd)]

    def change(self, argument: str | None) -> None:
        last = self.candidates[-1]
        target = os.path.expanduser("~") if argument is None else expand_home(argument)
        if target == "-" or "$" in target or "`" in target or SUBSTITUTION in target:
            self.candidates.append(None)
        elif os.path.isabs(target):
            self.candidates.append(os.path.realpath(target))
        elif last is None:
            self.candidates.append(None)
        else:
            self.candidates.append(os.path.realpath(os.path.join(last, target)))

    def track(self, words: Sequence[str]) -> bool:
        """Apply a cd/pushd segment; True if it was one."""
        if not words or os.path.basename(words[0]) not in ("cd", "pushd"):
            return False
        self.change(first_operand(words[1:]))
        return True
