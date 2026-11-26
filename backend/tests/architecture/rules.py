"""AST-based architecture rules (spec 00b). Each rule takes a package root and returns violations.

`root` is the directory of the top-level package (`src/app`): modules are its subdirectories that
have an `application` folder; `shared_kernel` sits beside them. Real-tree tests and
planted-violation guard tests call the same functions with different roots.
"""

from __future__ import annotations

import ast
import re
from collections.abc import Iterator
from pathlib import Path
from typing import cast

FORBIDDEN_DOMAIN_IMPORTS = (
    "fastapi",
    "starlette",
    "sqlalchemy",
    "pydantic",
    "pydantic_settings",
    "httpx",
    "requests",
    "yfinance",
    "alembic",
    "structlog",
)

KERNEL_FILES = frozenset(
    {
        "__init__.py",
        "clock.py",
        "currency.py",
        "date_range.py",
        "errors.py",
        "isin.py",
        "money.py",
        "rounding.py",
        "symbol_id.py",
    }
)
# ADR 0003: Money, Currency, ISIN, SymbolId, DateRange, Clock + the errors they raise.
KERNEL_EXPORTS = frozenset(
    {
        "Money",
        "Currency",
        "ISIN",
        "SymbolId",
        "DateRange",
        "Clock",
        "DomainError",
        "CurrencyMismatchError",
        "InvalidValueError",
    }
)

CLOCK_RANDOM_CALLS = (
    "datetime.now",
    "datetime.utcnow",
    "date.today",
    "time.time",
    "uuid.uuid4",
    "uuid.uuid7",
    # numpy's global or self-seeded generators; a `numpy.random.Generator` is passed in instead.
    "random.default_rng",
    "random.seed",
)
CLOCK_RANDOM_NAMES = frozenset({"uuid4", "uuid7", "utcnow", "default_rng"})
RANDOM_MODULES = frozenset({"random", "secrets"})


def modules(root: Path) -> list[Path]:
    return sorted(p for p in root.iterdir() if (p / "application").is_dir())


def _py(directory: Path) -> Iterator[Path]:
    if directory.is_dir():
        yield from sorted(directory.rglob("*.py"))


def _parse(path: Path) -> ast.Module:
    return ast.parse(path.read_text(), filename=str(path))


def _where(root: Path, path: Path, node: ast.AST) -> str:
    return f"{path.relative_to(root.parent)}:{getattr(node, 'lineno', 0)}"


def domain_scope(root: Path) -> list[Path]:
    """Files that must stay pure: every module's domain plus the shared kernel."""
    files = [f for m in modules(root) for f in _py(m / "domain")]
    return [*files, *_py(root / "shared_kernel")]


def imported_names(tree: ast.Module) -> Iterator[tuple[str, ast.AST]]:
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                yield alias.name, node
        elif isinstance(node, ast.ImportFrom) and node.module and node.level == 0:
            yield node.module, node


def _dotted(node: ast.expr) -> str:
    if isinstance(node, ast.Name):
        return node.id
    if isinstance(node, ast.Attribute):
        return f"{_dotted(node.value)}.{node.attr}"
    return ""


def _is_under(name: str, prefix: str) -> bool:
    return name == prefix or name.startswith(prefix + ".")


def check_pure_domain_imports(root: Path) -> list[str]:
    """Domain and shared kernel import no framework, I/O library or `app.platform`; the kernel
    imports no module either."""
    package = root.name
    mods = [m.name for m in modules(root)]
    found: list[str] = []
    for path in domain_scope(root):
        in_kernel = "shared_kernel" in path.relative_to(root).parts[:1]
        banned = [*FORBIDDEN_DOMAIN_IMPORTS, f"{package}.platform"]
        if in_kernel:
            banned += [f"{package}.{m}" for m in mods]
        for name, node in imported_names(_parse(path)):
            hit = next((b for b in banned if _is_under(name, b)), None)
            if hit:
                found.append(f"{_where(root, path, node)} imports {name} (forbidden: {hit})")
    return found


def check_yfinance_only_in_marketdata_adapters(root: Path) -> list[str]:
    """`yfinance` is the Yahoo adapter's library: only `marketdata/adapters` may import it."""
    allowed = root / "marketdata" / "adapters"
    found: list[str] = []
    for path in _py(root):
        if allowed in path.parents:
            continue
        for name, node in imported_names(_parse(path)):
            if _is_under(name, "yfinance"):
                found.append(
                    f"{_where(root, path, node)} imports {name} (only marketdata adapters)"
                )
    return found


def _numpy_random_imports(tree: ast.Module) -> set[str]:
    """Names bound by `from numpy.random import ...` (calling one is global randomness)."""
    return {
        alias.asname or alias.name
        for node in ast.walk(tree)
        if isinstance(node, ast.ImportFrom) and node.module == "numpy.random" and node.level == 0
        for alias in node.names
    }


