#!/usr/bin/env python3
"""Hard-stop and role checks on a task diff (spec 00e, ticket 03; Grill Decisions 4 and 7).

  backlog_check.py check <spec> <NN> --role implementer|doc-writer|reviewer [--worktree PATH]
                         [--since REF] [--live]
  backlog_check.py raise <spec> <NN> --question TEXT [--options TEXT]
  backlog_check.py open <spec>
  backlog_check.py answer <spec> <file> --answer TEXT

`check` selects one diff in the task worktree (default `<main checkout>/.worktrees/<spec>-<NN>`)
and applies every rule below to it. Without `--since`: merge-base(main)..HEAD, plus uncommitted
(staged, unstaged, untracked) changes for the reviewer. With `--since <sha>` (any role):
`<sha>..HEAD` plus uncommitted changes; /build passes the HEAD it recorded before the reviewer or
doc-writer started, so the reviewer must show no diff since it and the doc-writer's uncommitted
docs are checked before they are committed. `--live` (any role) adds staged, unstaged and
untracked changes to the diff in either mode (merge-base..HEAD by default), so the orchestrator
can catch what an implementer left uncommitted: `check ... --role implementer --live`.
`--live` is ignored with `--since` (which already includes them) and for the reviewer (always live).
Hard stops:

- destructive-migration: in a file under a `migrations/` directory, added code outside
  `downgrade()` calling `drop_table`, `drop_column`, `rename_table`, `alter_column(...,
  new_column_name=... | type_=...)`, or a SQL string (literal, f-string or `+` chain) with
  UPDATE ... SET, DELETE FROM, TRUNCATE, ALTER ... TYPE, DROP TABLE/COLUMN/SCHEMA or RENAME (a
  rewrite, backfill or loss of data).
- dependency: a package name new to a `pyproject.toml` dependency list (`[project]
  dependencies`, `[project.optional-dependencies]`, `[dependency-groups]`, `[tool.uv]
  dev-dependencies`) or a `package.json` dependency map that neither the spec nor
  `docs/prd/4-technology-stack-prd.md` names (both read from `main`, so a task cannot whitelist
  its own dependency; case-insensitive, `-_.` equal).
- host: a host new to `network_allowlist` in `.claude/hooks/guard-config.json`, or an http(s)
  host in an added source line that is not on main's allowlist (localhost, loopback, dotless
  service names, `example.*`, `*.test`, `*.invalid`, `xmlns` and JSON `$schema` values ignored;
  docs/, tests and Markdown are not source).

Role path rules, on the paths of the same diff (deleted, binary, empty and mode-only changes
included): the implementer may not
touch `docs/adr/` or `docs/manual/`; the doc-writer may touch only those and `docs/GLOSSARY.md`,
`docs/context-map.md`; the reviewer may change nothing. One exception for the implementer: a
`docs/` path changed in the diff only by squashed merge-round commits (non-merge commits in
`ref..HEAD` carrying the trailer `Merge-round: squash`, written by the owner-approved
merge-then-squash repair that folds the doc-writer's checked docs into one commit) and not
uncommitted is accepted and listed under `squashed_docs`.

Each new hard stop is written to `<main checkout>/.backlog/<spec>/hard-stops/<NN>-<n>.md` (front
matter `task`, `kind`, `status: open`, `answer`). A finding identical (task, kind, file, detail) to
an open stop is not written again; one identical to an answered stop is reported under
`answered` and does not fail the check.

The last stdout line is one JSON object. Exit 0 ok, 1 check failed or refused, 2 usage or input
error. Stdlib only, Python 3.9+ (system python3).
"""

from __future__ import annotations

import argparse
import ast
import fcntl
import json
import os
import re
import subprocess
import sys
import tempfile
from collections.abc import Generator, Iterable, Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from typing import Any, NoReturn, cast

MAIN = "main"
EXIT_OK, EXIT_FAILED, EXIT_USAGE = 0, 1, 2
SPEC_RE = re.compile(r"^[0-9]{2}[a-z]?$")
TASK_RE = re.compile(r"^[0-9]{2}$")
STOP_NAME_RE = re.compile(r"^([0-9]{2})-([0-9]+)\.md$")
ROLES = ("implementer", "doc-writer", "reviewer")
STACK_PRD = "docs/prd/4-technology-stack-prd.md"
GUARD_CONFIG = ".claude/hooks/guard-config.json"
UNQUOTED = ("kind", "status", "line")  # front-matter values written bare

Fields = dict[str, str]
Changes = dict[str, set[int]]  # worktree path -> added line numbers (1-based)


