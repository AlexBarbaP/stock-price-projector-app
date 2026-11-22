"""PreToolUse git guard for Bash calls. Input/output contract: see _common.py.
Config (data rules): guard-config.json -> git_guard. Tests: backend/tests/guards/test_git_guard.py.

How the command is read:
  * A small lexer drops heredoc bodies (data, unless the delimiter is unquoted, in which case
    their $(...) is still checked), pulls out every $(...) and `...` and checks it as its own
    command, then shlex splits the rest into segments on ; && || | & ( ) and newlines.
  * In each segment the first token named `git` (any path, after any wrapper such as env,
    command, xargs, timeout, sudo) is a git call. `bash|sh|zsh -c BODY`, `eval ARGS` and
    `env -S STRING` bodies are checked recursively; a shell reading commands from stdin is denied.
  * `git -C DIR`, `cd DIR` and `--git-dir`/GIT_DIR are tracked: "is the current branch main" is
    asked of every directory the command could be in (cd targets accumulate, so prefer
    `git -C <dir>`). A branch switch earlier in the same command counts for later segments.
    An unknown branch counts as main.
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
                     bisect run, submodule foreach and difftool -x bodies are checked as commands
  force              branch -f, checkout -f, switch -f/--discard-changes, worktree -f, tag -f,
                     reset --hard, clean (unless -n), `+src:dst` fetch refspecs into local branches,
                     fetch --update-head-ok/--upload-pack
  main-protected     commit, merge, cherry-pick, revert, am, pull, rebase, reset while on main
                     (abort/quit and pathspec-only reset allowed; config: denied_on_protected_branch);
                     any branch/update-ref/fetch/pull/checkout -B/switch -C/worktree -b/rebase
                     that names main as the ref it writes; update-ref HEAD while on main;
                     rebase with --update-refs (or rebase.updateRefs set) unless --no-update-refs;
                     symbolic-ref writes; branch -m/-M/-c/-C (rename/copy)
  irreversible       gc --prune=now|all, git prune (they make dangling commits unrecoverable)
  subagent-branch    subagents only (hook input has agent_id): checkout -b/-B/--orphan/<branch>/-,
                     switch (any), branch <new>, stash branch, worktree add|remove|move, update-ref
  merge-ff           `make merge-ff` only in the exact shape `make merge-ff BRANCH=<name>`, and
                     never from a subagent; scripts/merge-ff.sh is not called directly
  unverifiable       command too deeply nested, update-ref --stdin, shell reading stdin, ext::
                     remote URLs

Orchestrator (no agent_id): may create branches and worktrees (checkout -b, switch -c, branch
<new>, worktree add). TODO(00d): narrow this to the 00d worktree/branch scripts once they exist.

Known limits (the sandbox and the absence of GitHub write credentials are the backstop): git run
from a script file, `python -c`, a Makefile recipe, or a git hook; aliases or config set in an
earlier tool call outside the denied keys (e.g. core.pager, core.sshCommand) take effect later;
`git checkout -- <paths>` / `git restore` discarding uncommitted changes is not blocked; `echo git
push` is denied (over-approximation); cd inside a subshell is treated as if it persisted.
"""
import os
import re
import shlex
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _common as c  # noqa: E402

UNKNOWN = "<unknown>"
DETACHED = "<detached>"
SHELLS = {"bash", "sh", "zsh", "dash", "ksh"}
MAX_DEPTH = 8
SUBST = "__subst__"
ASSIGN = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*=")
PUNCT = ";&|()<>\n"
SEPARATOR_CHARS = set(";&|()\n")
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
}


class Deny(Exception):
    pass


def deny(rule, msg):
    raise Deny("rule '%s': %s" % (rule, msg))


# --------------------------------------------------------------------------- lexing


