"""Guard tests for the fake-identifier scanner (spec 00b, W23, W25)."""

from pathlib import Path

from tests.guards.fake_identifiers import (
    INCLUDE_GLOBS,
    REPO_ROOT,
    _included_files,  # pyright: ignore[reportPrivateUsage]
    iban_is_valid,
    load_allowlist,
    scan_tree,
)

# Planted values: not on the allowlist. The IBAN is a mod-97-valid, unpublished-looking one.
PLANTED_EMAIL = "jan.devries@gmail.com"
PLANTED_IBAN = "NL02ABNA0123456789"
PLANTED_ACCOUNT = "account number: 40012345"
GLOB = ("fixtures/**/*",)


def _write(root: Path, name: str, text: str) -> None:
    f = root / "fixtures" / name
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(text)


def test_planted_email_iban_and_broker_account_fail_naming_file_and_line(tmp_path: Path):
    _write(tmp_path, "a.csv", f"name,email\nx,{PLANTED_EMAIL}\n")
    _write(tmp_path, "b.json", f'{{\n"iban": "{PLANTED_IBAN}"}}')
    _write(tmp_path, "c.txt", f"ok\nok\n{PLANTED_ACCOUNT}\nU1234567\n")
    found = scan_tree(tmp_path, allow=set(), globs=GLOB)
    described = {(str(f.path), f.line, f.kind) for f in found}
    assert ("fixtures/a.csv", 2, "e-mail") in described
    assert ("fixtures/b.json", 2, "IBAN") in described
    assert ("fixtures/c.txt", 3, "broker account") in described
    assert ("fixtures/c.txt", 4, "broker account") in described
    assert "fixtures/a.csv:2" in str(found[0])


def test_paper_and_advisor_ibkr_accounts_are_flagged(tmp_path: Path):
    _write(tmp_path, "d.csv", "DU1234567\nF12345678\nI1234567\nU1234567\nX1234567,FDU1234567\n")

    found = scan_tree(tmp_path, allow=set(), globs=GLOB)

    assert [(f.line, f.value) for f in found] == [
        (1, "DU1234567"),
        (2, "F12345678"),
        (3, "I1234567"),
        (4, "U1234567"),
    ]


def test_allowlisted_values_and_reserved_domains_pass(tmp_path: Path):
    _write(
        tmp_path,
        "ok.txt",
        "a@example.com b@example.org c@x.test d@x.invalid\n"
        f"{PLANTED_EMAIL} {PLANTED_IBAN} 40012345\n",
    )
    allow = {v.lower() for v in (PLANTED_EMAIL, PLANTED_IBAN, "40012345")}
    assert scan_tree(tmp_path, allow=allow, globs=GLOB) == []


def test_iban_check_rejects_lookalikes_and_accepts_the_published_example():
    assert iban_is_valid("NL91 ABNA 0417 1643 00")
    assert not iban_is_valid("NL91ABNA0417164301")
    assert not iban_is_valid("AB12CDEFGHIJKLMNOP")


def test_excluded_paths_are_not_scanned(tmp_path: Path):
    _write(tmp_path, "node_modules/x.txt", PLANTED_EMAIL)
    _write(tmp_path, "uv.lock", PLANTED_EMAIL)
    assert scan_tree(tmp_path, allow=set(), globs=GLOB) == []


def test_real_tree_holds_only_fake_identifiers():
    assert load_allowlist()
    assert _included_files(REPO_ROOT, INCLUDE_GLOBS), "scan covered no files"
    findings = scan_tree()
    assert not findings, "\n".join(str(f) for f in findings)