def _call_violation(node: ast.Call, imported_random: frozenset[str] = frozenset()) -> str | None:
    name = _dotted(node.func)
    if name in imported_random:
        return name
    if ".random." in name:  # np.random.normal(...), numpy.random.seed(...): the global state
        return name
    if any(name == c or name.endswith("." + c) for c in CLOCK_RANDOM_CALLS):
        return name
    if name in CLOCK_RANDOM_NAMES:
        return name
    if name.split(".")[0] in RANDOM_MODULES:
        return name
    return None


def check_no_clock_or_randomness(root: Path) -> list[str]:
    """No system clock, `random`, `secrets` or uuid generation in domain and shared kernel."""
    found: list[str] = []
    for path in domain_scope(root):
        tree = _parse(path)
        for name, node in imported_names(tree):
            if name.split(".")[0] in RANDOM_MODULES:
                found.append(f"{_where(root, path, node)} imports {name}")
        imported_random = frozenset(_numpy_random_imports(tree))
        for node in ast.walk(tree):
            if isinstance(node, ast.Call) and (bad := _call_violation(node, imported_random)):
                found.append(f"{_where(root, path, node)} calls {bad}()")
    return found


def _exported(tree: ast.Module) -> set[str]:
    for node in tree.body:
        if isinstance(node, ast.Assign) and any(
            isinstance(t, ast.Name) and t.id == "__all__" for t in node.targets
        ):
            value: object = ast.literal_eval(node.value)
            if isinstance(value, (list, tuple)):
                return {str(e) for e in cast("list[object] | tuple[object, ...]", value)}
    return set()


def check_shared_kernel_allowlist(root: Path) -> list[str]:
    """Kernel files and its `__all__` are exactly the ADR 0003 set."""
    kernel = root / "shared_kernel"
    files = {p.name for p in kernel.glob("*.py")}
    found = [f"unexpected kernel file {n}" for n in sorted(files - KERNEL_FILES)]
    found += [f"missing kernel file {n}" for n in sorted(KERNEL_FILES - files)]
    init = kernel / "__init__.py"
    exported: set[str] = _exported(_parse(init)) if init.exists() else set()
    found += [f"unexpected kernel export {n}" for n in sorted(exported - KERNEL_EXPORTS)]
    found += [f"missing kernel export {n}" for n in sorted(KERNEL_EXPORTS - exported)]
    subdirs = [p.name for p in kernel.iterdir() if p.is_dir() and p.name != "__pycache__"]
    return found + [f"unexpected kernel subpackage {n}" for n in subdirs]


def _annotations(tree: ast.Module) -> Iterator[tuple[ast.expr, str]]:
    """Every annotation with the name of the enclosing function ('' outside functions)."""

    def visit(node: ast.AST, func: str) -> Iterator[tuple[ast.expr, str]]:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            func = node.name
            args = node.args
            every = [*args.posonlyargs, *args.args, *args.kwonlyargs, args.vararg, args.kwarg]
            for a in every:
                if a is not None and a.annotation is not None:
                    yield a.annotation, func
            if node.returns is not None:
                yield node.returns, func
        elif isinstance(node, ast.AnnAssign):
            yield node.annotation, func
        for child in ast.iter_child_nodes(node):
            yield from visit(child, func)

    yield from visit(tree, "")


def check_no_float_in_money_types(root: Path) -> list[str]:
    """No `float` annotation in the shared kernel except in `from_model_float` (ADR 0004)."""
    found: list[str] = []
    for path in _py(root / "shared_kernel"):
        for ann, func in _annotations(_parse(path)):
            names = {n.id for n in ast.walk(ann) if isinstance(n, ast.Name)}
            consts = {c.value for c in ast.walk(ann) if isinstance(c, ast.Constant)}
            if ("float" in names or "float" in consts) and func != "from_model_float":
                found.append(f"{_where(root, path, ann)} float annotation in {func or 'class'}")
    return found


def _str_value(node: ast.expr | None) -> str | None:
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        return node.value
    return None


def _schema_kwargs(tree: ast.Module) -> Iterator[tuple[str, ast.AST]]:
    for node in ast.walk(tree):
        if isinstance(node, ast.keyword) and node.arg == "schema":
            if (value := _str_value(node.value)) is not None:
                yield value, node.value
        elif isinstance(node, ast.Dict):
            for k, v in zip(node.keys, node.values, strict=True):
                is_schema_key = isinstance(k, ast.Constant) and k.value == "schema"
                if is_schema_key and (value := _str_value(v)) is not None:
                    yield value, v