def lex(text, i=0, nested=False):
    """Return (text without heredoc bodies and with substitutions replaced, [substitutions], end)."""
    out, subs, depth, quote, pending = [], [], 0, None, []
    n = len(text)
    while i < n:
        ch = text[i]
        if quote == "'":
            out.append(ch)
            if ch == "'":
                quote = None
            i += 1
            continue
        if ch == "\\" and i + 1 < n:
            out.append(text[i:i + 2])
            i += 2
            continue
        if ch == "$" and text.startswith("$(", i):
            inner, inner_subs, i = lex(text, i + 2, nested=True)
            subs.append(inner)
            subs.extend(inner_subs)
            out.append(SUBST)
            continue
        if ch == "`":
            j = text.find("`", i + 1)
            j = n if j < 0 else j
            inner, inner_subs, _ = lex(text[i + 1:j])
            subs.append(inner)
            subs.extend(inner_subs)
            out.append(SUBST)
            i = j + 1
            continue
        if ch == '"':
            quote = None if quote == '"' else '"'
            out.append(ch)
            i += 1
            continue
        if quote == '"':
            out.append(ch)
            i += 1
            continue
        if ch == "'":
            quote = "'"
            out.append(ch)
            i += 1
            continue
        if nested and ch == "(":
            depth += 1
        elif nested and ch == ")":
            if depth == 0:
                return "".join(out), subs, i + 1
            depth -= 1
        elif ch == "<" and text.startswith("<<", i) and not text.startswith("<<<", i) \
                and (i == 0 or text[i - 1] != "<"):
            m = re.match(r"<<(-?)[ \t]*(?:'([^']*)'|\"([^\"]*)\"|\\?([^\s;&|()<>]+))", text[i:])
            if m:
                delim = m.group(2) if m.group(2) is not None else (
                    m.group(3) if m.group(3) is not None else m.group(4))
                quoted = m.group(4) is None or "\\" in m.group(0)
                pending.append((delim, m.group(1) == "-", quoted))
                out.append(m.group(0))
                i += len(m.group(0))
                continue
        elif ch == "\n" and pending:
            out.append("\n")
            i += 1
            for delim, dash, quoted in pending:
                body = []
                while i < n:
                    j = text.find("\n", i)
                    j = n if j < 0 else j
                    line = text[i:j]
                    i = j + 1
                    if (line.lstrip("\t") if dash else line) == delim:
                        break
                    body.append(line)
                if not quoted:
                    _, body_subs, _ = lex("\n".join(body))
                    subs.extend(body_subs)
            pending = []
            continue
        out.append(ch)
        i += 1
    return "".join(out), subs, i


def tokens(text):
    def split(s):
        lx = shlex.shlex(s, posix=True, punctuation_chars=PUNCT)
        lx.whitespace = " \t\r"
        lx.whitespace_split = True
        lx.commenters = ""
        return list(lx)
    try:
        return split(text)
    except ValueError:  # unbalanced quotes: over-approximate by dropping quoting
        return split(text.replace("'", " ").replace('"', " ").replace("\\", " "))


def segments(text):
    seg, toks, i = [], tokens(text), 0
    while i < len(toks):
        t = toks[i]
        if t and all(ch in PUNCT for ch in t):
            if "<" in t or ">" in t:
                if seg and seg[-1].isdigit():
                    seg.pop()  # fd number of a redirection (2>&1)
                i += 2  # the redirection and its target
                continue
            if seg:
                yield seg
            seg = []
        else:
            seg.append(t)
        i += 1
    if seg:
        yield seg


# --------------------------------------------------------------------------- context


class Ctx:
    def __init__(self, cfg, cwd, subagent):
        self.cfg = cfg
        self.subagent = subagent
        self.protected = set(cfg["protected_branches"])
        self.dirs = [os.path.realpath(cwd)]  # every directory the command may be in
        self.overrides = {}  # dir -> branch after a switch earlier in this command
        self.cache = {}

    def is_protected(self, ref):
        r = ref.lstrip("+")
        for p in ("refs/heads/", "heads/"):
            if r.startswith(p):
                r = r[len(p):]
        return r in self.protected

    def branch(self, d):
        if d is None:
            return UNKNOWN
        if d in self.overrides:
            return self.overrides[d]
        if d not in self.cache:
            r = git_out(d, "symbolic-ref", "--short", "-q", "HEAD")
            if r is not None:
                self.cache[d] = r
            else:
                self.cache[d] = DETACHED if git_out(d, "rev-parse", "--git-dir") else UNKNOWN
        return self.cache[d]

    def protected_branch(self, dirs):
        """The protected (or unknown) branch any of dirs is on, else None."""
        for d in dirs:
            b = self.branch(d)
            if b == UNKNOWN or b in self.protected:
                return b
        return None

    def switched(self, dirs, target):
        b = UNKNOWN if target in ("-", "", None) else target
        if b != UNKNOWN and self.is_protected(b):
            b = sorted(self.protected)[0]
        for d in dirs:
            self.overrides[d] = b

    def cd(self, arg):
        last = self.dirs[-1]
        if arg is None:
            arg = os.path.expanduser("~")
        arg = c.expand(arg)
        if arg == "-" or "$" in arg or SUBST in arg:
            self.dirs.append(None)
        elif os.path.isabs(arg):
            self.dirs.append(os.path.realpath(arg))
        else:
            self.dirs.append(None if last is None else os.path.realpath(os.path.join(last, arg)))