class UsageError(Exception):
    """Bad arguments or input: exit 2 with the message in the JSON."""


@dataclass(frozen=True)
class Finding:
    kind: str
    file: str
    line: int
    detail: str

    def key(self, task: str) -> tuple[str, str, str, str]:
        return (task, self.kind, self.file, self.detail)


# --- processes and paths ---------------------------------------------------------------------


def run(*argv: str, cwd: Path | None = None) -> subprocess.CompletedProcess[str]:
    return subprocess.run(  # noqa: S603 (fixed argv, no shell)
        list(argv), cwd=cwd, capture_output=True, text=True, check=False
    )


def git(cwd: Path, *args: str) -> str:
    result = run("git", "--literal-pathspecs", "-C", str(cwd), "-c", "core.quotePath=false", *args)
    if result.returncode != 0:
        raise UsageError(f"`git {' '.join(args)}` failed: {result.stderr.strip()}")
    return result.stdout


def git_show(cwd: Path, ref: str, path: str) -> str:
    result = run("git", "-C", str(cwd), "show", f"{ref}:{path}")
    return result.stdout if result.returncode == 0 else ""


def main_checkout() -> Path:
    common = git(Path.cwd(), "rev-parse", "--path-format=absolute", "--git-common-dir").strip()
    return Path(common).parent


def stops_dir(root: Path, spec: str) -> Path:
    return root / ".backlog" / spec / "hard-stops"


def read_text(path: Path) -> str | None:
    try:
        return path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return None


# --- the task diff ---------------------------------------------------------------------------

HUNK_RE = re.compile(r"^@@ -\S+ \+(\d+)(?:,(\d+))? @@")


def added_lines(patch: str) -> set[int]:
    """Added line numbers (1-based, new side) from the hunk headers of a one-file -U0 patch."""
    added: set[int] = set()
    for line in patch.splitlines():
        match = HUNK_RE.match(line)
        if match:
            start, count = int(match.group(1)), int(match.group(2) or "1")
            added.update(range(start, start + count))
    return added


DIFF_HEADER = "diff --git "


def split_patches(out: str) -> list[str]:
    """One patch per changed path, in git's (sorted) path order, split on the `diff --git`
    header lines (a -U0 body line starts with a space, `+`, `-`, `@` or a backslash)."""
    patches: list[str] = []
    for line in out.splitlines(keepends=True):
        if line.startswith(DIFF_HEADER):
            patches.append("")
        if patches:
            patches[-1] += line
    return patches


def split_z(out: str) -> list[str]:
    return [path for path in out.split("\0") if path]


def untracked(worktree: Path) -> list[str]:
    return split_z(git(worktree, "ls-files", "--others", "--exclude-standard", "-z"))


@dataclass(frozen=True)
class Diff:
    """The selected diff: `ref..HEAD`, plus uncommitted and untracked changes when `live`."""

    worktree: Path
    ref: str  # the diff's starting commit
    base: str  # merge base with main (whose allowlist applies)
    live: bool
    changes: Changes

    def head(self, path: str) -> str | None:
        """The changed file's new content (working tree if live, else HEAD); None if gone."""
        if self.live:
            return read_text(self.worktree / path)
        result = run("git", "-C", str(self.worktree), "show", f"HEAD:{path}")
        return result.stdout if result.returncode == 0 else None

    def before(self, path: str) -> str:
        return git_show(self.worktree, self.ref, path)


def select_diff(worktree: Path, ref: str, base: str, live: bool) -> Diff:
    """Paths come from `--name-only -z` (exact names; binary, empty and mode-only changes
    included); added lines from one -U0 patch for all of them, split into per-path patches by
    the `diff --git` headers and matched to the paths by order (the same sorted order). No patch
    header is parsed for a name; if the counts ever differ, each path gets its own patch."""
    revs = [ref] if live else [ref, "HEAD"]
    # --submodule=short: a user `diff.submodule=log` would print log lines, not a header, for a
    # gitlink and so shift the header-to-path matching
    options = ("--no-renames", "--no-color", "--no-ext-diff", "--submodule=short")
    changes: Changes = {}
    paths = split_z(git(worktree, "diff", "--name-only", "-z", *options, *revs))
    patches = split_patches(git(worktree, "diff", "-U0", *options, *revs)) if paths else []
    if len(patches) != len(paths):
        patches = [git(worktree, "diff", "-U0", *options, *revs, "--", path) for path in paths]
    for path, patch in zip(paths, patches):
        changes[path] = added_lines(patch)
    for path in untracked(worktree) if live else []:
        text = read_text(worktree / path) or ""
        changes[path] = set(range(1, len(text.splitlines()) + 1))
    return Diff(worktree, ref, base, live, changes)


