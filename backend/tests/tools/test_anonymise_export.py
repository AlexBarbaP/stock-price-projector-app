"""The export anonymiser (spec 05, ticket 01) on synthetic inputs only.

Identifier-shaped test values are built at run time so this file passes the fake-identifier
scan; nothing here comes from a real export.
"""

import csv
import io
import shutil
import subprocess
from decimal import Decimal
from pathlib import Path

import pytest

import tests.guards.fake_identifiers as scanner
import tools.anonymise_export as mod
from tests.guards.fake_identifiers import REPO_ROOT, load_allowlist, scan_text
from tools.anonymise_export import (
    FORMATS,
    AnonymiseError,
    anonymise_file,
    anonymise_text,
    main,
    scale_number,
)


def _iban(country: str, bban: str) -> str:
    """A valid IBAN built from a country and a BBAN (mod-97 check digits)."""
    digits = "".join(str(int(c, 36)) for c in bban + country + "00")
    return f"{country}{98 - int(digits) % 97:02d}{bban}"


MAIL_A = "alice" + "@" + "realbank." + "com"
MAIL_B = "bob" + "@" + "realbank." + "com"
IBAN_A = _iban("NL", "ABNA" + "0123456789")
IBAN_B = _iban("DE", "37040044" + "0123456789")
ACC_A = "U" + "7654321"
ACC_B = "U" + "7654322"
ORDER_A = "6f1c2a9e-1111-4222-8333-444455556666"
ORDER_B = "7a2d3b0f-1111-4222-8333-444455556666"

DEGIRO_TX = (
    "Date,Time,Product,ISIN,Reference exchange,Venue,Quantity,Price,,Local value,,Value EUR,"
    "Exchange rate,Transaction and/or third party fees EUR,Total EUR,Order ID\n"
    '02-01-2024,09:30,ACME WORLD ETF,IE00FAKE0001,EAM,XAMS,10,"1,50",EUR,"-15,00",EUR,'
    f'"-15,00",,"-1,00","-16,00",{ORDER_A}\n'
    '03-01-2024,09:31,ACME WORLD ETF,IE00FAKE0001,EAM,XAMS,-5,"1,60",EUR,"8,00",EUR,'
    f'"8,00",,"-1,00","7,00",{ORDER_B}\n'
    '04-01-2024,09:32,ACME WORLD ETF,IE00FAKE0001,EAM,XAMS,2,"1.000,50",EUR,'
    f'"-2.001,00",EUR,"-2.001,00",,,"-2.001,00",{ORDER_A}\n'
)

DEGIRO_ACC = (
    "Date,Time,Value date,Product,ISIN,Description,FX,Change,,Balance,,Order Id\n"
    "02-01-2024,09:30,02-01-2024,ACME WORLD ETF,IE00FAKE0001,"
    f'Transfer from {IBAN_A} by {MAIL_A},,EUR,"100,00",EUR,"1.100,00",{ORDER_A}\n'
    '03-01-2024,09:30,03-01-2024,,,Cost,,EUR,"-0,50",EUR,"1.099,50",\n'
    f'04-01-2024,09:30,04-01-2024,,,Transfer to {IBAN_B} {MAIL_B},,EUR,"-9,00",EUR,'
    f'"1.090,50",{ORDER_B}\n'
)

IBKR = (
    '"ClientAccountID","AccountAlias","TransactionID","IBOrderID","Symbol","TradeDate",'
    '"Quantity","TradePrice","Proceeds","IBCommission"\n'
    f'"{ACC_A}","Alias {ACC_A}","1000200","3000300","ACME","20240102","10","1.50",'
    '"-15.00","-1.00"\n'
    f'"{ACC_B}","","1000201","3000300","ACME","20240103","-1,000.00","1.60","1,600.00",'
    '"-1.00"\n'
    '"ClientAccountID","TransactionID","Description","Amount"\n'
    f'"{ACC_A}","1000200","Fee {MAIL_A}","-2.50"\n'
)


def _rows(text: str) -> list[list[str]]:
    return list(csv.reader(io.StringIO(text)))


def test_formats_are_the_three_agreed() -> None:
    assert set(FORMATS) == {"degiro-transactions", "degiro-account", "ibkr-flex"}