def git_out(d, *args):
    try:
        r = subprocess.run(["git", "-C", d] + list(args), capture_output=True, text=True, timeout=10)
    except (OSError, subprocess.SubprocessError):
        return None
    return r.stdout.strip() if r.returncode == 0 and r.stdout.strip() else None


# --------------------------------------------------------------------------- option parsing


def parse(rest, short_arg="", long_arg=()):
    """Split args into (flags, positionals, values, paths after --). Short clusters are expanded."""
    flags, pos, vals, after, i = set(), [], {}, [], 0
    while i < len(rest):
        a = rest[i]
        if a == "--":
            after = rest[i + 1:]
            break
        if a.startswith("--") and len(a) > 2:
            name, eq, v = a.partition("=")
            flags.add(name)
            if eq:
                vals.setdefault(name, []).append(v)
            elif name in long_arg and i + 1 < len(rest):
                vals.setdefault(name, []).append(rest[i + 1])
                i += 1
        elif a.startswith("-") and len(a) > 1:
            for k, ch in enumerate(a[1:]):
                flags.add("-" + ch)
                if ch in short_arg:
                    v = a[k + 2:]
                    if not v and i + 1 < len(rest):
                        v = rest[i + 1]
                        i += 1
                    vals.setdefault("-" + ch, []).append(v)
                    break
        else:
            pos.append(a)
        i += 1
    return flags, pos, vals, after


def has(flags, *names):
    """True if any of names is set; long names also match git-style unambiguous prefixes."""
    for name in names:
        if name in flags:
            return True
        if name.startswith("--"):
            if any(f.startswith("--") and len(f) > 3 and name.startswith(f) for f in flags):
                return True
    return False


def first(vals, *names):
    for n in names:
        if vals.get(n):
            return vals[n][0]
    return None


# --------------------------------------------------------------------------- scanning


def scan(text, ctx, depth=0):
    if depth > MAX_DEPTH:
        deny("unverifiable", "command nesting is too deep to verify")
    clean, subs, _ = lex(text)
    for s in subs:
        scan(s, ctx, depth + 1)
    for seg in segments(clean):
        scan_segment(seg, ctx, depth)


def scan_segment(toks, ctx, depth):
    env = {}
    while toks and ASSIGN.match(toks[0]):
        k, _, v = toks[0].partition("=")
        env[k] = v
        toks = toks[1:]
    if not toks:
        return
    if os.path.basename(toks[0]) in ("cd", "pushd"):
        ctx.cd(toks[1] if len(toks) > 1 else None)
        return
    for i, t in enumerate(toks):
        name = os.path.basename(t)
        if ASSIGN.match(t):
            k, _, v = t.partition("=")
            env[k] = v
        elif name == "git":
            return check_git(toks[i + 1:], ctx, env, depth)
        elif name in SHELLS:
            return check_shell(toks[i:], ctx, depth)
        elif name == "eval" and i == 0:
            return scan(" ".join(toks[1:]), ctx, depth + 1)
        elif name == "env":
            for j, a in enumerate(toks[i + 1:], start=i + 1):
                if a in ("-S", "--split-string") and j + 1 < len(toks):
                    return scan(" ".join(toks[j + 1:]), ctx, depth + 1)
                if a.startswith("-S") and len(a) > 2:
                    return scan(" ".join([a[2:]] + toks[j + 1:]), ctx, depth + 1)
        elif name == "make":
            return check_make(toks[i:], ctx)
        elif name == "merge-ff.sh":
            deny("merge-ff", "run `make merge-ff BRANCH=<name>`, not the script directly")


