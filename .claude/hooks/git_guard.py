"""PreToolUse git guard for Bash calls. Input/output contract: see _common.py.
Config (data rules): guard-config.json -> git_guard. Tests: backend/tests/guards/test_git_guard.py.

How the command is read (shared tokenizer in _common.py):
  * Heredoc bodies are data (an unquoted delimiter's $(...) is still checked); every $(...) and
    `...` is checked as its own command; the rest is split into segments on ; && || | & ( ) and
    newlines.
  * In each segment the first word named `git` (any path, after any wrapper such as env,
    command, xargs, timeout, sudo) is a git call. `bash|sh|zsh -c BODY`, `eval ARGS` and
    `env -S STRING` bodies are checked recursively; a shell reading commands from stdin is denied.
  * `git -C DIR`, `cd DIR` and `--git-dir`/GIT_DIR are tracked: "is the current branch main" is
    asked of every directory the command could be in (cd targets accumulate, so prefer
    `git -C <dir>`). A branch switch earlier in the same command counts for later segments.
    An unknown branch counts as main. The branch is only asked for when a rule needs it.
  * Unknown subcommands are resolved through `git config alias.<name>` (shell aliases recurse).
  * Long options match git's unambiguous-prefix rule loosely (`--forc` counts as `--force`).

Rules (deny; each reason names its rule):
  denied-subcommand  push, send-pack, http-push, filter-branch, filter-repo (any form); reflog
                     expire|delete, subtree push, stash clear (config: always_denied_subcommands,
                     denied_subcommand_actions)
  ref-delete         branch -d/-D/--delete, tag -d, update-ref -d
  no-verify          --no-verify anywhere; -n on commit and am
  hook-bypass        -c / --config-env / `git config` writes of alias.*, include*, core.hooksPath,
                     core.fsmonitor, core.sshCommand, protocol.ext.*, rebase.updateRefs (config:
                     denied_config_key_prefixes); -c values, `git config` values, rebase -x,
                     bisect run, submodule foreach and difftool -x bodies are checked as commands;
                     on ANY command, assigning SKIP (pre-commit's skip list), GIT_CONFIG_COUNT,
                     GIT_CONFIG_KEY_*, GIT_CONFIG_VALUE_*, GIT_CONFIG_PARAMETERS, GIT_CONFIG_GLOBAL
                     or GIT_CONFIG_SYSTEM, inline, via env or via export (config:
                     denied_env_vars, denied_env_var_prefixes)
  force              branch -f, checkout -f, switch -f/--discard-changes, worktree -f, tag -f,
                     reset --hard, clean (unless -n), `+src:dst` fetch refspecs into local branches,
                     fetch --update-head-ok/--upload-pack
  main-protected     commit, merge, cherry-pick, revert, am, pull, rebase, reset while on main
                     (abort/quit and pathspec-only reset allowed; config:
                     denied_on_protected_branch);
                     any branch/update-ref/fetch/pull/checkout -B/switch -C/worktree -b/rebase
                     that names main as the ref it writes; update-ref HEAD while on main;
                     rebase with --update-refs (or rebase.updateRefs set) unless --no-update-refs;
                     symbolic-ref writes; branch -m/-M/-c/-C (rename/copy)
  irreversible       gc --prune=now|all, git prune (they make dangling commits unrecoverable)
  worktree-via-make  everyone (orchestrator too): checkout -b/-B/--orphan, switch -c/-C/--orphan,
                     branch <new>, stash branch, worktree add|remove|move. Task worktrees and
                     branches come only from `make task-up` / `make task-down` (spec 00d)
  subagent-branch    subagents only (hook input has agent_id): checkout <branch>/-/--detach,
                     switch (any), update-ref
  merge-ff, worktree-via-make, merge-queue (orchestrator make targets; config: make_targets)
                     `make merge-ff BRANCH=<name> [EXPECT=<40-hex sha>]`, `make task-up
                     TASK=<spec-id>-<NN>-<slug>
                     SLOT=<1..3>`, `make task-down TASK=<spec-id>-<NN>[-<slug>] [FORCE=1]`,
                     `make task-list|task-clean|queue|queue-status` only in exactly that shape
                     (variables in any order, values matching the config patterns), with nothing
                     wrapped around them and no variable assigned or exported earlier in the same
                     command (FORCE, EXPECT, ...); never from a subagent. The scripts the
                     recipes run (scripts/merge-ff.sh, task_stack.py, merge_queue.py) are never
                     executed directly (as the command, through a wrapper, a shell, `source`, a
                     python interpreter, `uv run [python]` or `uvx`, or fed to a python or shell
                     on stdin: `python3 - < f`, `cat f | python3`, `bash < f`); reading them is
                     fine
  gh                 the GitHub CLI, except `gh --version`, `gh version`, `gh help` (W8: agents
                     never write to GitHub; config: gh_allowed_first_args)
  unverifiable       command too deeply nested, update-ref --stdin, shell reading stdin, ext::
                     remote URLs

Orchestrator (no agent_id): may switch to an existing branch (`git switch <branch>`, `git checkout
<branch>`) to inspect it; that creates nothing and cannot move main (commits on main stay
denied). It creates or removes worktrees and task branches only through the make targets above.

Known limits (the sandbox and the absence of GitHub write credentials are the backstop): a
make-only script copied or renamed and then run (`cp scripts/merge_queue.py q.py; python3 q.py`):
only the three basenames are recognised, so the queue itself must not trust its environment
(the gate comes from main's scripts/check.sh, merge-ff checks EXPECT; ADR 0012); git run
from a script file, `python -c`, a Makefile recipe, or a git hook; aliases or config set in an
earlier tool call outside the denied keys take effect later; `git checkout -- <paths>` / `git
restore` discarding uncommitted changes is not blocked; `echo git push` and a quoted word such
as "SKIP=x" are denied (over-approximation); cd inside a subshell is treated as if it persisted;
variables already in the session's environment reach the orchestrator make targets (an agent
cannot set them across tool calls: shell state does not persist).
"""