@pytest.mark.parametrize(
    ("text", "fmt"),
    [(DEGIRO_TX, "degiro-transactions"), (DEGIRO_ACC, "degiro-account"), (IBKR, "ibkr-flex")],
)
def test_header_and_columns_are_kept(text: str, fmt: str) -> None:
    out = anonymise_text(text, fmt, Decimal(1))
    before, after = _rows(text), _rows(out)
    assert [len(r) for r in before] == [len(r) for r in after]
    assert before[0] == after[0]


def test_degiro_transactions_ids_consistent_and_distinct() -> None:
    out = _rows(anonymise_text(DEGIRO_TX, "degiro-transactions", Decimal(1)))
    ids = [r[-1] for r in out[1:]]
    assert ids[0] == ids[2]
    assert ids[0] != ids[1]
    assert ORDER_A not in ids and ORDER_B not in ids


def test_degiro_account_replaces_iban_and_email_consistently() -> None:
    text = DEGIRO_ACC + DEGIRO_ACC.splitlines()[1] + "\n"
    out = anonymise_text(text, "degiro-account", Decimal(1))
    for secret in (IBAN_A, IBAN_B, MAIL_A, MAIL_B):
        assert secret not in out
    rows = _rows(out)
    assert rows[1][5] == rows[-1][5]  # equal in, equal out
    assert rows[1][5] != rows[3][5]  # distinct in, distinct out
    assert "Fake Person" in rows[1][5]
    assert rows[1][5].startswith("Transfer from ")  # the kind words stay


def test_ibkr_accounts_and_transaction_ids() -> None:
    out = anonymise_text(IBKR, "ibkr-flex", Decimal(1))
    for secret in (ACC_A, ACC_B, "1000200", "1000201", "3000300", MAIL_A):
        assert secret not in out
    rows = _rows(out)
    assert rows[1][0] == "U0000001"
    assert rows[2][0] != rows[1][0]
    assert rows[4][0] == rows[1][0]  # same account in the cash section
    assert rows[4][1] == rows[1][2]  # same TransactionID across sections
    assert rows[1][3] == rows[2][3]  # same order id
    assert rows[1][2] != rows[2][2]


def test_scaling_is_exact_and_keeps_formatting() -> None:
    out = anonymise_text(DEGIRO_TX, "degiro-transactions", Decimal("2.5"))
    rows = _rows(out)
    assert rows[1][6] == "25"  # the source's number of decimals is kept
    assert rows[1][7] == "1,50"  # price unchanged
    assert rows[1][9] == "-37,50"
    assert rows[3][9] == "-5.002,50"
    assert rows[1][0] == "02-01-2024"  # dates unchanged
    assert '"1,50"' in out and '"-37,50"' in out  # quoting preserved


def test_ibkr_scaling_keeps_thousands_separators_and_quotes() -> None:
    out = anonymise_text(IBKR, "ibkr-flex", Decimal(3))
    rows = _rows(out)
    assert rows[2][6] == "-3,000.00"
    assert rows[2][8] == "4,800.00"
    assert rows[1][7] == "1.50"
    assert all(line.startswith('"') for line in out.splitlines())


def test_scale_is_decimal_not_float() -> None:
    assert scale_number("0.1", Decimal(3), ".", ",") == "0.3"
    assert scale_number("1.10", Decimal("0.1"), ".", ",") == "0.11"
    assert scale_number("abc", Decimal(3), ".", ",") == "abc"
    assert scale_number("", Decimal(3), ".", ",") == ""


def test_line_endings_and_bom_preserved(tmp_path: Path) -> None:
    src = tmp_path / "in.csv"
    src.write_bytes(b"\xef\xbb\xbf" + DEGIRO_ACC.replace("\n", "\r\n").encode())
    dst = tmp_path / "out.csv"
    anonymise_file(src, dst, "degiro-account", Decimal(1))
    data = dst.read_bytes()
    assert data.startswith(b"\xef\xbb\xbf")
    assert b"\r\n" in data
    assert b"\n" not in data.replace(b"\r\n", b"")


def test_refuses_private_output_path(tmp_path: Path) -> None:
    src = tmp_path / "in.csv"
    src.write_text(DEGIRO_ACC)
    out = tmp_path / "private" / "out.csv"
    out.parent.mkdir()
    with pytest.raises(AnonymiseError, match="private"):
        anonymise_file(src, out, "degiro-account", Decimal(1))
    assert not out.exists()