# --- destructive migrations ------------------------------------------------------------------

DROP_CALLS = ("drop_table", "drop_column", "rename_table")
SQL_RULES = (
    (re.compile(r"\bUPDATE\s+\S+\s+SET\b", re.I), "UPDATE ... SET"),
    (re.compile(r"\bDELETE\s+FROM\b", re.I), "DELETE FROM"),
    (re.compile(r"\bTRUNCATE\b(\s+TABLE)?\s+[\w\"]", re.I), "TRUNCATE"),
    (
        re.compile(r"\bALTER\s+(TABLE|COLUMN)\b[^;]*?\bTYPE\b|\bALTER\s+TYPE\b", re.I),
        "ALTER ... TYPE",
    ),
    (re.compile(r"\bDROP\s+(TABLE|COLUMN|SCHEMA)\b", re.I), "DROP"),
    (re.compile(r"\bRENAME\s+(TO|COLUMN)\b", re.I), "RENAME"),
)
CALL_LINE_RE = re.compile(r"\.(drop_table|drop_column|rename_table)\s*\(")


def sql_hits(text: str) -> list[str]:
    return [f"SQL {label}" for pattern, label in SQL_RULES if pattern.search(text)]


def is_migration(path: str) -> bool:
    return "migrations" in PurePosixPath(path).parts[:-1]


def docstrings(tree: ast.Module) -> set[int]:
    """ids of the docstring nodes of the module, classes and functions."""
    found: set[int] = set()
    for node in ast.walk(tree):
        body = getattr(node, "body", None)
        if (
            isinstance(node, (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef))
            and body
        ):
            first = body[0]
            if isinstance(first, ast.Expr) and isinstance(first.value, ast.Constant):
                found.add(id(first.value))
    return found


def downgrade_lines(tree: ast.Module) -> set[int]:
    lines: set[int] = set()
    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name.startswith(
            "downgrade"
        ):
            lines.update(range(node.lineno, (node.end_lineno or node.lineno) + 1))
    return lines


ALTER_KEYWORDS = {
    "new_column_name": "`alter_column(new_column_name=...)` renames a column",
    "type_": "`alter_column(type_=...)` rewrites a column",
}
PLACEHOLDER = "X"  # stands for an interpolated or concatenated non-string value


def fold(node: ast.AST) -> str | None:
    """The text of a string expression: a literal, an f-string or a `+` chain holding one."""
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        return node.value
    if isinstance(node, ast.JoinedStr):
        return "".join(fold(part) or PLACEHOLDER for part in node.values)
    if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Add):
        left, right = fold(node.left), fold(node.right)
        if left is None and right is None:
            return None
        return (left or PLACEHOLDER) + (right or PLACEHOLDER)
    return None


def call_hits(node: ast.Call) -> list[str]:
    attr = node.func.attr if isinstance(node.func, ast.Attribute) else ""
    if attr in DROP_CALLS:
        return [f"`{attr}` call"]
    if attr == "alter_column":
        return [ALTER_KEYWORDS[kw.arg] for kw in node.keywords if kw.arg in ALTER_KEYWORDS]
    return []


def node_hits(node: ast.AST, skip: set[int]) -> list[str]:
    """Hits of one node; a folded string marks its parts in `skip` so they count once."""
    if isinstance(node, ast.Call):
        return call_hits(node)
    if id(node) in skip or not isinstance(node, (ast.Constant, ast.JoinedStr, ast.BinOp)):
        return []
    text = fold(node)
    if text is None:
        return []
    skip.update(id(child) for child in ast.walk(node))
    return sql_hits(text)


def python_migration_hits(text: str, added: set[int]) -> list[tuple[int, str]]:
    try:
        tree = ast.parse(text)
    except SyntaxError:
        return line_hits(text, added)
    skip, down = docstrings(tree), downgrade_lines(tree)
    hits: list[tuple[int, str]] = []
    for node in ast.walk(tree):
        start = getattr(node, "lineno", None)
        if start is None or start in down:
            continue
        span = set(range(start, (getattr(node, "end_lineno", None) or start) + 1))
        if span & added:
            hits.extend((start, detail) for detail in node_hits(node, skip))
    return hits