from __future__ import annotations

import os
import re
import sys
from collections.abc import Sequence
from typing import Any, Callable, NamedTuple, NoReturn, Optional

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _common as common

UNKNOWN = "<unknown>"
DETACHED = "<detached>"
SHELLS = {"bash", "sh", "zsh", "dash", "ksh"}
SOURCING = {"source", "."}
PYTHON = re.compile(r"^python[0-9.]*$")
PYTHON_VALUE_OPTIONS = {"-W", "-X", "-c"}
UV_RUNNERS = {"uv", "uvx"}
# uv run / uvx options that take a value (so the value is not the program it runs).
UV_VALUE_OPTIONS = {
    "--with", "--with-editable", "--with-requirements", "--from", "-p", "--python",
    "--directory", "--project", "--package", "--env-file", "--extra", "--group", "--only-group",
    "--index", "--default-index", "--index-url", "--extra-index-url", "-w", "--cache-dir",
    "--config-file", "--color",
}  # fmt: skip
# Builtins that put variables into the environment of later commands (`set` only with -a).
EXPORTERS = {"export", "declare", "typeset", "readonly", "local"}
MAX_DEPTH = 8
# Builtins with no rule of their own: skip the alias lookup for speed (git ignores aliases
# that shadow builtins anyway).
NO_ALIAS_LOOKUP = {
    "status", "log", "diff", "show", "add", "rm", "mv", "restore", "stash", "blame", "grep",
    "ls-files", "ls-tree", "rev-parse", "rev-list", "describe", "shortlog", "cat-file",
    "merge-base", "show-ref", "for-each-ref", "init", "clone", "remote", "help", "version",
    "apply", "format-patch", "range-diff", "whatchanged", "notes", "bisect", "submodule",
    "worktree", "branch", "checkout", "switch", "reset", "rebase", "update-ref", "symbolic-ref",
    "tag", "fetch", "pull", "gc", "prune", "clean", "config", "commit", "am", "merge",
    "cherry-pick", "revert", "reflog", "subtree", "push", "send-pack", "http-push",
    "filter-branch", "filter-repo", "difftool", "mergetool", "check-ignore", "var",
}  # fmt: skip


class DenyError(Exception):
    pass


def deny(rule: str, message: str) -> NoReturn:
    raise DenyError(f"rule '{rule}': {message}")


Directories = list[Optional[str]]


# --------------------------------------------------------------------------- scan state


class ScanState:
    """What one command scan knows: config, caller, possible directories, branch switches."""

    def __init__(self, call: common.HookCall) -> None:
        self.call = call
        self.config: dict[str, Any] = call.config["git_guard"]
        self.is_subagent = call.is_subagent
        self.protected: set[str] = set(self.config["protected_branches"])
        self.directories = common.WorkingDirectories(call.cwd)
        self.switched_to: dict[str, str] = {}  # dir -> branch after a switch in this command
        self.exports = False  # an earlier segment assigned or exported a variable
        targets: dict[str, Any] = self.config["make_targets"]
        self.make_targets = {k: v for k, v in targets.items() if not k.startswith("_")}
        self.make_only_scripts = {v["script"]: (v["rule"], k) for k, v in self.make_targets.items()}

    def git(self, directory: str, *args: str) -> str | None:
        return self.call.git.output(directory, *args)

    def is_protected(self, ref: str) -> bool:
        name = ref.lstrip("+")
        for prefix in ("refs/heads/", "heads/"):
            if name.startswith(prefix):
                name = name[len(prefix) :]
        return name in self.protected

    def branch(self, directory: str | None) -> str:
        if directory is None:
            return UNKNOWN
        if directory in self.switched_to:
            return self.switched_to[directory]
        name = self.git(directory, "symbolic-ref", "--short", "-q", "HEAD")
        if name is not None:
            return name
        return DETACHED if self.git(directory, "rev-parse", "--git-dir") else UNKNOWN

    def protected_branch(self, directories: Directories) -> str | None:
        """The protected (or unknown) branch any of the directories is on, else None."""
        for directory in directories:
            name = self.branch(directory)
            if name == UNKNOWN or name in self.protected:
                return name
        return None

    def record_switch(self, directories: Directories, target: str | None) -> None:
        name = UNKNOWN if target in ("-", "", None) else str(target)
        if name != UNKNOWN and self.is_protected(name):
            name = sorted(self.protected)[0]
        for directory in directories:
            if directory is not None:
                self.switched_to[directory] = name