def _docstrings(tree: ast.Module) -> set[int]:
    ids: set[int] = set()
    for node in ast.walk(tree):
        if isinstance(node, (ast.Module, ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            first = node.body[0] if node.body else None
            if isinstance(first, ast.Expr) and isinstance(first.value, ast.Constant):
                ids.add(id(first.value))
    return ids


def _foreign_key_targets(tree: ast.Module) -> Iterator[tuple[str, ast.AST]]:
    for node in ast.walk(tree):
        if (
            isinstance(node, ast.Call)
            and _dotted(node.func).split(".")[-1] == "ForeignKey"
            and node.args
            and isinstance(node.args[0], ast.Constant)
        ):
            yield str(node.args[0].value), node


def _check_schema_file(root: Path, path: Path, own: str, others: list[str]) -> list[str]:
    tree = _parse(path)
    found = [
        f"{_where(root, path, n)} schema {s!r} is not own schema {own!r}"
        for s, n in _schema_kwargs(tree)
        if s != own
    ]
    for target, node in _foreign_key_targets(tree):
        if target.split(".")[0] in others:
            found.append(f"{_where(root, path, node)} ForeignKey to other schema: {target}")
    skip = _docstrings(tree)
    qualified = re.compile(rf'(?<![\w.])"?({"|".join(others)})"?\."?\w') if others else None
    for node in ast.walk(tree):
        if not (qualified and isinstance(node, ast.Constant) and isinstance(node.value, str)):
            continue
        if id(node) not in skip and (m := qualified.search(node.value)):
            found.append(f"{_where(root, path, node)} references schema {m.group(1)!r}")
    return found


def check_no_cross_schema_references(root: Path) -> list[str]:
    """Each module's models and migrations touch only its own schema (own name = schema)."""
    names = [m.name for m in modules(root)]
    found: list[str] = []
    for m in modules(root):
        others = [n for n in names if n != m.name]
        for path in [*_py(m / "adapters" / "outbound"), *_py(m / "migrations")]:
            found += _check_schema_file(root, path, m.name, others)
        db = m / "adapters" / "outbound" / "database.py"
        if db.exists() and f'SCHEMA = "{m.name}"' not in db.read_text():
            found.append(f"{db.relative_to(root.parent)} SCHEMA must be {m.name!r}")
    return found


def check_cqrs_lite(root: Path) -> list[str]:
    """Query-side code (`application/queries`) imports no repository."""
    found: list[str] = []
    for m in modules(root):
        for path in _py(m / "application" / "queries"):
            for name, node in imported_names(_parse(path)):
                if "repositor" in name.lower():
                    found.append(f"{_where(root, path, node)} query side imports {name}")
    return found


def _is_dataclass_deco(deco: ast.expr) -> tuple[bool, bool]:
    """(is a dataclass decorator, frozen=True)."""
    call = deco if isinstance(deco, ast.Call) else None
    target = call.func if call else deco
    if _dotted(target).split(".")[-1] != "dataclass":
        return False, False
    frozen = bool(call) and any(
        k.arg == "frozen" and isinstance(k.value, ast.Constant) and k.value.value is True
        for k in (call.keywords if call else [])
    )
    return True, frozen


def _public_self_assignments(cls: ast.ClassDef) -> Iterator[ast.AST]:
    for fn in cls.body:
        if not isinstance(fn, (ast.FunctionDef, ast.AsyncFunctionDef)):
            continue
        if fn.name in {"__init__", "__post_init__"}:
            continue
        for node in ast.walk(fn):
            targets = node.targets if isinstance(node, ast.Assign) else []
            if isinstance(node, (ast.AugAssign, ast.AnnAssign)):
                targets = [node.target]
            for t in targets:
                if (
                    isinstance(t, ast.Attribute)
                    and isinstance(t.value, ast.Name)
                    and t.value.id == "self"
                    and not t.attr.startswith("_")
                ):
                    yield node


def _class_violations(cls: ast.ClassDef) -> Iterator[tuple[ast.AST, str]]:
    for deco in cls.decorator_list:
        is_dc, frozen = _is_dataclass_deco(deco)
        if is_dc and not frozen:
            yield cls, f"dataclass {cls.name} is not frozen=True"
    for node in cls.body:
        is_fn = isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
        if is_fn and any(_dotted(d).endswith(".setter") for d in node.decorator_list):
            yield node, f"{cls.name}.{node.name} is a property setter"
    for node in _public_self_assignments(cls):
        yield node, f"{cls.name} assigns a public attribute outside __init__"


def check_no_public_setters(root: Path) -> list[str]:
    """Domain classes are immutable from outside: no `@x.setter`, dataclasses are `frozen=True`,
    and methods other than `__init__`/`__post_init__` never assign public `self.<attr>`.
    Heuristic only; state changes go through named behaviour methods (underscore attributes)."""
    found: list[str] = []
    for path in domain_scope(root):
        for cls in (n for n in ast.walk(_parse(path)) if isinstance(n, ast.ClassDef)):
            found += [f"{_where(root, path, n)} {msg}" for n, msg in _class_violations(cls)]
    return found