def line_hits(text: str, added: set[int]) -> list[tuple[int, str]]:
    """Fallback for a migration that does not parse (or is not Python): added lines only."""
    hits: list[tuple[int, str]] = []
    for number, line in enumerate(text.splitlines(), start=1):
        if number in added:
            call = CALL_LINE_RE.search(line)
            details = ([f"`{call.group(1)}` call"] if call else []) + sql_hits(line)
            details += [
                text for kw, text in ALTER_KEYWORDS.items() if re.search(rf"\b{kw}\s*=", line)
            ]
            hits.extend((number, detail) for detail in details)
    return hits


def migration_findings(diff: Diff) -> list[Finding]:
    findings: list[Finding] = []
    for path, added in sorted(diff.changes.items()):
        text = diff.head(path) if added and is_migration(path) else None
        if text is None:
            continue
        hits = (
            python_migration_hits(text, added) if path.endswith(".py") else line_hits(text, added)
        )
        for line, detail in sorted(set(hits)):
            findings.append(
                Finding("destructive-migration", path, line, f"{detail} in a migration")
            )
    return findings


# --- dependencies ----------------------------------------------------------------------------

TABLE_RE = re.compile(r"^\s*(\[\[?)([^\[\]]+)\]\]?\s*(#.*)?$")
ARRAY_KEY_RE = re.compile(r"^\s*(\"[^\"]+\"|'[^']+'|[A-Za-z0-9_.-]+)\s*=\s*\[")
TOKEN_RE = re.compile(r"\"(?:[^\"\\]|\\.)*\"|'[^']*'|#")
STRING_RE = re.compile(r"\"((?:[^\"\\]|\\.)*)\"|'([^']*)'")
INLINE_TABLE_RE = re.compile(r"\{[^{}]*\}")
NAME_RE = re.compile(r"^\s*(@?[A-Za-z0-9][A-Za-z0-9._/-]*)")
NPM_MAPS = ("dependencies", "devDependencies", "peerDependencies", "optionalDependencies")


def normalize(name: str) -> str:
    return re.sub(r"[-_.]+", "-", name.lower())


def strip_comment(line: str) -> str:
    for match in TOKEN_RE.finditer(line):
        if match.group(0) == "#":
            return line[: match.start()]
    return line


def is_dependency_array(table: str, key: str) -> bool:
    if table == "[project":
        return key == "dependencies"
    if table == "[tool.uv":
        return key == "dev-dependencies"
    return table in ("[project.optional-dependencies", "[dependency-groups")


def array_chunk(lines: list[str], start: int) -> tuple[str, int]:
    """The text of the array opening on `lines[start]` (comments and inline tables dropped)."""
    depth, index = 0, start
    parts: list[str] = []
    while index < len(lines):
        part = INLINE_TABLE_RE.sub("", strip_comment(lines[index]))
        parts.append(part)
        bare = STRING_RE.sub("", part)
        depth += bare.count("[") - bare.count("]")
        if depth <= 0:
            break
        index += 1
    return "\n".join(parts), index


def pyproject_names(text: str) -> dict[str, str]:
    """normalized name -> name as written, for every entry of a dependency list.

    Tables are tracked by header (`[x` or `[[x` for an array of tables, which never matches)."""
    names: dict[str, str] = {}
    lines, table, index = text.splitlines(), "", 0
    while index < len(lines):
        header, key = TABLE_RE.match(lines[index]), ARRAY_KEY_RE.match(lines[index])
        if header:
            table = header.group(1) + header.group(2).strip()  # "[[x" never matches a list
        elif key and is_dependency_array(table, key.group(1).strip("\"'")):
            chunk, index = array_chunk(lines, index)
            for match in STRING_RE.finditer(chunk.split("=", 1)[1]):
                name = NAME_RE.match(match.group(1) or match.group(2) or "")
                if name:
                    names.setdefault(normalize(name.group(1)), name.group(1))
        index += 1
    return names


def json_object(text: str) -> dict[str, Any]:
    """A JSON object from text; {} when empty, invalid or not an object."""
    try:
        data: object = json.loads(text) if text.strip() else {}
    except ValueError:
        return {}
    return cast("dict[str, Any]", data) if isinstance(data, dict) else {}


def package_names(text: str) -> dict[str, str]:
    data, names = json_object(text), cast("dict[str, str]", {})
    for section in NPM_MAPS:
        entries: object = data.get(section)
        for name in cast("dict[str, Any]", entries) if isinstance(entries, dict) else {}:
            names.setdefault(normalize(name), name)
    return names


SCOPE_BEFORE_RE = re.compile(r"@[a-z0-9._-]+/$", re.I)