# --------------------------------------------------------------------------- option parsing


class Options(NamedTuple):
    flags: set[str]
    positionals: list[str]
    values: dict[str, list[str]]
    after_dashes: list[str]


def _long_option(options: Options, args: Sequence[str], index: int, long_arg: Sequence[str]) -> int:
    name, eq, value = args[index].partition("=")
    options.flags.add(name)
    if eq:
        options.values.setdefault(name, []).append(value)
    elif name in long_arg and index + 1 < len(args):
        options.values.setdefault(name, []).append(args[index + 1])
        return index + 1
    return index


def _short_cluster(options: Options, args: Sequence[str], index: int, short_arg: str) -> int:
    arg = args[index]
    for offset, letter in enumerate(arg[1:]):
        options.flags.add("-" + letter)
        if letter in short_arg:
            value = arg[offset + 2 :]
            if not value and index + 1 < len(args):
                index += 1
                value = args[index]
            options.values.setdefault("-" + letter, []).append(value)
            break
    return index


def parse(args: Sequence[str], short_arg: str = "", long_arg: Sequence[str] = ()) -> Options:
    """Split args into flags, positionals, option values and paths after `--`."""
    options = Options(set(), [], {}, [])
    index = 0
    while index < len(args):
        arg = args[index]
        if arg == "--":
            options.after_dashes.extend(args[index + 1 :])
            break
        if arg.startswith("--") and len(arg) > 2:
            index = _long_option(options, args, index, long_arg)
        elif arg.startswith("-") and len(arg) > 1:
            index = _short_cluster(options, args, index, short_arg)
        else:
            options.positionals.append(arg)
        index += 1
    return options


def has(flags: set[str], *names: str) -> bool:
    """True if any of names is set; long names also match git-style unambiguous prefixes."""
    for name in names:
        if name in flags:
            return True
        if name.startswith("--") and any(
            f.startswith("--") and len(f) > 3 and name.startswith(f) for f in flags
        ):
            return True
    return False


def first(values: dict[str, list[str]], *names: str) -> str | None:
    for name in names:
        if values.get(name):
            return values[name][0]
    return None


# --------------------------------------------------------------------------- scanning


def scan(text: str, state: ScanState, depth: int = 0) -> None:
    if depth > MAX_DEPTH:
        deny("unverifiable", "command nesting is too deep to verify")
    clean, substitutions = common.split_substitutions(text)
    for substitution in substitutions:
        scan(substitution, state, depth + 1)
    segments = common.segments(clean)
    check_scripts_on_stdin(segments, [clean, *substitutions], state)
    for segment in segments:
        scan_segment(segment.words, state, depth)


def check_environment(words: Sequence[str], config: dict[str, Any]) -> None:
    prefixes = tuple(config["denied_env_var_prefixes"])
    for word in words:
        if not common.ASSIGNMENT.match(word):
            continue
        name = word.split("=", 1)[0]
        if name in config["denied_env_vars"] or name.startswith(prefixes):
            deny(
                "hook-bypass",
                f"setting {name} is denied: it skips pre-commit hooks or injects git config; "
                "fix the "
                "hook failure instead",
            )


def python_script(args: Sequence[str]) -> str | None:
    """The script (or `-m` module, as `<name>.py`) a python interpreter is given."""
    index = 0
    while index < len(args):
        arg = args[index]
        if arg == "-m" and index + 1 < len(args):
            return args[index + 1].rsplit(".", 1)[-1] + ".py"
        if arg in PYTHON_VALUE_OPTIONS:
            index += 2
            continue
        if not arg.startswith("-") or arg == "-":
            return os.path.basename(arg)
        index += 1
    return None


def uv_program(runner: str, args: Sequence[str]) -> str | None:
    """The program `uv run ARGS` / `uvx ARGS` runs (its first operand)."""
    if runner == "uv":
        if "run" not in args:
            return None
        args = args[list(args).index("run") + 1 :]
    index = 0
    while index < len(args):
        arg = args[index]
        if arg == "--":
            return args[index + 1] if index + 1 < len(args) else None
        if not arg.startswith("-"):
            return arg
        index += 2 if arg in UV_VALUE_OPTIONS else 1
    return None


def executed_scripts(command: Sequence[str]) -> set[str]:
    """Basenames of the programs a segment may run: the command itself, and the script any shell,
    `source`, python interpreter, `uv run` or `uvx` in it is given (so `uv run python x.py` and
    `uv run x.py` count)."""
    names = {os.path.basename(command[0])}
    for index, word in enumerate(command):
        name = os.path.basename(word)
        if name in SHELLS or name in SOURCING:
            operand = common.first_operand(command[index + 1 :])
            names |= {os.path.basename(operand)} if operand else set()
        elif PYTHON.match(name):
            script = python_script(command[index + 1 :])
            names |= {script} if script else set()
        elif name in UV_RUNNERS:
            program = uv_program(name, command[index + 1 :])
            names |= {os.path.basename(program)} if program else set()
    return names