def check_shell(toks, ctx, depth):
    i = 1
    while i < len(toks):
        a = toks[i]
        if a in ("-o", "+o", "-O", "+O"):
            i += 2
            continue
        if a.startswith("-") and not a.startswith("--") and "c" in a[1:]:
            if i + 1 >= len(toks):
                deny("unverifiable", "`%s -c` without a command" % toks[0])
            return scan(toks[i + 1], ctx, depth + 1)
        if a.startswith("-") or a.startswith("+"):
            if "s" in a[1:] and not a.startswith("--"):
                break
            i += 1
            continue
        return  # runs a script file: not inspected (known limit)
    deny("unverifiable", "a shell reading commands from stdin cannot be inspected; "
         "run the commands directly")


def check_make(toks, ctx):
    mcfg = ctx.cfg["merge_ff"]
    target = mcfg["make_target"]
    if target not in toks[1:]:
        return
    if ctx.subagent:
        deny("merge-ff", "only the orchestrator moves main; subagents never run `make %s`" % target)
    ok = (len(toks) == 3 and os.path.basename(toks[0]) == "make" and toks[1] == target
          and toks[2].startswith("BRANCH=")
          and re.match(mcfg["branch_pattern"], toks[2][len("BRANCH="):]))
    if not ok:
        deny("merge-ff", "use exactly `make %s BRANCH=<branch-name>` (nothing else on that "
             "command)" % target)


def check_git(args, ctx, env, depth):
    if depth > MAX_DEPTH:
        deny("unverifiable", "alias nesting is too deep to verify")
    cdirs, configs, unknown, i = [], [], bool(env.get("GIT_DIR") or env.get("GIT_WORK_TREE")), 0
    while i < len(args) and args[i].startswith("-"):
        a = args[i]
        if a in ("-C", "-c", "--git-dir", "--work-tree", "--namespace", "--config-env"):
            v = args[i + 1] if i + 1 < len(args) else ""
            if a == "-C":
                cdirs.append(v)
            elif a in ("-c", "--config-env"):
                configs.append(v)
            elif a in ("--git-dir", "--work-tree"):
                unknown = True
            i += 2
            continue
        if a.startswith("--config-env="):
            configs.append(a.split("=", 1)[1])
        if a.startswith("--git-dir=") or a.startswith("--work-tree="):
            unknown = True
        i += 1
    for pair in configs:
        key, eq, value = pair.partition("=")
        check_config_key(key, ctx)
        if eq:
            scan(value, ctx, depth + 1)
    if i >= len(args):
        return
    dirs = []
    for base in ctx.dirs:
        d = None if unknown else base
        for p in cdirs:
            p = c.expand(p)
            d = None if d is None or "$" in p or SUBST in p else os.path.realpath(os.path.join(d, p))
        dirs.append(d)
    sub, rest = args[i], args[i + 1:]
    check_subcommand(sub, rest, ctx, dirs, depth, args[:i])


def check_config_key(key, ctx):
    k = key.strip().lower()
    for prefix in ctx.cfg["denied_config_key_prefixes"]:
        if k.startswith(prefix) or k == prefix.rstrip("."):
            deny("hook-bypass", "setting git config %r is denied (aliases, includes, hook paths "
                 "and command-valued keys can bypass the guards or the pre-commit hook)" % key)


def check_subcommand(sub, rest, ctx, dirs, depth, global_opts):
    cfg = ctx.cfg
    why = cfg["always_denied_subcommands"].get(sub)
    if why:
        deny("denied-subcommand", "`git %s` is denied in every form: %s" % (sub, why))
    actions = cfg["denied_subcommand_actions"].get(sub)
    if actions:
        _, pos, _, _ = parse(rest)
        if pos and pos[0] in actions:
            deny("denied-subcommand", "`git %s %s` is denied (it destroys refs or history)"
                 % (sub, pos[0]))
    if any(a.startswith("ext::") for a in rest):
        deny("unverifiable", "ext:: remotes run arbitrary commands")
    flags = parse(rest)[0]
    if has(flags, "--no-verify"):
        deny("no-verify", "--no-verify skips the pre-commit hook (gitleaks, lint); fix the "
             "hook failure instead")
    if sub in cfg["denied_on_protected_branch"] and not exempt_on_protected(sub, rest, cfg):
        b = ctx.protected_branch(dirs)
        if b:
            what = "cannot determine the current branch, so it may be main" if b == UNKNOWN \
                else "the current branch is %s" % b
            deny("main-protected", "`git %s` is denied: %s. Only `make merge-ff BRANCH=<name>` "
                 "moves main; work on a task branch" % (sub, what))
    rule = RULES.get(sub)
    if rule:
        return rule(rest, ctx, dirs, depth)
    if sub not in NO_ALIAS_LOOKUP:
        for d in dirs:
            alias = git_out(d, "config", "--get", "alias." + sub) if d else None
            if alias:
                if alias.startswith("!"):
                    scan(alias[1:], ctx, depth + 1)
                else:
                    check_git(list(global_opts) + tokens(alias) + list(rest), ctx, {}, depth + 1)
                return