def mentioned(name: str, text: str) -> bool:
    """`name` appears as a whole name. `a/b` names both; `@scope/name` does not name `name`."""
    body = "[-_.]".join(re.escape(part) for part in re.split(r"[-_.]+", name) if part)
    pattern = rf"(?<![a-z0-9@])(?<![a-z0-9][-_.]){body}(?![a-z0-9]|[-_.][a-z0-9])"
    return any(
        not SCOPE_BEFORE_RE.search(text[: match.start()])
        for match in re.finditer(pattern, text, re.I)
    )


def line_of(text: str, needle: str) -> int:
    for number, line in enumerate(text.splitlines(), start=1):
        if needle in line:
            return number
    return 1


def dependency_findings(diff: Diff, known: str) -> list[Finding]:
    findings: list[Finding] = []
    for path in sorted(diff.changes):
        name = PurePosixPath(path).name
        reader = {"pyproject.toml": pyproject_names, "package.json": package_names}.get(name)
        head = diff.head(path) if reader else None
        if reader is None or head is None:
            continue
        before, after = reader(diff.before(path)), reader(head)
        for key in sorted(set(after) - set(before)):
            if not mentioned(after[key], known):
                detail = (
                    f"new dependency `{after[key]}` named neither in the spec nor the stack PRD"
                )
                findings.append(Finding("dependency", path, line_of(head, after[key]), detail))
    return findings


# --- hosts -----------------------------------------------------------------------------------

URL_RE = re.compile(r"https?://([^\s/\"'<>`()\[\]{}?#\\,;]*)", re.I)
HOSTNAME_RE = re.compile(r"^[a-z0-9]([a-z0-9-]*[a-z0-9])?(\.[a-z0-9]([a-z0-9-]*[a-z0-9])?)+$")
IGNORED_HOST_RE = re.compile(
    r"(^|\.)(localhost|test|invalid)$|(^|\.)example\.[a-z]+$|^127\.|^0\.0\.0\.0$"
)
TEST_DIRS = {"tests", "test", "e2e", "__tests__", "__mocks__"}
TEST_FILE_RE = re.compile(r"^(test_.*\.py|.*_test\.py|conftest\.py|.*\.(test|spec)\.[a-z]+)$")


def allowlist(text: str) -> set[str]:
    return set(strings_in(json_object(text).get("network_allowlist")))


def strings_in(value: object) -> Iterator[str]:
    if isinstance(value, str):
        yield value.lower()
    elif isinstance(value, list):
        for item in cast("list[object]", value):
            yield from strings_in(item)
    elif isinstance(value, dict):
        for key, item in cast("dict[str, object]", value).items():
            if not key.startswith("_"):
                yield from strings_in(item)


def is_source(path: str) -> bool:
    pure = PurePosixPath(path)
    if pure.parts[0] == "docs" or pure.suffix == ".md" or path == GUARD_CONFIG:
        return False
    return not (TEST_DIRS & set(pure.parts[:-1]) or TEST_FILE_RE.match(pure.name))


NAMESPACE_RE = re.compile(r"(\bxmlns(:[\w-]+)?\s*=\s*|\"\$schema\"\s*:\s*)[\"']?$")


def url_hosts(line: str) -> Iterator[str]:
    """Hosts of the URLs in a line; XML namespace and JSON `$schema` values are identifiers."""
    for match in URL_RE.finditer(line):
        if NAMESPACE_RE.search(line[: match.start()]):
            continue
        host = match.group(1).rsplit("@", 1)[-1].split(":", 1)[0].lower().rstrip(".")
        if HOSTNAME_RE.match(host) and not IGNORED_HOST_RE.search(host):
            yield host


def allowlist_findings(diff: Diff) -> list[Finding]:
    head = diff.head(GUARD_CONFIG) if GUARD_CONFIG in diff.changes else None
    if head is None:
        return []
    new = sorted(allowlist(head) - allowlist(diff.before(GUARD_CONFIG)))
    detail = "new host `{}` in network_allowlist"
    return [Finding("host", GUARD_CONFIG, line_of(head, f'"{h}"'), detail.format(h)) for h in new]


def source_host_findings(diff: Diff) -> list[Finding]:
    allowed = allowlist(git_show(diff.worktree, diff.base, GUARD_CONFIG))
    findings: list[Finding] = []
    for path, added in sorted(diff.changes.items()):
        text = diff.head(path) if added and is_source(path) else None
        seen: set[str] = set()
        for number, line in enumerate((text or "").splitlines(), start=1):
            for host in url_hosts(line) if number in added else ():
                if host not in allowed and host not in seen:
                    seen.add(host)
                    findings.append(
                        Finding("host", path, number, f"new host `{host}` not on the allowlist")
                    )
    return findings