def python_reads_stdin(args: Sequence[str]) -> bool:
    """True when a python interpreter given ARGS runs code from stdin (no script, -c or -m)."""
    index = 0
    while index < len(args):
        arg = args[index]
        if arg in ("-c", "-m") or (arg.startswith(("-c", "-m")) and not arg.startswith("--")):
            return False
        if arg == "-":
            return True
        if not arg.startswith("-"):
            return False
        index += 2 if arg in PYTHON_VALUE_OPTIONS else 1
    return True


def shell_reads_stdin(args: Sequence[str]) -> bool:
    """True when a shell given ARGS runs commands from stdin (no -c body, no script file)."""
    index = 0
    while index < len(args):
        arg = args[index]
        if arg in ("-o", "+o", "-O", "+O"):
            index += 2
            continue
        if arg.startswith("-") and not arg.startswith("--") and "c" in arg[1:]:
            return False
        if not arg.startswith(("-", "+")):
            return False
        index += 1
    return True


def interpreter_reads_stdin(segment: common.Segment) -> bool:
    """A python interpreter or shell that runs code from stdin, unless stdin is a heredoc (its
    body is data written in the command itself)."""
    if any(operator.startswith("<<") and operator != "<<<" for operator, _ in segment.redirects):
        return False
    command = common.command_words(segment.words)
    if command and os.path.basename(command[0]) in SHELLS:
        return shell_reads_stdin(command[1:])
    return any(
        PYTHON.match(os.path.basename(word)) and python_reads_stdin(command[index + 1 :])
        for index, word in enumerate(command)
    )


def check_scripts_on_stdin(
    segments: Sequence[common.Segment], texts: Sequence[str], state: ScanState
) -> None:
    """A make-only script named anywhere in a command (substitutions included) whose python
    interpreter or shell reads stdin counts as running it: `python3 - < f`, `cat f | python3`,
    `bash < f`, `python3 <<< "$(cat f)"`."""
    mentioned = sorted(name for name in state.make_only_scripts if any(name in t for t in texts))
    if not mentioned:
        return
    for segment in segments:
        if interpreter_reads_stdin(segment):
            rule, target = state.make_only_scripts[mentioned[0]]
            usage = state.make_targets[target]["usage"]
            deny(rule, f"scripts/{mentioned[0]} runs only through make (`{usage}`), never "
                 "directly (not on an interpreter's stdin either)")  # fmt: skip


def check_command(command: Sequence[str], state: ScanState) -> None:
    """Rules on the command a segment runs (not on words that merely mention a name)."""
    for script in sorted(executed_scripts(command)):
        if script in state.make_only_scripts:
            rule, target = state.make_only_scripts[script]
            usage = state.make_targets[target]["usage"]
            deny(rule, f"scripts/{script} runs only through make (`{usage}`), never directly")
    if os.path.basename(command[0]) == "gh":
        allowed = state.config["gh_allowed_first_args"]
        if len(command) > 1 and command[1] not in allowed:
            deny(
                "gh",
                "the GitHub CLI is denied (only `gh --version` and `gh help`): agents never "
                "write to GitHub (W8). Read code with git; the owner runs gh by hand",
            )


def exports_variables(words: Sequence[str], command: Sequence[str]) -> bool:
    """True if later commands in this call may inherit a variable this segment sets."""
    if not command:
        return any(common.ASSIGNMENT.match(w) for w in words)  # bare VAR=x (maybe set -a)
    name = os.path.basename(command[0])
    if name in SOURCING:
        return True  # a sourced file may export anything
    if name == "set":
        return any(a in ("-a", "allexport") for a in command)
    return name in EXPORTERS and len(command) > 1


def scan_segment(words: list[str], state: ScanState, depth: int) -> None:
    check_environment(words, state.config)
    command = common.command_words(words)
    state.exports = state.exports or exports_variables(words, command)
    if not command or state.directories.track(command):
        return
    check_command(command, state)
    for index in range(len(words)):
        if scan_word(words, index, state, depth):
            return


def scan_word(words: list[str], index: int, state: ScanState, depth: int) -> bool:
    """Check the command a word starts, if it is one we inspect; True when handled."""
    name = os.path.basename(words[index])
    rest = words[index + 1 :]
    if name == "git":
        assigned = (w.partition("=") for w in words[:index] if common.ASSIGNMENT.match(w))
        env = {key: value for key, _, value in assigned}
        check_git(rest, state, env, depth)
    elif name in SHELLS:
        check_shell(words[index:], state, depth)
    elif name == "eval":
        scan(" ".join(rest), state, depth + 1)
    elif name == "make":
        check_make(words[index:], words[:index], state)
    elif name == "env":
        return scan_env_split_string(rest, state, depth)
    else:
        return False
    return True


def scan_env_split_string(args: list[str], state: ScanState, depth: int) -> bool:
    for index, arg in enumerate(args):
        if arg in ("-S", "--split-string") and index + 1 < len(args):
            scan(" ".join(args[index + 1 :]), state, depth + 1)
            return True
        if arg.startswith("-S") and len(arg) > 2:
            scan(" ".join([arg[2:], *args[index + 1 :]]), state, depth + 1)
            return True
    return False


