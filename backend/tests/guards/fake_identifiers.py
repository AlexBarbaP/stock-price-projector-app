"""Fake-identifier scanner (spec 00b, W23): fixtures, seeds and recorded responses hold fake data.

Flags e-mail addresses, IBANs and broker account numbers that are not on the committed
allowlist (`fake_identifiers.allow`, one value per line, `#` starts a comment).

Heuristics, deliberately conservative:
- E-mail: `local@domain.tld`. Domains `example.com/.org/.net` and the reserved TLDs
  `.test`, `.invalid`, `.example`, `.localhost` pass by rule.
- IBAN: two letters, two digits, 11-30 alphanumerics (spaces between groups allowed), and the
  ISO 13616 mod-97 check must hold, so random-looking tokens are not flagged.
- Broker account: a labelled number (`account`, optionally followed by `no`/`number`/`nr`/`id`,
  then 6+ digits, not part of a longer token) or an IBKR-style id (`U` + 7 or 8 digits).
"""

import re
from collections.abc import Iterable, Iterator
from dataclasses import dataclass
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[3]
ALLOWLIST_PATH = Path(__file__).with_name("fake_identifiers.allow")

# Where fixtures, seeds and recorded responses live (globs relative to the repo root).
INCLUDE_GLOBS = (
    "backend/tests/**/*",
    "backend/src/**/seed.py",
    "backend/src/**/seed/**/*",
    "backend/**/fixtures/**/*",
    "backend/**/recorded_responses/**/*",
    "backend/**/cassettes/**/*",
    "frontend/src/test/**/*",
    "frontend/src/**/*.test.*",
    "frontend/src/**/__mocks__/**/*",
    "frontend/**/fixtures/**/*",
    "frontend/e2e/**/*",
    ".env.example",
)
# Path fragments never scanned. `tests/guards` holds this scanner, its allowlist and the
# planted values of its own tests; docs/prd may mention formats.
EXCLUDE_PARTS = (
    "node_modules",
    ".venv",
    "dist",
    "__pycache__",
    "generated",
    "docs/prd",
    "backend/tests/guards",
    ".worktrees",  # task worktrees (spec 00d) are scanned in their own checkout
)
EXCLUDE_NAMES = ("uv.lock", "pnpm-lock.yaml", "package-lock.json", "openapi.json")
MAX_BYTES = 1_000_000

EMAIL_PATTERN = re.compile(r"[A-Za-z0-9._%+-]+@([A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)*\.([A-Za-z]{2,}))")
IBAN_PATTERN = re.compile(r"\b[A-Z]{2}\d{2}(?: ?[A-Z0-9]{4}){2,7}(?: ?[A-Z0-9]{1,3})?\b")
_LABELLED_ACCOUNT = re.compile(
    r"account[ _-]?(?:no|number|nr|id)?\W{1,3}(\d{6,})(?![\w-])", re.IGNORECASE
)
IBKR_ACCOUNT_PATTERN = re.compile(r"\b(?:DU|[UFI])\d{7,8}\b")
"""An IBKR account number: live U, paper DU, advisor F and I (as the IBKR parser masks them)."""

FAKE_DOMAINS = {"example.com", "example.org", "example.net"}
FAKE_TLDS = {"test", "invalid", "example", "localhost"}


@dataclass(frozen=True)
class Finding:
    path: Path
    line: int
    kind: str
    value: str

    def __str__(self) -> str:
        return f"{self.path}:{self.line}: {self.kind} {self.value!r} is not on the fake list"


def iban_is_valid(candidate: str) -> bool:
    iban = candidate.replace(" ", "").upper()
    if not 15 <= len(iban) <= 34 or not iban.isalnum():
        return False
    rearranged = iban[4:] + iban[:4]
    return int("".join(str(int(c, 36)) for c in rearranged)) % 97 == 1


def load_allowlist(path: Path = ALLOWLIST_PATH) -> set[str]:
    values: set[str] = set()
    for raw in path.read_text().splitlines():
        value = raw.split("#", 1)[0].strip()
        if value:
            values.add(_canonical(value))
    return values


def _canonical(value: str) -> str:
    return value.replace(" ", "").lower()


def scan_text(text: str) -> Iterator[tuple[int, str, str]]:
    """Yield (line, kind, value) for every identifier-shaped value, before the allowlist."""
    for number, line in enumerate(text.splitlines(), start=1):
        for m in EMAIL_PATTERN.finditer(line):
            domain, tld = m.group(1).lower(), m.group(2).lower()
            if domain not in FAKE_DOMAINS and tld not in FAKE_TLDS:
                yield number, "e-mail", m.group(0)
        for m in IBAN_PATTERN.finditer(line):
            if iban_is_valid(m.group(0)):
                yield number, "IBAN", m.group(0)
        for m in _LABELLED_ACCOUNT.finditer(line):
            yield number, "broker account", m.group(1)
        for m in IBKR_ACCOUNT_PATTERN.finditer(line):
            yield number, "broker account", m.group(0)


def _included_files(root: Path, globs: Iterable[str]) -> list[Path]:
    files: set[Path] = set()
    for pattern in globs:
        files.update(p for p in root.glob(pattern) if p.is_file())
    return sorted(p for p in files if not _excluded(p, root))


def _excluded(path: Path, root: Path) -> bool:
    rel = path.relative_to(root).as_posix()
    if path.name in EXCLUDE_NAMES:
        return True
    return any(
        part in rel.split("/") or (("/" in part) and rel.startswith(part)) for part in EXCLUDE_PARTS
    )


def scan_tree(
    root: Path = REPO_ROOT,
    allow: set[str] | None = None,
    globs: Iterable[str] = INCLUDE_GLOBS,
) -> list[Finding]:
    allowed = load_allowlist() if allow is None else allow
    findings: list[Finding] = []
    for path in _included_files(root, globs):
        if path.stat().st_size > MAX_BYTES:
            continue
        try:
            text = path.read_text()
        except UnicodeDecodeError:
            continue
        for line, kind, value in scan_text(text):
            if _canonical(value) not in allowed:
                findings.append(Finding(path.relative_to(root), line, kind, value))
    return findings