# --- roles -----------------------------------------------------------------------------------

DOC_WRITER_DIRS = ("docs/adr/", "docs/manual/")
DOC_WRITER_FILES = ("docs/GLOSSARY.md", "docs/context-map.md")


def role_rule(role: str, path: str) -> str | None:
    if role == "reviewer":
        return "reviewer-no-diff"
    in_docs = path.startswith(DOC_WRITER_DIRS)
    if role == "implementer":
        return "implementer-no-adr-or-manual" if in_docs else None
    return None if in_docs or path in DOC_WRITER_FILES else "doc-writer-docs-only"


def role_violations(
    role: str, paths: Iterable[str], accepted: frozenset[str] = frozenset()
) -> list[dict[str, str]]:
    found = ((path, role_rule(role, path)) for path in paths if path not in accepted)
    return [{"path": path, "rule": rule} for path, rule in found if rule]


SQUASH_TRAILER, SQUASH_VALUE = "Merge-round", "squash"


def commit_paths(worktree: Path, sha: str) -> set[str]:
    return set(
        split_z(git(worktree, "diff-tree", "-r", "--root", "--no-commit-id", "--name-only",
                    "-z", "--no-renames", sha))
    )  # fmt: skip


def squashed_docs(diff: Diff) -> frozenset[str]:
    """`docs/` paths that only squashed merge-round commits (trailer `Merge-round: squash`)
    change in `ref..HEAD`, and that have no uncommitted change when the diff is live."""
    fmt = f"--format=%H %(trailers:key={SQUASH_TRAILER},valueonly,separator=%x2C)"
    log = git(diff.worktree, "log", "--no-merges", "-z", fmt, f"{diff.ref}..HEAD")
    squashed: set[str] = set()
    other: set[str] = set()
    for entry in split_z(log):
        sha, _, values = entry.strip().partition(" ")
        is_squash = SQUASH_VALUE in (v.strip().lower() for v in values.split(","))
        (squashed if is_squash else other).update(commit_paths(diff.worktree, sha))
    if diff.live:
        other.update(split_z(git(diff.worktree, "diff", "--name-only", "-z", "--no-renames",
                                 "HEAD")))  # fmt: skip
        other.update(untracked(diff.worktree))
    return frozenset(p for p in squashed - other if p.startswith("docs/"))


# --- hard-stop files -------------------------------------------------------------------------


@contextmanager
def locked(store: Path) -> Generator[None, None, None]:
    store.mkdir(parents=True, exist_ok=True)
    with (store / ".lock").open("a") as handle:
        fcntl.flock(handle, fcntl.LOCK_EX)
        try:
            yield
        finally:
            fcntl.flock(handle, fcntl.LOCK_UN)


def parse_stop(path: Path) -> tuple[Fields, str]:
    try:
        return parse_stop_text(path.read_text())
    except ValueError as error:
        raise UsageError(f"malformed hard-stop file {path}: {error}") from error


def parse_stop_text(text: str) -> tuple[Fields, str]:
    lines = text.splitlines()
    if not lines or lines[0] != "---" or "---" not in lines[1:]:
        return {}, text
    end = lines.index("---", 1)
    fields: Fields = {}
    for line in lines[1:end]:
        key, _, value = line.partition(": ")
        fields[key] = str(json.loads(value)) if value.startswith('"') else value
    return fields, "\n".join(lines[end + 1 :])


def render_stop(fields: Fields, body: str) -> str:
    rows = [f"{k}: {v if k in UNQUOTED else json.dumps(v)}" for k, v in fields.items()]
    return "---\n" + "\n".join(rows) + "\n---\n" + body.rstrip("\n") + "\n"


def write_atomic(path: Path, text: str) -> None:
    handle, temp = tempfile.mkstemp(dir=path.parent, prefix=".tmp-")
    with os.fdopen(handle, "w") as out:
        out.write(text)
    os.replace(temp, path)


def load_stops(store: Path) -> list[tuple[Path, Fields]]:
    stops: list[tuple[Path, Fields]] = []
    if store.is_dir():
        for path in store.glob("*.md"):
            match = STOP_NAME_RE.match(path.name)
            if match:
                stops.append((path, parse_stop(path)[0]))
    return sorted(stops, key=lambda stop: stop_order(stop[0]))


def stop_order(path: Path) -> tuple[str, int]:
    match = STOP_NAME_RE.match(path.name)
    return (match.group(1), int(match.group(2))) if match else ("", 0)