def check_shell(words: list[str], state: ScanState, depth: int) -> None:
    index = 1
    while index < len(words):
        arg = words[index]
        if arg in ("-o", "+o", "-O", "+O"):
            index += 2
            continue
        if arg.startswith("-") and not arg.startswith("--") and "c" in arg[1:]:
            if index + 1 >= len(words):
                deny("unverifiable", f"`{words[0]} -c` without a command")
            scan(words[index + 1], state, depth + 1)
            return
        if not arg.startswith(("-", "+")):
            return  # runs a script file: not inspected (known limit; merge-ff.sh checked above)
        if "s" in arg[1:] and not arg.startswith("--"):
            break
        index += 1
    deny(
        "unverifiable",
        "a shell reading commands from stdin cannot be inspected; run the commands directly",
    )


def check_make(words: list[str], prefix: list[str], state: ScanState) -> None:
    """Orchestrator-only targets (merge-ff, task-*, queue*): exact shape, no subagents."""
    named = [target for target in state.make_targets if target in words[1:]]
    if not named:
        return
    target = named[0]
    spec = state.make_targets[target]
    if state.is_subagent:
        deny(spec["rule"], f"only the orchestrator runs `make {target}`; subagents never do")
    if prefix or state.exports or not exact_make_shape(words, target, spec):
        deny(
            spec["rule"],
            f"use exactly `{spec['usage']}`: no other targets, options or variables, and no "
            "variable assigned, exported or wrapped around it in the same command",
        )


def exact_make_shape(words: list[str], target: str, spec: dict[str, Any]) -> bool:
    if os.path.basename(words[0]) != "make" or words[1:2] != [target]:
        return False
    patterns: dict[str, str] = {**spec["optional"], **spec["required"]}
    seen: set[str] = set()
    for word in words[2:]:
        name, eq, value = word.partition("=")
        if not eq or name in seen or name not in patterns:
            return False
        if not re.fullmatch(patterns[name], value):
            return False
        seen.add(name)
    return set(spec["required"]) <= seen


class GlobalOptions(NamedTuple):
    end: int  # index of the subcommand
    chdirs: list[str]
    configs: list[str]
    unknown_repo: bool


def parse_global_options(args: Sequence[str], env: dict[str, str]) -> GlobalOptions:
    chdirs: list[str] = []
    configs: list[str] = []
    unknown = bool(env.get("GIT_DIR") or env.get("GIT_WORK_TREE"))
    index = 0
    while index < len(args) and args[index].startswith("-"):
        arg = args[index]
        if arg in ("-C", "-c", "--git-dir", "--work-tree", "--namespace", "--config-env"):
            value = args[index + 1] if index + 1 < len(args) else ""
            chdirs += [value] if arg == "-C" else []
            configs += [value] if arg in ("-c", "--config-env") else []
            unknown = unknown or arg in ("--git-dir", "--work-tree")
            index += 2
            continue
        if arg.startswith("--config-env="):
            configs.append(arg.split("=", 1)[1])
        unknown = unknown or arg.startswith(("--git-dir=", "--work-tree="))
        index += 1
    return GlobalOptions(index, chdirs, configs, unknown)


def git_directories(state: ScanState, options: GlobalOptions) -> Directories:
    result: Directories = []
    for base in state.directories.candidates:
        directory = None if options.unknown_repo else base
        for path in options.chdirs:
            path = common.expand_home(path)
            if directory is None or "$" in path or common.SUBSTITUTION in path:
                directory = None
            else:
                directory = os.path.realpath(os.path.join(directory, path))
        result.append(directory)
    return result


def check_git(args: list[str], state: ScanState, env: dict[str, str], depth: int) -> None:
    if depth > MAX_DEPTH:
        deny("unverifiable", "alias nesting is too deep to verify")
    options = parse_global_options(args, env)
    for pair in options.configs:
        key, eq, value = pair.partition("=")
        check_config_key(key, state)
        if eq:
            scan(value, state, depth + 1)
    if options.end >= len(args):
        return
    directories = git_directories(state, options)
    subcommand, rest = args[options.end], args[options.end + 1 :]
    check_subcommand(subcommand, rest, state, directories, depth)
    rule = RULES.get(subcommand)
    if rule:
        rule(rest, state, directories, depth)
    elif subcommand not in NO_ALIAS_LOOKUP:
        check_alias(subcommand, args[: options.end], rest, state, directories, depth)


def check_config_key(key: str, state: ScanState) -> None:
    lowered = key.strip().lower()
    for prefix in state.config["denied_config_key_prefixes"]:
        if lowered.startswith(prefix) or lowered == prefix.rstrip("."):
            deny(
                "hook-bypass",
                f"setting git config {key!r} is denied (aliases, includes, hook paths and "
                "command-valued keys can bypass the guards or the pre-commit hook)",
            )