def exempt_on_protected(sub, rest, cfg):
    flags, _, _, after = parse(rest)
    if any(has(flags, f) for f in cfg["abort_flags"]):
        return True
    if sub == "reset":
        modes = ("--soft", "--mixed", "--hard", "--merge", "--keep")
        return (bool(after) and not any(has(flags, m) for m in modes)) or has(flags, "-p", "--patch")
    return False


# --------------------------------------------------------------------------- per-subcommand rules


def subagent_denied(ctx, what):
    if ctx.subagent:
        deny("subagent-branch", "subagents may not %s; stay on the task branch and worktree the "
             "orchestrator gave you" % what)


def protected_target(ctx, ref, what):
    if ref and ctx.is_protected(ref):
        deny("main-protected", "%s would write %s; only `make merge-ff BRANCH=<name>` moves it"
             % (what, ref))


LISTING = ("-l", "--list", "-a", "--all", "-r", "--remotes", "--contains", "--no-contains",
           "--merged", "--no-merged", "--points-at", "--show-current", "-v", "--verbose",
           "--format", "--sort", "--column", "--no-column", "--color", "--no-color",
           "-i", "--ignore-case", "--abbrev", "--no-abbrev")


def rule_branch(rest, ctx, dirs, depth):
    flags, pos, vals, _ = parse(rest, short_arg="u", long_arg=(
        "--set-upstream-to", "--sort", "--format", "--points-at"))
    if has(flags, "-d", "-D", "--delete"):
        deny("ref-delete", "deleting branches is denied")
    if has(flags, "-f", "--force"):
        deny("force", "`git branch -f` moves a branch by force")
    if has(flags, "-m", "-M", "--move", "-c", "-C", "--copy"):
        deny("main-protected", "renaming or copying branches is denied")
    if any(f in flags for f in LISTING) or has(flags, "-u", "--set-upstream-to",
                                                "--unset-upstream", "--edit-description"):
        return
    if pos:
        protected_target(ctx, pos[0], "`git branch %s`" % pos[0])
        subagent_denied(ctx, "create branches")
        # TODO(00d): orchestrator branch creation only through the 00d scripts.


def rule_checkout(rest, ctx, dirs, depth):
    flags, pos, vals, after = parse(rest, short_arg="bB", long_arg=("--orphan",))
    if has(flags, "-f", "--force"):
        deny("force", "`git checkout -f` discards uncommitted changes")
    new = first(vals, "-b", "-B", "--orphan")
    if new is not None:
        protected_target(ctx, new, "`git checkout -b/-B/--orphan %s`" % new)
        subagent_denied(ctx, "create or switch branches")
        ctx.switched(dirs, new)  # TODO(00d): orchestrator only through the 00d scripts.
        return
    if after or has(flags, "-p", "--patch") or len(pos) > 1:
        return  # restoring files
    if not pos:
        if has(flags, "--detach"):
            subagent_denied(ctx, "switch branches")
            ctx.switched(dirs, None)
        return
    target = pos[0]
    is_commit = any(d and git_out(d, "rev-parse", "-q", "--verify", target + "^{commit}")
                    for d in dirs)
    is_path = any(d and os.path.lexists(os.path.join(d, target)) for d in dirs)
    if is_path and not is_commit:
        return
    subagent_denied(ctx, "switch branches")
    ctx.switched(dirs, target)