def next_stop_path(store: Path, task: str) -> Path:
    numbers = [
        int(m.group(2))
        for m in (STOP_NAME_RE.match(p.name) for p in store.glob(f"{task}-*.md"))
        if m
    ]
    return store / f"{task}-{max(numbers, default=0) + 1}.md"


def stop_body(spec: str, task: str, kind: str, text: str) -> str:
    return (
        f"\n# Hard stop: {kind} in task {spec}-{task}\n\n{text}\n\n"
        f"Answer: `python3 scripts/backlog_check.py answer {spec} <this file> --answer TEXT`\n"
    )


def write_finding_stop(store: Path, spec: str, task: str, finding: Finding) -> tuple[Path, Fields]:
    path = next_stop_path(store, task)
    fields = {
        "task": task,
        "kind": finding.kind,
        "status": "open",
        "file": finding.file,
        "line": str(finding.line),
        "detail": finding.detail,
        "answer": "",
    }
    text = f"{finding.detail} (`{finding.file}`, line {finding.line})."
    write_atomic(path, render_stop(fields, stop_body(spec, task, finding.kind, text)))
    return path, fields


def record_findings(
    store: Path, spec: str, task: str, findings: list[Finding]
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[str]]:
    """Write a stop file per new finding; returns (failing stops, answered stops, new files)."""
    failing: list[dict[str, Any]] = []
    answered: list[dict[str, Any]] = []
    new: list[str] = []
    with locked(store):
        existing = {
            (f.get("task"), f.get("kind"), f.get("file"), f.get("detail")): (p, f)
            for p, f in load_stops(store)
        }
        for finding in findings:
            item: dict[str, Any] = {
                "kind": finding.kind,
                "file": finding.file,
                "line": finding.line,
                "detail": finding.detail,
            }
            match = existing.get(finding.key(task))
            if match and match[1].get("status") == "answered":
                answered.append(
                    {**item, "stop": str(match[0]), "answer": match[1].get("answer", "")}
                )
                continue
            if match is None:
                match = write_finding_stop(store, spec, task, finding)
                existing[finding.key(task)] = match
                new.append(str(match[0]))
            failing.append({**item, "stop": str(match[0])})
    return failing, answered, new


# --- commands --------------------------------------------------------------------------------


def require(value: str, pattern: re.Pattern[str], what: str) -> str:
    if not pattern.match(value):
        raise UsageError(f"bad {what}: {value!r}")
    return value


def spec_text(root: Path, spec: str) -> str:
    names = git(root, "ls-tree", "--name-only", MAIN, "docs/specs/").splitlines()
    matches = [
        n for n in names if PurePosixPath(n).name.startswith(f"{spec}-") and n.endswith(".md")
    ]
    if len(matches) != 1:
        raise UsageError(
            f"expected one spec docs/specs/{spec}-*.md on {MAIN}, found {len(matches)}"
        )
    return git_show(root, MAIN, matches[0])


def resolve_worktree(root: Path, spec: str, task: str, given: str | None) -> Path:
    worktree = Path(given).resolve() if given else root / ".worktrees" / f"{spec}-{task}"
    if not worktree.is_dir():
        raise UsageError(f"no task worktree at {worktree}")
    return Path(git(worktree, "rev-parse", "--show-toplevel").strip())


def verify(worktree: Path, ref: str) -> str:
    return git(worktree, "rev-parse", "--verify", "-q", f"{ref}^{{commit}}").strip()


def cmd_check(args: argparse.Namespace) -> int:
    spec, task = require(args.spec, SPEC_RE, "spec id"), require(args.task, TASK_RE, "task id")
    root = main_checkout()
    known = spec_text(root, spec) + "\n" + git_show(root, MAIN, STACK_PRD)
    worktree = resolve_worktree(root, spec, task, args.worktree)
    base = git(worktree, "merge-base", MAIN, "HEAD").strip()
    ref = verify(worktree, args.since) if args.since else base
    live = args.live or bool(args.since) or args.role == "reviewer"
    diff = select_diff(worktree, ref, base, live=live)
    findings = (
        migration_findings(diff)
        + dependency_findings(diff, known)
        + allowlist_findings(diff)
        + source_host_findings(diff)
    )
    failing, answered, new = record_findings(stops_dir(root, spec), spec, task, findings)
    accepted: frozenset[str] = squashed_docs(diff) if args.role == "implementer" else frozenset()
    violations = role_violations(args.role, sorted(diff.changes), accepted)
    for item in failing:
        say(f"hard stop ({item['kind']}): {item['detail']} [{item['file']}:{item['line']}]")
    for item in violations:
        say(f"role violation ({item['rule']}): {item['path']}")
    emit(
        {
            "spec": spec,
            "task": task,
            "role": args.role,
            "base": base,
            "since": args.since and ref,
            "live": diff.live,
            "hard_stops": failing,
            "role_violations": violations,
            "squashed_docs": sorted(accepted),
            "answered": answered,
            "new_stops": new,
        }
    )
    return EXIT_FAILED if failing or violations else EXIT_OK