def check_subcommand(
    subcommand: str, rest: list[str], state: ScanState, directories: Directories, depth: int
) -> None:
    """Rules shared by every subcommand: denied forms, --no-verify, moving main."""
    why = state.config["always_denied_subcommands"].get(subcommand)
    if why:
        deny("denied-subcommand", f"`git {subcommand}` is denied in every form: {why}")
    actions = state.config["denied_subcommand_actions"].get(subcommand)
    positionals = parse(rest).positionals
    if actions and positionals and positionals[0] in actions:
        deny(
            "denied-subcommand",
            f"`git {subcommand} {positionals[0]}` is denied (it destroys refs or history)",
        )
    if any(a.startswith("ext::") for a in rest):
        deny("unverifiable", "ext:: remotes run arbitrary commands")
    if has(parse(rest).flags, "--no-verify"):
        deny(
            "no-verify",
            "--no-verify skips the pre-commit hook (gitleaks, lint); fix the hook failure instead",
        )
    if subcommand in state.config["denied_on_protected_branch"]:
        check_protected_branch(subcommand, rest, state, directories)


def check_protected_branch(
    subcommand: str, rest: list[str], state: ScanState, directories: Directories
) -> None:
    if exempt_on_protected(subcommand, rest, state.config):
        return
    branch = state.protected_branch(directories)
    if not branch:
        return
    what = (
        "cannot determine the current branch, so it may be main"
        if branch == UNKNOWN
        else f"the current branch is {branch}"
    )
    deny(
        "main-protected",
        f"`git {subcommand}` is denied: {what}. Only `make merge-ff BRANCH=<name>` moves main; "
        "work on a task "
        "branch",
    )


def check_alias(
    subcommand: str,
    global_options: list[str],
    rest: list[str],
    state: ScanState,
    directories: Directories,
    depth: int,
) -> None:
    for directory in directories:
        alias = (
            state.git(directory, "config", "--get", "alias." + subcommand) if directory else None
        )
        if not alias:
            continue
        if alias.startswith("!"):
            scan(alias[1:], state, depth + 1)
        else:
            check_git([*global_options, *common.tokens(alias), *rest], state, {}, depth + 1)
        return


def exempt_on_protected(subcommand: str, rest: list[str], config: dict[str, Any]) -> bool:
    options = parse(rest)
    if any(has(options.flags, f) for f in config["abort_flags"]):
        return True
    if subcommand != "reset":
        return False
    modes = ("--soft", "--mixed", "--hard", "--merge", "--keep")
    pathspec_only = bool(options.after_dashes) and not any(has(options.flags, m) for m in modes)
    return pathspec_only or has(options.flags, "-p", "--patch")


# --------------------------------------------------------------------------- per-subcommand rules

Rule = Callable[[list[str], ScanState, Directories, int], None]


def subagent_denied(state: ScanState, what: str) -> None:
    if state.is_subagent:
        deny(
            "subagent-branch",
            f"subagents may not {what}; stay on the task branch and worktree the orchestrator "
            "gave you",
        )


def worktree_via_make(what: str) -> NoReturn:
    deny(
        "worktree-via-make",
        f"{what} is denied for every agent: create a task worktree and branch with "
        "`make task-up TASK=<spec-id>-<NN>-<slug> SLOT=<1..3>` and remove it with "
        "`make task-down TASK=<spec-id>-<NN>` (orchestrator only)",
    )


def protected_target(state: ScanState, ref: str | None, what: str) -> None:
    if ref and state.is_protected(ref):
        deny(
            "main-protected",
            f"{what} would write {ref}; only `make merge-ff BRANCH=<name>` moves it",
        )


LISTING = ("-l", "--list", "-a", "--all", "-r", "--remotes", "--contains", "--no-contains",
           "--merged", "--no-merged", "--points-at", "--show-current", "-v", "--verbose",
           "--format", "--sort", "--column", "--no-column", "--color", "--no-color",
           "-i", "--ignore-case", "--abbrev", "--no-abbrev")  # fmt: skip


def rule_branch(rest: list[str], state: ScanState, directories: Directories, depth: int) -> None:
    options = parse(
        rest, short_arg="u", long_arg=("--set-upstream-to", "--sort", "--format", "--points-at")
    )
    flags = options.flags
    if has(flags, "-d", "-D", "--delete"):
        deny("ref-delete", "deleting branches is denied")
    if has(flags, "-f", "--force"):
        deny("force", "`git branch -f` moves a branch by force")
    if has(flags, "-m", "-M", "--move", "-c", "-C", "--copy"):
        deny("main-protected", "renaming or copying branches is denied")
    upstream = ("-u", "--set-upstream-to", "--unset-upstream", "--edit-description")
    if any(f in flags for f in LISTING) or has(flags, *upstream):
        return
    if options.positionals:
        new = options.positionals[0]
        protected_target(state, new, f"`git branch {new}`")
        worktree_via_make(f"`git branch {new}`")