def rule_switch(rest, ctx, dirs, depth):
    flags, pos, vals, _ = parse(rest, short_arg="cC", long_arg=(
        "--create", "--force-create", "--orphan"))
    if has(flags, "-f", "--force", "--discard-changes"):
        deny("force", "`git switch --force/--discard-changes` discards uncommitted changes")
    new = first(vals, "-c", "-C", "--create", "--force-create", "--orphan")
    if new is not None:
        protected_target(ctx, new, "`git switch -c/-C %s`" % new)
    subagent_denied(ctx, "create or switch branches")
    ctx.switched(dirs, new if new is not None else (pos[0] if pos else None))
    # TODO(00d): orchestrator only through the 00d scripts.


def rule_worktree(rest, ctx, dirs, depth):
    action = rest[0] if rest else ""
    if action in ("add", "remove", "move"):
        subagent_denied(ctx, "add, remove or move worktrees")
    flags, pos, vals, _ = parse(rest[1:], short_arg="bB", long_arg=("--reason",))
    if has(flags, "-f", "--force"):
        deny("force", "`git worktree %s --force` is denied" % action)
    new = first(vals, "-b", "-B")
    protected_target(ctx, new, "`git worktree add -b/-B %s`" % new)
    # TODO(00d): orchestrator `worktree add` only through the 00d scripts.


def rule_reset(rest, ctx, dirs, depth):
    flags = parse(rest)[0]
    if has(flags, "--hard"):
        deny("force", "`git reset --hard` discards uncommitted changes; use `git reset --keep` "
             "or `--soft`")


def rule_rebase(rest, ctx, dirs, depth):
    flags, pos, vals, _ = parse(rest, short_arg="sXx", long_arg=(
        "--onto", "--strategy", "--strategy-option", "--exec"))
    for cmd in vals.get("-x", []) + vals.get("--exec", []):
        scan(cmd, ctx, depth + 1)
    if any(has(flags, f) for f in ctx.cfg["abort_flags"]):
        return
    branch = pos[0] if has(flags, "--root") and pos else (pos[1] if len(pos) > 1 else None)
    protected_target(ctx, branch, "`git rebase ... %s`" % branch)
    if has(flags, "--update-refs"):
        deny("main-protected", "`git rebase --update-refs` can move other branches, main included")
    if "--no-update-refs" not in flags:
        for d in dirs:
            if d and (git_out(d, "config", "--bool", "--get", "rebase.updateRefs") == "true"):
                deny("main-protected", "rebase.updateRefs is on, so this rebase could move main; "
                     "pass --no-update-refs")


def rule_update_ref(rest, ctx, dirs, depth):
    flags, pos, _, _ = parse(rest, short_arg="m")
    if has(flags, "-d", "--delete"):
        deny("ref-delete", "deleting refs is denied")
    if has(flags, "--stdin"):
        deny("unverifiable", "`git update-ref --stdin` cannot be inspected")
    if pos:
        protected_target(ctx, pos[0], "`git update-ref %s`" % pos[0])
        if pos[0] == "HEAD" and "--no-deref" not in flags and ctx.protected_branch(dirs):
            deny("main-protected", "`git update-ref HEAD` would move main (or an unknown branch)")
    subagent_denied(ctx, "update refs")


def rule_symbolic_ref(rest, ctx, dirs, depth):
    flags, pos, _, _ = parse(rest, short_arg="m")
    if has(flags, "-d", "--delete") or len(pos) >= 2:
        deny("main-protected", "writing symbolic refs is denied; use `git switch`")


def rule_tag(rest, ctx, dirs, depth):
    flags = parse(rest, short_arg="mFu")[0]
    if has(flags, "-d", "--delete"):
        deny("ref-delete", "deleting tags is denied")
    if has(flags, "-f", "--force"):
        deny("force", "`git tag -f` moves a tag by force")


def rule_fetch(rest, ctx, dirs, depth):
    flags, pos, _, _ = parse(rest, short_arg="oj", long_arg=(
        "--depth", "--deepen", "--shallow-since", "--shallow-exclude", "--negotiation-tip",
        "--refmap", "--server-option", "--jobs", "--recurse-submodules-default", "--strategy",
        "--strategy-option", "-X", "-s"))
    if has(flags, "--upload-pack", "--update-head-ok") or "-u" in flags:
        deny("force", "--upload-pack/--update-head-ok are denied")
    for spec in pos[1:]:
        src, colon, dst = spec.partition(":")
        if not colon:
            continue
        protected_target(ctx, dst, "refspec %r" % spec)
        if src.startswith("+") and dst and not dst.startswith("refs/remotes/"):
            deny("force", "forced refspec %r into a local ref is denied" % spec)