def cmd_raise(args: argparse.Namespace) -> int:
    spec, task = require(args.spec, SPEC_RE, "spec id"), require(args.task, TASK_RE, "task id")
    store = stops_dir(main_checkout(), spec)
    with locked(store):
        path = next_stop_path(store, task)
        fields = {
            "task": task,
            "kind": "agent",
            "status": "open",
            "question": args.question,
            "options": args.options or "",
            "answer": "",
        }
        text = args.question + (f"\n\nOptions: {args.options}" if args.options else "")
        write_atomic(path, render_stop(fields, stop_body(spec, task, "agent", text)))
    say(f"hard stop raised: {path}")
    emit({"file": str(path), "task": task, "kind": "agent", "status": "open"})
    return EXIT_OK


def cmd_open(args: argparse.Namespace) -> int:
    spec = require(args.spec, SPEC_RE, "spec id")
    stops = load_stops(stops_dir(main_checkout(), spec))
    emit({"open": [{"file": str(p), **f} for p, f in stops if f.get("status") == "open"]})
    return EXIT_OK


def stop_file(store: Path, given: str) -> Path:
    path = Path(given) if Path(given).is_absolute() else store / given
    path = path.resolve()
    if path.parent != store.resolve() or not STOP_NAME_RE.match(path.name) or not path.is_file():
        raise UsageError(f"not a hard-stop file of this spec: {given}")
    return path


def cmd_answer(args: argparse.Namespace) -> int:
    store = stops_dir(main_checkout(), require(args.spec, SPEC_RE, "spec id"))
    with locked(store):
        path = stop_file(store, args.file)
        fields, body = parse_stop(path)
        if fields.get("status") != "open":
            emit({"file": str(path), "refused": f"status is {fields.get('status')!r}, not 'open'"})
            return EXIT_FAILED
        fields["status"], fields["answer"] = "answered", args.answer
        write_atomic(path, render_stop(fields, body))
    emit({"file": str(path), "status": "answered", "answer": args.answer})
    return EXIT_OK


# --- entry point -----------------------------------------------------------------------------


def say(message: str) -> None:
    print(f"backlog-check: {message}", file=sys.stderr, flush=True)


def emit(payload: dict[str, Any]) -> None:
    print(json.dumps(payload), flush=True)


class Parser(argparse.ArgumentParser):
    def error(self, message: str) -> NoReturn:
        raise UsageError(message)


def parser() -> Parser:
    top = Parser(prog="backlog_check.py", description="Hard-stop and role checks on a task diff.")
    sub = top.add_subparsers(dest="command", required=True, parser_class=Parser)
    check = sub.add_parser("check", help="check a task diff")
    check.add_argument("spec")
    check.add_argument("task")
    check.add_argument("--role", required=True, choices=ROLES)
    check.add_argument("--worktree")
    check.add_argument("--since", help="diff <sha>..HEAD plus uncommitted changes instead")
    check.add_argument(
        "--live",
        action="store_true",
        help="add uncommitted changes to the diff (any role); ignored with --since, reviewer",
    )
    check.set_defaults(handler=cmd_check)
    raised = sub.add_parser("raise", help="raise a hard stop as an agent")
    raised.add_argument("spec")
    raised.add_argument("task")
    raised.add_argument("--question", required=True)
    raised.add_argument("--options")
    raised.set_defaults(handler=cmd_raise)
    opened = sub.add_parser("open", help="list open hard stops")
    opened.add_argument("spec")
    opened.set_defaults(handler=cmd_open)
    answer = sub.add_parser("answer", help="mark a hard stop answered")
    answer.add_argument("spec")
    answer.add_argument("file")
    answer.add_argument("--answer", required=True)
    answer.set_defaults(handler=cmd_answer)
    return top


def main(argv: list[str]) -> int:
    try:
        args = parser().parse_args(argv)
        return int(args.handler(args))
    except UsageError as error:
        say(str(error))
        emit({"error": str(error)})
        return EXIT_USAGE


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