def rule_checkout(rest: list[str], state: ScanState, directories: Directories, depth: int) -> None:
    options = parse(rest, short_arg="bB", long_arg=("--orphan",))
    if has(options.flags, "-f", "--force"):
        deny("force", "`git checkout -f` discards uncommitted changes")
    new = first(options.values, "-b", "-B", "--orphan")
    if new is not None:
        protected_target(state, new, f"`git checkout -b/-B/--orphan {new}`")
        worktree_via_make(f"`git checkout -b/-B/--orphan {new}`")
    restoring = options.after_dashes or has(options.flags, "-p", "--patch")
    if restoring or len(options.positionals) > 1:
        return
    if not options.positionals:
        if has(options.flags, "--detach"):
            subagent_denied(state, "switch branches")
            state.record_switch(directories, None)
        return
    target = options.positionals[0]
    if names_a_path_only(target, state, directories):
        return
    subagent_denied(state, "switch branches")
    state.record_switch(directories, target)


def names_a_path_only(target: str, state: ScanState, directories: Directories) -> bool:
    is_path = any(d and os.path.lexists(os.path.join(d, target)) for d in directories)
    if not is_path:
        return False
    return not any(
        d and state.git(d, "rev-parse", "-q", "--verify", target + "^{commit}") for d in directories
    )


def rule_switch(rest: list[str], state: ScanState, directories: Directories, depth: int) -> None:
    options = parse(rest, short_arg="cC", long_arg=("--create", "--force-create", "--orphan"))
    if has(options.flags, "-f", "--force", "--discard-changes"):
        deny("force", "`git switch --force/--discard-changes` discards uncommitted changes")
    new = first(options.values, "-c", "-C", "--create", "--force-create", "--orphan")
    if new is not None:
        protected_target(state, new, f"`git switch -c/-C/--orphan {new}`")
        worktree_via_make(f"`git switch -c/-C/--orphan {new}`")
    subagent_denied(state, "switch branches")
    state.record_switch(directories, options.positionals[0] if options.positionals else None)


def rule_worktree(rest: list[str], state: ScanState, directories: Directories, depth: int) -> None:
    action = rest[0] if rest else ""
    options = parse(rest[1:], short_arg="bB", long_arg=("--reason",))
    if has(options.flags, "-f", "--force"):
        deny("force", f"`git worktree {action} --force` is denied")
    new = first(options.values, "-b", "-B")
    protected_target(state, new, f"`git worktree add -b/-B {new}`")
    if action in ("add", "remove", "move"):
        worktree_via_make(f"`git worktree {action}`")


def rule_reset(rest: list[str], state: ScanState, directories: Directories, depth: int) -> None:
    if has(parse(rest).flags, "--hard"):
        deny(
            "force",
            "`git reset --hard` discards uncommitted changes; use `git reset --keep` or `--soft`",
        )


def rule_rebase(rest: list[str], state: ScanState, directories: Directories, depth: int) -> None:
    options = parse(
        rest, short_arg="sXx", long_arg=("--onto", "--strategy", "--strategy-option", "--exec")
    )
    for command in options.values.get("-x", []) + options.values.get("--exec", []):
        scan(command, state, depth + 1)
    flags, positionals = options.flags, options.positionals
    if any(has(flags, f) for f in state.config["abort_flags"]):
        return
    rewritten = positionals[0] if has(flags, "--root") and positionals else None
    if len(positionals) > 1:
        rewritten = positionals[1]
    protected_target(state, rewritten, f"`git rebase ... {rewritten}`")
    if has(flags, "--update-refs"):
        deny("main-protected", "`git rebase --update-refs` can move other branches, main included")
    if "--no-update-refs" in flags:
        return
    for directory in directories:
        if (
            directory
            and state.git(directory, "config", "--bool", "--get", "rebase.updateRefs") == "true"
        ):
            deny(
                "main-protected",
                "rebase.updateRefs is on, so this rebase could move main; pass --no-update-refs",
            )


def rule_update_ref(
    rest: list[str], state: ScanState, directories: Directories, depth: int
) -> None:
    options = parse(rest, short_arg="m")
    if has(options.flags, "-d", "--delete"):
        deny("ref-delete", "deleting refs is denied")
    if has(options.flags, "--stdin"):
        deny("unverifiable", "`git update-ref --stdin` cannot be inspected")
    if options.positionals:
        ref = options.positionals[0]
        protected_target(state, ref, f"`git update-ref {ref}`")
        moves_head = ref == "HEAD" and "--no-deref" not in options.flags
        if moves_head and state.protected_branch(directories):
            deny("main-protected", "`git update-ref HEAD` would move main (or an unknown branch)")
    subagent_denied(state, "update refs")


def rule_symbolic_ref(
    rest: list[str], state: ScanState, directories: Directories, depth: int
) -> None:
    options = parse(rest, short_arg="m")
    if has(options.flags, "-d", "--delete") or len(options.positionals) >= 2:
        deny("main-protected", "writing symbolic refs is denied; use `git switch`")


def rule_tag(rest: list[str], state: ScanState, directories: Directories, depth: int) -> None:
    flags = parse(rest, short_arg="mFu").flags
    if has(flags, "-d", "--delete"):
        deny("ref-delete", "deleting tags is denied")
    if has(flags, "-f", "--force"):
        deny("force", "`git tag -f` moves a tag by force")


FETCH_VALUE_OPTIONS = (
    "--depth", "--deepen", "--shallow-since", "--shallow-exclude", "--negotiation-tip",
    "--refmap", "--server-option", "--jobs", "--recurse-submodules-default", "--strategy",
    "--strategy-option", "-X", "-s",
)  # fmt: skip


