"""PreToolUse write guard: deny file writes outside the git top level of the hook's cwd.

Input/output contract: see _common.py. Config: guard-config.json (write_guard).

Rules:
  * Write/Edit/MultiEdit/NotebookEdit: realpath(file_path) (symlinks followed, `..` collapsed)
    must be under the git top level of `cwd` or under an extra write root (session scratchpad).
  * Bash: best-effort pattern checks, NOT a parser. Targets of `>`/`>>` redirections and of
    tee/cp/mv/rm/touch/mkdir/sed -i/ln/install/rmdir/truncate must resolve inside the allowed roots.
Known limits (the sandbox from ticket 04 is the real backstop): writes hidden in `bash -c`,
scripts, `python -c`, `dd of=`, `curl -o`, `git` subcommands, command substitution, heredoc
bodies, or variables other than $HOME/$TMPDIR are not seen; unresolved `$VAR`/backtick targets
in matched positions are denied because they cannot be verified.
"""
import os
import re
import shlex
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _common as c  # noqa: E402

REDIRECT = re.compile(r"(?:^|[\s;&|(])(?:\d*|&)>>?\|?\s*([^\s;&|<>()]+)")
SEGMENT_SPLIT = re.compile(r"&&|\|\||[;|&\n]")


def allowed_roots(cfg, cwd):
    roots = [c.git_top_level(cwd)]
    import glob
    for pat in cfg["extra_write_roots"]:
        pat = c.expand(pat)
        for m in glob.glob(pat):
            roots.append(os.path.realpath(m))
        # a not-yet-existing scratchpad still counts: match by prefix pattern below
    return roots


def path_ok(path, cwd, cfg, roots):
    import fnmatch
    raw = path.strip("'\"")
    if raw == "":
        return True
    if "$" in c.expand(raw) or "`" in raw:
        return False
    full = c.resolve(raw, cwd)
    if full in [os.path.realpath(p) for p in cfg["always_allowed_paths"]]:
        return True
    if any(c.under(full, r) for r in roots):
        return True
    for pat in cfg["extra_write_roots"]:
        base = os.path.realpath(os.path.dirname(c.expand(pat))) + "/" + os.path.basename(pat)
        parts = full.split("/")
        depth = base.count("/")
        if fnmatch.fnmatch("/".join(parts[: depth + 1]), base):
            return True
    return False


def bash_targets(command):
    targets = [m.group(1) for m in REDIRECT.finditer(command)]
    cfg_cmds = set(c.load_config()["write_guard"]["bash_write_commands"])
    for seg in SEGMENT_SPLIT.split(command):
        try:
            toks = shlex.split(seg)
        except ValueError:
            toks = seg.split()
        while toks and ("=" in toks[0] and not toks[0].startswith("-")) :
            toks = toks[1:]  # leading VAR=val
        while toks and toks[0] in ("sudo", "command", "env", "xargs", "nohup", "time"):
            toks = toks[1:]
        if not toks:
            continue
        cmd = os.path.basename(toks[0])
        if cmd not in cfg_cmds:
            continue
        args = toks[1:]
        if cmd == "sed" and not any(a == "-i" or a.startswith("-i") or a == "--in-place" or
                                     (a.startswith("-") and not a.startswith("--") and "i" in a[1:])
                                     for a in args):
            continue
        for i, a in enumerate(args):
            if a in ("-t", "--target-directory") and i + 1 < len(args):
                targets.append(args[i + 1])
        pos = [a for a in args if not a.startswith("-")]
        if cmd in ("cp", "ln", "install"):
            pos = pos[-1:]  # only the destination is written
        targets.extend(pos)
    return targets


def check(payload):
    cfg = c.load_config()["write_guard"]
    tool = payload.get("tool_name")
    cwd = payload.get("cwd") or os.getcwd()
    tin = payload.get("tool_input") or {}
    if tool in cfg["tools"]:
        key = next((k for k in cfg["path_keys"] if tin.get(k)), None)
        if key is None:
            return "%s call has no file path; cannot verify it stays inside the worktree" % tool
        target = tin[key]
        roots = allowed_roots(cfg, cwd)
        if not path_ok(target, cwd, cfg, roots):
            return ("%s to %s is outside the worktree (%s). Write only inside your own worktree "
                    "or the session scratchpad." % (tool, c.resolve(target, cwd), roots[0]))
    elif tool == "Bash":
        command = tin.get("command", "")
        roots = allowed_roots(cfg, cwd)
        for t in bash_targets(command):
            if not path_ok(t, cwd, cfg, roots):
                return ("shell write target %r is outside the worktree (%s) or cannot be verified. "
                        "Write only inside your own worktree or the session scratchpad." % (t, roots[0]))
    return None


if __name__ == "__main__":
    c.run_hook("write-guard", check)