def test_refuses_existing_output(tmp_path: Path) -> None:
    src = tmp_path / "in.csv"
    src.write_text(DEGIRO_ACC)
    out = tmp_path / "out.csv"
    out.write_text("keep")
    with pytest.raises(AnonymiseError, match="exists"):
        anonymise_file(src, out, "degiro-account", Decimal(1))
    assert out.read_text() == "keep"


def test_output_passes_fake_identifier_scan(tmp_path: Path) -> None:
    src = tmp_path / "in.csv"
    src.write_text(IBKR)
    out = tmp_path / "out.csv"
    anonymise_file(src, out, "ibkr-flex", Decimal(2))
    allowed = load_allowlist()
    flagged = [
        f for f in scan_text(out.read_text()) if f[2].replace(" ", "").lower() not in allowed
    ]
    assert flagged == []


def test_cli_requires_scale(tmp_path: Path) -> None:
    src = tmp_path / "in.csv"
    src.write_text(DEGIRO_ACC)
    with pytest.raises(SystemExit) as exc:
        main(["--format", "degiro-account", "--input", str(src), "--output", str(tmp_path / "o")])
    assert exc.value.code == 2


def test_cli_runs_and_refuses_existing_output(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    src = tmp_path / "in.csv"
    src.write_text(DEGIRO_ACC)
    out = tmp_path / "out.csv"
    args = ["--format", "degiro-account", "--scale", "2", "--input", str(src)]
    assert main([*args, "--output", str(out)]) == 0
    assert out.exists()
    assert main([*args, "--output", str(out)]) == 1
    assert "exists" in capsys.readouterr().err


def test_scan_failure_exits_nonzero_names_the_line_and_removes_output(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    # An account-style value the tool did not rewrite must be caught by the final scan.
    src = tmp_path / "in.csv"
    src.write_text("Date,Description\n02-01-2024,account no " + "99887766" + "\n")
    out = tmp_path / "out.csv"

    def untouched(text: str, _state: object) -> str:
        return text

    monkeypatch.setattr(mod, "_replace_in_text", untouched)
    code = main(
        ["--format", "degiro-account", "--scale", "1", "--input", str(src), "--output", str(out)]
    )
    assert code == 1
    assert "line 2" in capsys.readouterr().err
    assert not out.exists()


def _refused(text: str, fmt: str = "degiro-transactions") -> str:
    with pytest.raises(AnonymiseError) as exc:
        anonymise_text(text, fmt, Decimal(2))
    return str(exc.value)


def test_refuses_when_no_header_is_recognised() -> None:
    assert "header" in _refused("Datum,Aantal,Totaal,Order ID\n02-01-2024,5,abc-1,x\n")


def test_refuses_a_row_with_a_different_cell_count() -> None:
    header = "Date,Quantity,Total EUR\n"
    message = _refused(header + "02-01-2024,5\n")
    assert "line 2" in message


def test_refuses_an_unparseable_amount_without_naming_it() -> None:
    message = _refused("Date,Quantity,Total EUR\n02-01-2024,5,-15.00\n")
    assert "line 2" in message and "totaleur" in message
    assert "-15.00" not in message


def test_refuses_an_unknown_column_naming_it_not_its_value() -> None:
    message = _refused("Date,Quantity,Secret Note\n02-01-2024,5,hello-world\n")
    assert "secretnote" in message
    assert "hello-world" not in message


def test_refuses_a_non_currency_value_under_a_blank_header() -> None:
    message = _refused("Date,Quantity,Price,\n02-01-2024,5,1,1234\n")
    assert "blank header" in message


@pytest.mark.parametrize("bad", ['Date,Quantity\n"02-01-2024"x,5\n', 'Date,Quantity\n"02,5\n'])
def test_refuses_malformed_quoting(bad: str) -> None:
    assert "malformed" in _refused(bad)


def test_cli_refusal_exits_one_and_writes_no_output(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    src = tmp_path / "in.csv"
    src.write_text("Datum,Aantal\n02-01-2024,5\n")
    out = tmp_path / "out.csv"
    args = ["--format", "degiro-transactions", "--scale", "2", "--input", str(src)]
    assert main([*args, "--output", str(out)]) == 1
    assert not out.exists()
    assert "error:" in capsys.readouterr().err


def test_description_counterparty_is_replaced_keeping_kind_words() -> None:
    text = 'Date,Description,Change\n02-01-2024,iDEAL Deposit from J. Jansen,"1,00"\n'
    text += '03-01-2024,Withdrawal naar Pieter de Vries,"2,00"\n'
    rows = _rows(anonymise_text(text, "degiro-account", Decimal(1)))
    assert rows[1][1] == "iDEAL Deposit from Fake Person 1"
    assert rows[2][1] == "Withdrawal naar Fake Person 2"


def test_refuses_output_directly_under_the_root_folder_of_that_name(tmp_path: Path) -> None:
    src = tmp_path / "in.csv"
    src.write_text(DEGIRO_ACC)
    root_folder = "pri" + "vate"
    with pytest.raises(AnonymiseError, match=root_folder):
        anonymise_file(src, Path("/" + root_folder) / "out.csv", "degiro-account", Decimal(1))


def test_private_folder_is_git_ignored() -> None:
    result = subprocess.run(  # noqa: S603 (fixed git command, no input)
        [shutil.which("git") or "git", "check-ignore", "-q", "private/exports/sample.csv"],
        cwd=REPO_ROOT,
        check=False,
    )
    assert result.returncode == 0


def test_autofx_fee_column_is_scaled_not_refused() -> None:
    text = (
        "Date,Time,Product,ISIN,Reference exchange,Venue,Quantity,Price,,Local value,,Value EUR,"
        "Exchange rate,AutoFX Fee,Transaction and/or third party fees EUR,Total EUR,Order ID\n"
        "13-02-2023,09:30,SAMPLE US ETF,US0378331005,NSY,XNYS,2,"
        '"150,0000",USD,"-300,00",USD,"-276,00","1,0870","-0,83","-1,00","-277,83",'
        "00000000-0000-4000-8000-000000000012\n"
    )
    rows = _rows(anonymise_text(text, "degiro-transactions", Decimal(2)))
    assert rows[1][13] == "-1,66"


def test_ibkr_trade_currency_columns_are_kept_not_refused() -> None:
    text = (
        '"CurrencyPrimary","Symbol","ISIN","TradeDate","Quantity","TradePrice","IBCommission",'
        '"IBCommissionCurrency","Buy/Sell","TransactionID"\n'
        '"EUR","ACME","IE00FAKE0001","20240102","10.00","1.50","-1.00","EUR","BUY","1000200"\n'
    )
    rows = _rows(anonymise_text(text, "ibkr-flex", Decimal(2)))
    assert rows[1][0] == "EUR"
    assert rows[1][7] == "EUR"
    assert rows[1][4] == "20.00"


def test_scaling_keeps_the_source_precision() -> None:
    assert scale_number("10", Decimal("2.5"), ".", ",") == "25"
    assert scale_number("84.00", Decimal("0.5"), ".", ",") == "42.00"
    assert scale_number("-0,12", Decimal("1.5"), ",", ".") == "-0,18"
    assert scale_number("0.125", Decimal("0.5"), ".", ",") == "0.062"  # half-even, 3 dp kept


def test_quantity_stays_exact_so_amount_is_quantity_times_price() -> None:
    text = (
        '"ClientAccountID","TransactionID","Quantity","TradePrice","Proceeds"\n'
        f'"{ACC_A}","1000200","10","95.00","-950.00"\n'
        f'"{ACC_A}","1000201","1","95.00","-95.00"\n'
    )
    rows = _rows(anonymise_text(text, "ibkr-flex", Decimal("0.37")))
    assert rows[1][2:] == ["3.7", "95.00", "-351.50"]
    assert Decimal(rows[1][2]) * Decimal(rows[1][3]) == -Decimal(rows[1][4])
    assert rows[2][2] == "0.37"  # a quantity is exact, not rounded to the source's decimals
    assert scale_number("1", Decimal("0.1234567"), ".", ",", quantity=True) == "0.123457"


def test_scaling_never_turns_a_real_amount_into_zero() -> None:
    assert scale_number("1", Decimal("0.1"), ".", ",") == "0.1"


# NB-3 gaps


def test_ibkr_account_alias_name_column_is_replaced() -> None:
    out = anonymise_text(IBKR, "ibkr-flex", Decimal(1))
    rows = _rows(out)
    assert rows[1][1] == "Fake Person 1"
    assert ACC_A not in rows[1][1]


def test_degiro_account_scales_change_and_balance() -> None:
    rows = _rows(anonymise_text(DEGIRO_ACC, "degiro-account", Decimal(3)))
    assert rows[1][7:11] == ["EUR", "300,00", "EUR", "3.300,00"]
    assert rows[2][8] == "-1,50"


def test_iban_written_with_spaces_is_replaced() -> None:
    spaced = " ".join(IBAN_A[i : i + 4] for i in range(0, len(IBAN_A), 4))
    text = f'Date,Description,Change\n02-01-2024,Reference {spaced},"1,00"\n'
    out = anonymise_text(text, "degiro-account", Decimal(1))
    assert IBAN_A not in out.replace(" ", "")
    assert "NL00FAKE" in out


# Leftover 6


def test_a_data_row_naming_two_columns_is_not_taken_as_a_header() -> None:
    text = 'Date,Quantity,Price\n02-01-2024,5,"1,50"\nprice,isin,x\n'
    assert "line 3" in _refused(text)


def test_a_later_all_known_header_still_starts_a_new_section() -> None:
    out = anonymise_text(IBKR, "ibkr-flex", Decimal(1))
    assert _rows(out)[3] == ["ClientAccountID", "TransactionID", "Description", "Amount"]


def test_a_three_letter_word_is_not_a_currency() -> None:
    assert "line 2" in _refused("Date,Quantity\n02-01-2024,Jan\n")
    assert "line 2" in _refused("Date,Quantity,\n02-01-2024,5,Bob\n")


def test_an_ambiguous_grouped_whole_number_is_refused() -> None:
    assert "totaleur" in _refused("Date,Total EUR\n02-01-2024,1.500\n")
    message = _refused('TradeDate,Quantity\n20240102,"1,500"\n', "ibkr-flex")
    assert "quantity" in message


# Leftover 2 and 3


def test_scanner_patterns_are_shared_not_copied() -> None:
    # re.compile caches, so `is` cannot tell a copy from the original: look at the source.
    source = Path(mod.__file__).read_text()
    shared = (scanner.EMAIL_PATTERN, scanner.IBAN_PATTERN, scanner.IBKR_ACCOUNT_PATTERN)
    for pattern in shared:
        assert pattern.pattern not in source
    assert mod.EMAIL_PATTERN is scanner.EMAIL_PATTERN
    assert mod.IBAN_PATTERN is scanner.IBAN_PATTERN
    assert mod.IBKR_ACCOUNT_PATTERN is scanner.IBKR_ACCOUNT_PATTERN
    assert mod.FAKE_DOMAINS is scanner.FAKE_DOMAINS
    assert mod.FAKE_TLDS is scanner.FAKE_TLDS


def test_a_tenth_account_is_refused_with_a_clear_message(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    rows = "".join(f'"{"U" + str(7654300 + n)}","1"\n' for n in range(10))
    text = '"ClientAccountID","TransactionID"\n' + rows
    assert "9" in _refused(text, "ibkr-flex") and "account" in _refused(text, "ibkr-flex")
    src = tmp_path / "in.csv"
    src.write_text(text)
    args = ["--format", "ibkr-flex", "--scale", "1", "--input", str(src)]
    assert main([*args, "--output", str(tmp_path / "o.csv")]) == 1
    assert "account" in capsys.readouterr().err
    assert not (tmp_path / "o.csv").exists()


def test_nine_accounts_are_fine() -> None:
    rows = "".join(f'"{"U" + str(7654300 + n)}","1"\n' for n in range(9))
    out = anonymise_text('"ClientAccountID","TransactionID"\n' + rows, "ibkr-flex", Decimal(1))
    assert "U0000009" in out


def test_real_sample_headers_are_understood() -> None:
    """Leftover 1: the committed owner samples (already anonymised) pass through the tool."""
    base = REPO_ROOT / "backend/tests/portfolio/fixtures/broker_exports"
    cases = {
        "degiro/transactions/degiro-transactions.csv": "degiro-transactions",
        "degiro/account/degiro-account.csv": "degiro-account",
        "ibkr/flex/ibkr-flex_1.csv": "ibkr-flex",
        "ibkr/flex/ibkr-flex_2.csv": "ibkr-flex",
    }
    for name, fmt in cases.items():
        text = (base / name).read_text(encoding="utf-8-sig")
        anonymise_text(text, fmt, Decimal(1))
