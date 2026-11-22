"""PreToolUse secret-read guard: deny reads of secrets and credential stores.

Input/output contract: see _common.py. Config: guard-config.json (secret_read_guard).

Rules:
  * Read/Grep/Glob: the path (realpath, symlinks followed) must not be a denied home path,
    a `.env*` file other than the allowed ones, or inside <git top level>/private/.
    Grep/Glob `pattern`/`glob` text is also checked for `.env*` names.
  * Bash: the command text, with ~/$HOME expanded, must not mention a denied path, a `.env*`
    name (except .env.example), `private/`, `security find-*|dump-keychain`, `git credential fill`.
Known limits: text matching, so paths assembled at run time (variables, `cd ~ && cat .ssh/id`,
globs such as ~/.s*h), encoded commands or `grep -r` over a directory that contains
`private/` are not seen. A bare Grep/Glob with no path (cwd default) is allowed. The sandbox
(ticket 04) and the absence of credentials are the real backstop.
"""
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _common as c  # noqa: E402

ENV_RE = re.compile(r"(?:(?<=^)|(?<=[\s/'\"=:(]))\.env(\.[A-Za-z0-9_.*-]+)?(?![A-Za-z0-9_-])")


def env_violation(text, cfg):
    for m in ENV_RE.finditer(text):
        name = ".env" + (m.group(1) or "")
        if name not in cfg["allowed_env_files"]:
            return name
    return None


def home_violation(text, cfg):
    home = os.path.expanduser("~")
    real_home = os.path.realpath(home)
    for d in cfg["denied_home_paths"]:
        for base in {home, real_home}:
            full = base + d[1:]
            if re.search(re.escape(full) + r"(?![A-Za-z0-9_.-])", text):
                return d
    return None


def text_check(text, root, cfg):
    expanded = text.replace("${HOME}", "~").replace("$HOME", "~")
    expanded = re.sub(r"(?<![\w~])~(?=/|\s|$|['\"])", os.path.expanduser("~"), expanded)
    hit = home_violation(expanded, cfg)
    if hit:
        return "access to %s (credential store)" % hit
    hit = env_violation(text, cfg)
    if hit:
        return "access to %s (secrets file; only .env.example is readable)" % hit
    for d in cfg["denied_repo_dirs"]:
        if (root + "/" + d) in expanded or re.search(r"(?<![\w./~-])(?:\./)?%s(?:/|(?=\s|$|['\"]))" % re.escape(d), expanded):
            return "access to %s/ (real exports, never readable by agents)" % d
    return None


def path_check(path, cwd, root, cfg):
    full = c.resolve(path, cwd)
    home = os.path.realpath(os.path.expanduser("~"))
    for d in cfg["denied_home_paths"]:
        denied = os.path.realpath(home + d[1:])
        if c.under(full, denied):
            return "access to %s (credential store)" % d
    base = os.path.basename(full)
    if (base == cfg["denied_env_basename"] or base.startswith(cfg["denied_env_basename"] + ".")) \
            and base not in cfg["allowed_env_files"]:
        return "access to %s (secrets file; only .env.example is readable)" % base
    for d in cfg["denied_repo_dirs"]:
        if c.under(full, os.path.join(root, d)):
            return "access to %s/ (real exports, never readable by agents)" % d
    return None


def check(payload):
    cfg = c.load_config()["secret_read_guard"]
    tool = payload.get("tool_name")
    cwd = payload.get("cwd") or os.getcwd()
    tin = payload.get("tool_input") or {}
    if tool not in cfg["read_tools"] and tool != "Bash":
        return None
    root = c.git_top_level(cwd)
    hit = None
    if tool == "Bash":
        hit = text_check(tin.get("command", ""), root, cfg)
        if not hit:
            for pat in cfg["denied_command_patterns"]:
                if re.search(pat, tin.get("command", "")):
                    hit = "command matches %s (credential/keychain access)" % pat
                    break
    else:
        for k in cfg["path_keys"]:
            if tin.get(k):
                hit = hit or path_check(tin[k], cwd, root, cfg)
        for k in cfg["pattern_keys"]:
            if isinstance(tin.get(k), str):
                hit = hit or env_violation(tin[k], cfg) and "access to .env* files via %s" % k
                hit = hit or text_check(tin[k], root, {**cfg, "denied_repo_dirs": []})
    return ("denied %s. Secrets, credential stores and private/ are off limits to agents." % hit) if hit else None


if __name__ == "__main__":
    c.run_hook("secret-read-guard", check)