def rule_gc(rest, ctx, dirs, depth):
    _, _, vals, _ = parse(rest)
    if any(v in ("now", "all") for v in vals.get("--prune", [])):
        deny("irreversible", "`git gc --prune=now|all` makes dangling commits unrecoverable")


def rule_prune(rest, ctx, dirs, depth):
    flags = parse(rest)[0]
    if not has(flags, "-n", "--dry-run"):
        deny("irreversible", "`git prune` makes dangling commits unrecoverable")


def rule_clean(rest, ctx, dirs, depth):
    flags = parse(rest)[0]
    if not has(flags, "-n", "--dry-run"):
        deny("force", "`git clean` deletes untracked files (the owner keeps uncommitted docs); "
             "only `git clean -n` is allowed")


def rule_config(rest, ctx, dirs, depth):
    flags, pos, _, _ = parse(rest, short_arg="f", long_arg=(
        "--file", "--blob", "--type", "--default", "--comment", "--value"))
    if pos and pos[0] in ("get", "list"):
        return
    if pos and pos[0] in ("set", "unset", "rename-section", "remove-section", "edit"):
        pos = pos[1:]
    reads = ("--get", "--get-all", "--get-regexp", "--get-urlmatch", "-l", "--list",
             "--get-color", "--get-colorbool", "--show-origin", "--name-only")
    writes = ("--add", "--replace-all", "--unset", "--unset-all", "--rename-section",
              "--remove-section")
    if any(f in flags for f in reads) and not any(f in flags for f in writes):
        return
    if len(pos) >= 2 or any(f in flags for f in writes):
        for key in pos:
            check_config_key(key, ctx)
        if len(pos) >= 2:
            scan(pos[-1], ctx, depth + 1)


def rule_commit(rest, ctx, dirs, depth):
    if "-n" in parse(rest, short_arg="mFcCtU")[0]:
        deny("no-verify", "`git commit -n` is --no-verify; fix the hook failure instead")


def rule_stash(rest, ctx, dirs, depth):
    if rest[:1] == ["branch"]:
        subagent_denied(ctx, "create branches")


def rule_runs_commands(rest, ctx, dirs, depth):
    """bisect run CMD, submodule foreach CMD, difftool/mergetool -x/--extcmd/--tool CMD."""
    if rest[:1] == ["run"]:
        scan(" ".join(rest[1:]), ctx, depth + 1)
    elif rest[:1] == ["foreach"]:
        scan(" ".join(a for a in rest[1:] if a != "--recursive"), ctx, depth + 1)
    _, _, vals, _ = parse(rest, short_arg="xt", long_arg=("--extcmd",))
    for cmd in vals.get("-x", []) + vals.get("--extcmd", []):
        scan(cmd, ctx, depth + 1)


def rule_am(rest, ctx, dirs, depth):
    if "-n" in parse(rest)[0]:
        deny("no-verify", "`git am -n` is --no-verify")


RULES = {
    "branch": rule_branch, "checkout": rule_checkout, "switch": rule_switch,
    "worktree": rule_worktree, "reset": rule_reset, "rebase": rule_rebase,
    "update-ref": rule_update_ref, "symbolic-ref": rule_symbolic_ref, "tag": rule_tag,
    "fetch": rule_fetch, "pull": rule_fetch, "gc": rule_gc, "prune": rule_prune,
    "clean": rule_clean, "config": rule_config, "commit": rule_commit, "am": rule_am,
    "stash": rule_stash, "bisect": rule_runs_commands, "submodule": rule_runs_commands,
    "difftool": rule_runs_commands,
}


def check(payload):
    if payload.get("tool_name") != "Bash":
        return None
    tin = payload.get("tool_input")
    command = tin.get("command") if isinstance(tin, dict) else None
    if not isinstance(command, str):
        raise ValueError("Bash call has no command string")
    cfg = c.load_config()["git_guard"]
    ctx = Ctx(cfg, payload.get("cwd") or os.getcwd(), bool(payload.get("agent_id")))
    try:
        scan(command, ctx)
    except Deny as exc:
        return str(exc)
    return None


if __name__ == "__main__":
    c.run_hook("git-guard", check)
