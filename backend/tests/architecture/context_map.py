"""Context-map edge rule (spec 13, decision 20): the mermaid edges of `docs/context-map.md` must
equal the real cross-module event subscriptions.

An edge is a (publisher module, event, subscriber module) triple. Self edges are left out on
both sides. The map side reads the `flowchart` block; the code side reads every `subscribe` and
`subscribe_many` call under `root` by AST (subscriber: the module whose file makes the call;
publisher: the module that defines the event class (domain or application), found by class
name, so a re-export through an `application.api` still resolves to the defining module). The shared
`EventDeadLettered` stands for the edge from every publishing module (one whose migrations call
`create_event_tables`) to its subscriber.
"""

from __future__ import annotations

import ast
import re
from pathlib import Path

from tests.architecture import rules

type Edge = tuple[str, str, str]

DEAD_LETTER = "EventDeadLettered"

ABBREVIATIONS = {
    "Edited": "TransactionEdited",
    "Deleted": "TransactionDeleted",
    "Imported": "TransactionsImported",
}
"""Short names the diagram uses after the first event of a label, to their full event names."""

_FENCE = re.compile(r"```mermaid\n(.*?)```", re.DOTALL)
_EDGE = re.compile(r'^\s*(\w+)\s+(-\.|--)\s*"([^"]*)"\s*(?:\.->|-->)\s*(\w+)\s*$')
_ARROW = re.compile(r"-->|\.->|==>|---|-\.-")
_PARENS = re.compile(r"\([^)]*\)")


def _label_events(label: str, expand: dict[str, str]) -> list[str]:
    names = [part.strip() for part in _PARENS.sub("", label).split("/")]
    return [expand.get(n, n) for n in names if n]


def map_edges(map_path: Path, expand: dict[str, str]) -> tuple[set[Edge], list[str]]:
    """The (publisher, event, subscriber) triples drawn in the first mermaid block, and a problem
    for every arrow line in an edge syntax this rule does not read."""
    match = _FENCE.search(map_path.read_text())
    assert match, f"{map_path}: no mermaid block"
    edges: set[Edge] = set()
    problems: list[str] = []
    for line in match.group(1).splitlines():
        m = _EDGE.match(line)
        if not m:
            if _ARROW.search(line):
                problems.append(f"{map_path.name}: unrecognised edge syntax: {line.strip()}")
            continue
        publisher, arrow, label, subscriber = m.groups()
        events = [DEAD_LETTER] if arrow == "-." else _label_events(label, expand)
        edges.update((publisher, event, subscriber) for event in events)
    return {e for e in edges if e[0] != e[2]}, problems


def _imports(tree: ast.Module, package: str) -> dict[str, str]:
    """Local name -> original name, for names imported from inside `package`."""
    found: dict[str, str] = {}
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom) and node.module:
            parts = node.module.split(".")
            if parts[0] == package and len(parts) > 1:
                for alias in node.names:
                    found[alias.asname or alias.name] = alias.name
    return found


def _definitions(root: Path) -> dict[str, list[str]]:
    """Class name -> modules whose domain or published interface defines a class of that name."""
    found: dict[str, list[str]] = {}
    for module in rules.modules(root):
        for path in [*rules._py(module / "domain"), *rules._py(module / "application")]:  # pyright: ignore[reportPrivateUsage]
            for node in ast.walk(rules._parse(path)):  # pyright: ignore[reportPrivateUsage]
                if isinstance(node, ast.ClassDef) and module.name not in found.get(node.name, []):
                    found.setdefault(node.name, []).append(module.name)
    return found


def _loop_values(tree: ast.Module, name: str) -> list[str]:
    """Names a loop variable takes, for `for ..., name, ... in ((A, ..), (B, ..))` (also in
    comprehensions)."""
    values: list[str] = []
    for node in ast.walk(tree):
        if isinstance(node, (ast.comprehension, ast.For)) and isinstance(node.target, ast.Tuple):
            names = [e.id for e in node.target.elts if isinstance(e, ast.Name)]
            if name in names and isinstance(node.iter, ast.Tuple):
                index = names.index(name)
                for row in node.iter.elts:
                    if isinstance(row, ast.Tuple) and isinstance(row.elts[index], ast.Name):
                        values.append(row.elts[index].id)  # pyright: ignore[reportAttributeAccessIssue,reportUnknownMemberType,reportUnknownArgumentType]
    return values


def _is_subscribe(node: ast.Call) -> bool:
    names = ("subscribe", "subscribe_many")
    func = node.func
    return (isinstance(func, ast.Name) and func.id in names) or (
        isinstance(func, ast.Attribute) and func.attr in names
    )


def _event_names(tree: ast.Module, arg: ast.expr, imported: dict[str, str]) -> list[str] | None:
    """Original event names, or None when any of them cannot be read."""
    if not isinstance(arg, ast.Name):
        return None
    locals_ = [arg.id] if arg.id in imported else _loop_values(tree, arg.id)
    if not locals_ or any(n not in imported for n in locals_):
        return None
    return [imported[n] for n in locals_]


def _publishing_modules(root: Path) -> list[str]:
    return [
        m.name
        for m in rules.modules(root)
        if any("create_event_tables(" in p.read_text() for p in rules._py(m / "migrations"))  # pyright: ignore[reportPrivateUsage]
    ]


def _publisher(
    name: str, defined: dict[str, list[str]], where: str, problems: list[str]
) -> str | None:
    owners = defined.get(name, [])
    if len(owners) == 1:
        return owners[0]
    kind = "no definition" if not owners else f"more than one definition ({', '.join(owners)})"
    problems.append(f"{where}: event {name} has {kind} in any module")
    return None


def code_edges(root: Path) -> tuple[set[Edge], list[str]]:
    """The triples the real subscriptions make, and a problem for every call it cannot read."""
    edges: set[Edge] = set()
    problems: list[str] = []
    publishers = _publishing_modules(root)
    defined = _definitions(root)
    for module in rules.modules(root):
        for path in rules._py(module):  # pyright: ignore[reportPrivateUsage]
            tree = rules._parse(path)  # pyright: ignore[reportPrivateUsage]
            imported = _imports(tree, root.name)
            for call in (n for n in ast.walk(tree) if isinstance(n, ast.Call) and _is_subscribe(n)):
                where = rules._where(root, path, call)  # pyright: ignore[reportPrivateUsage]
                names = _event_names(tree, call.args[0], imported) if call.args else None
                if names is None:
                    problems.append(f"{where}: cannot tell which event this subscription is for")
                    continue
                for name in names:
                    if name == DEAD_LETTER:
                        edges.update((p, name, module.name) for p in publishers)
                    elif (publisher := _publisher(name, defined, where, problems)) is not None:
                        edges.add((publisher, name, module.name))
    return {e for e in edges if e[0] != e[2]}, problems


def _show(edge: Edge) -> str:
    return f"{edge[0]} --{edge[1]}--> {edge[2]}"


def check_context_map_edges(root: Path, map_path: Path, expand: dict[str, str]) -> list[str]:
    drawn, map_problems = map_edges(map_path, expand)
    real, problems = code_edges(root)
    return [
        *map_problems,
        *problems,
        *(f"{_show(e)}: subscribed in code, not in the map" for e in sorted(real - drawn)),
        *(f"{_show(e)}: in the map, no subscription in code" for e in sorted(drawn - real)),
    ]