def rule_fetch(rest: list[str], state: ScanState, directories: Directories, depth: int) -> None:
    options = parse(rest, short_arg="oj", long_arg=FETCH_VALUE_OPTIONS)
    if has(options.flags, "--upload-pack", "--update-head-ok") or "-u" in options.flags:
        deny("force", "--upload-pack/--update-head-ok are denied")
    for spec in options.positionals[1:]:
        source, colon, destination = spec.partition(":")
        if not colon:
            continue
        protected_target(state, destination, f"refspec {spec!r}")
        if source.startswith("+") and destination and not destination.startswith("refs/remotes/"):
            deny("force", f"forced refspec {spec!r} into a local ref is denied")


def rule_gc(rest: list[str], state: ScanState, directories: Directories, depth: int) -> None:
    if any(v in ("now", "all") for v in parse(rest).values.get("--prune", [])):
        deny("irreversible", "`git gc --prune=now|all` makes dangling commits unrecoverable")


def rule_prune(rest: list[str], state: ScanState, directories: Directories, depth: int) -> None:
    if not has(parse(rest).flags, "-n", "--dry-run"):
        deny("irreversible", "`git prune` makes dangling commits unrecoverable")


def rule_clean(rest: list[str], state: ScanState, directories: Directories, depth: int) -> None:
    if not has(parse(rest).flags, "-n", "--dry-run"):
        deny(
            "force",
            "`git clean` deletes untracked files (the owner keeps uncommitted docs); only "
            "`git clean -n` is allowed",
        )


CONFIG_READS = ("--get", "--get-all", "--get-regexp", "--get-urlmatch", "-l", "--list",
                "--get-color", "--get-colorbool", "--show-origin", "--name-only")  # fmt: skip
CONFIG_WRITES = ("--add", "--replace-all", "--unset", "--unset-all", "--rename-section",
                 "--remove-section")  # fmt: skip
CONFIG_SUBCOMMAND_WRITES = ("set", "unset", "rename-section", "remove-section", "edit")


def rule_config(rest: list[str], state: ScanState, directories: Directories, depth: int) -> None:
    options = parse(
        rest,
        short_arg="f",
        long_arg=("--file", "--blob", "--type", "--default", "--comment", "--value"),
    )
    flags, positionals = options.flags, options.positionals
    if positionals and positionals[0] in ("get", "list"):
        return
    if positionals and positionals[0] in CONFIG_SUBCOMMAND_WRITES:
        positionals = positionals[1:]
    writes = any(f in flags for f in CONFIG_WRITES)
    if any(f in flags for f in CONFIG_READS) and not writes:
        return
    if len(positionals) >= 2 or writes:
        for key in positionals:
            check_config_key(key, state)
        if len(positionals) >= 2:
            scan(positionals[-1], state, depth + 1)


def rule_commit(rest: list[str], state: ScanState, directories: Directories, depth: int) -> None:
    if "-n" in parse(rest, short_arg="mFcCtU").flags:
        deny("no-verify", "`git commit -n` is --no-verify; fix the hook failure instead")


def rule_am(rest: list[str], state: ScanState, directories: Directories, depth: int) -> None:
    if "-n" in parse(rest).flags:
        deny("no-verify", "`git am -n` is --no-verify")


def rule_stash(rest: list[str], state: ScanState, directories: Directories, depth: int) -> None:
    if rest[:1] == ["branch"]:
        worktree_via_make("`git stash branch`")


def rule_runs_commands(
    rest: list[str], state: ScanState, directories: Directories, depth: int
) -> None:
    """bisect run CMD, submodule foreach CMD, difftool/mergetool -x/--extcmd CMD."""
    if rest[:1] == ["run"]:
        scan(" ".join(rest[1:]), state, depth + 1)
    elif rest[:1] == ["foreach"]:
        scan(" ".join(a for a in rest[1:] if a != "--recursive"), state, depth + 1)
    values = parse(rest, short_arg="xt", long_arg=("--extcmd",)).values
    for command in values.get("-x", []) + values.get("--extcmd", []):
        scan(command, state, depth + 1)


RULES: dict[str, Rule] = {
    "branch": rule_branch, "checkout": rule_checkout, "switch": rule_switch,
    "worktree": rule_worktree, "reset": rule_reset, "rebase": rule_rebase,
    "update-ref": rule_update_ref, "symbolic-ref": rule_symbolic_ref, "tag": rule_tag,
    "fetch": rule_fetch, "pull": rule_fetch, "gc": rule_gc, "prune": rule_prune,
    "clean": rule_clean, "config": rule_config, "commit": rule_commit, "am": rule_am,
    "stash": rule_stash, "bisect": rule_runs_commands, "submodule": rule_runs_commands,
    "difftool": rule_runs_commands,
}  # fmt: skip


def check(call: common.HookCall) -> str | None:
    if call.tool != "Bash":
        return None
    command = call.command()
    try:
        scan(command, ScanState(call))
    except DenyError as exc:
        return str(exc)
    return None


if __name__ == "__main__":
    common.run_guards([("git-guard", check)])
