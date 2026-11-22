"""PreToolUse secret-read guard: deny reads of secrets and credential stores.

Input/output contract: see _common.py. Config: guard-config.json (secret_read_guard).

Rules:
  * Read/Grep/Glob: the path (realpath, symlinks followed) must not be a denied home path,
    a `.env*` file other than the allowed ones, or inside <worktree root>/private/.
    Grep/Glob `pattern`/`glob` text is also checked for `.env*` names.
  * Bash: the command text, with ~/$HOME expanded, must not mention a denied path, a `.env*`
    name (except .env.example), `private/`, `security find-*|dump-keychain`, `git credential fill`.
Known limits: text matching, so paths assembled at run time (variables, `cd ~ && cat .ssh/id`,
globs such as ~/.s*h), encoded commands or `grep -r` over a directory that contains
`private/` are not seen. A bare Grep/Glob with no path (cwd default) is allowed. The sandbox
and the absence of credentials are the real backstop.
"""

from __future__ import annotations

import os
import re
import sys
from typing import Any

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _common as common

ENV_NAME = re.compile(r"(?:(?<=^)|(?<=[\s/'\"=:(]))\.env(\.[A-Za-z0-9_.*-]+)?(?![A-Za-z0-9_-])")
CREDENTIAL = "access to %s (credential store)"
SECRETS_FILE = "access to %s (secrets file; only .env.example is readable)"
REAL_EXPORTS = "access to %s/ (real exports, never readable by agents)"


def env_violation(text: str, config: dict[str, Any]) -> str | None:
    for match in ENV_NAME.finditer(text):
        name = ".env" + (match.group(1) or "")
        if name not in config["allowed_env_files"]:
            return name
    return None


def home_violation(expanded: str, config: dict[str, Any]) -> str | None:
    home = os.path.expanduser("~")
    for denied in config["denied_home_paths"]:
        for base in {home, os.path.realpath(home)}:
            if re.search(re.escape(base + denied[1:]) + r"(?![A-Za-z0-9_.-])", expanded):
                return denied
    return None


def repo_dir_violation(expanded: str, call: common.HookCall, config: dict[str, Any]) -> str | None:
    for name in config["denied_repo_dirs"]:
        if name not in expanded:
            continue  # cheap pre-check: no need to find the worktree root
        relative = rf"(?<![\w./~-])(?:\./)?{re.escape(name)}(?:/|(?=\s|$|['\"]))"
        if (call.top_level + "/" + name) in expanded or re.search(relative, expanded):
            return REAL_EXPORTS % name
    return None


def text_violation(text: str, call: common.HookCall, config: dict[str, Any]) -> str | None:
    expanded = common.expand_home(text)
    hit = home_violation(expanded, config)
    if hit:
        return CREDENTIAL % hit
    hit = env_violation(text, config)
    if hit:
        return SECRETS_FILE % hit
    return repo_dir_violation(expanded, call, config)


def path_violation(path: str, call: common.HookCall, config: dict[str, Any]) -> str | None:
    full = common.resolve(path, call.cwd)
    home = os.path.realpath(os.path.expanduser("~"))
    for denied in config["denied_home_paths"]:
        if common.is_under(full, os.path.realpath(home + denied[1:])):
            return CREDENTIAL % denied
    base = os.path.basename(full)
    env_base = config["denied_env_basename"]
    is_env = base == env_base or base.startswith(env_base + ".")
    if is_env and base not in config["allowed_env_files"]:
        return SECRETS_FILE % base
    for name in config["denied_repo_dirs"]:
        if common.is_under(full, os.path.join(call.top_level, name)):
            return REAL_EXPORTS % name
    return None


def bash_violation(call: common.HookCall, config: dict[str, Any]) -> str | None:
    command = call.command()
    hit = text_violation(command, call, config)
    if hit:
        return hit
    for pattern in config["denied_command_patterns"]:
        if re.search(pattern, command):
            return f"command matches {pattern} (credential/keychain access)"
    return None


def read_tool_violation(call: common.HookCall, config: dict[str, Any]) -> str | None:
    for key in config["path_keys"]:
        value = call.tool_input.get(key)
        if value:
            hit = path_violation(str(value), call, config)
            if hit:
                return hit
    pattern_config: dict[str, Any] = {**config, "denied_repo_dirs": []}
    for key in config["pattern_keys"]:
        value = call.tool_input.get(key)
        if isinstance(value, str):
            hit = text_violation(value, call, pattern_config)
            if hit:
                return hit
    return None


def check(call: common.HookCall) -> str | None:
    config = call.config["secret_read_guard"]
    if call.tool == "Bash":
        hit = bash_violation(call, config)
    elif call.tool in config["read_tools"]:
        hit = read_tool_violation(call, config)
    else:
        return None
    if not hit:
        return None
    return f"denied {hit}. Secrets, credential stores and private/ are off limits to agents."


if __name__ == "__main__":
    common.run_guards([("secret-read-guard", check)])
