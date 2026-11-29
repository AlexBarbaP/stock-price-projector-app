# Preparing broker samples

The broker import parsers (spec 05, tickets 06 to 08) are tested against anonymised copies of your real exports. You run a small tool on each real export, check the result by eye, and hand over only the anonymised file. Agents never read the git-ignored exports folder and never run this tool on real data.

## Commands

Keep your real exports in the git-ignored exports folder (`private/exports/`). Run from the repository root, one command per format. Replace `<scale>` with a decimal such as `0.37`, and write the output to a new file outside the `private` folder, for example in your temp folder.

```
cd backend && uv run python -m tools.anonymise_export --format degiro-transactions --scale <scale> --input <real-transactions>.csv --output <new-file>.csv
cd backend && uv run python -m tools.anonymise_export --format degiro-account --scale <scale> --input <real-account>.csv --output <new-file>.csv
cd backend && uv run python -m tools.anonymise_export --format ibkr-flex --scale <scale> --input <real-flex>.csv --output <new-file>.csv
```

The paths are relative to `backend/` after the `cd`, so use absolute paths or `../`.

- `degiro-transactions`: the DEGIRO Transactions export (buys and sells with their fees).
- `degiro-account`: the DEGIRO Account statement (fees not tied to a trade, dividends).
- `ibkr-flex`: the IBKR Flex Query CSV (Trades and Cash Transactions sections). The IBKR Activity statement is not supported.

## Rules

- The output must be a new file. The tool refuses to overwrite one.
- The output path must not have a `private` folder anywhere in it. The input may sit there; the output may not.
- `--scale` is required. Any positive decimal works (`0.37`, `2`, `0.015`); pick one that hides your real holdings.

## What changes

Each run numbers its fake IDs from the start. Two files anonymised separately (for example two yearly IBKR Flex runs) therefore reuse the same TransactionIDs, and must not both be imported into one database: the second would be flagged as duplicates.

Replaced with fake values, the same real value always giving the same fake one and different real values giving different ones, within one run:

- account numbers (IBKR `U0000001` style), order and transaction IDs (sequential fake numbers);
- names (`Fake Person 1`, ...);
- e-mails (`user1@example.com`) and IBANs (`NL00FAKE...`), wherever they appear in a value;
- in descriptions, the words after `from`, `to`, `by` (and Dutch `van`, `naar`, `door`, `aan`), which are treated as a counterparty name. Product names after from/to are replaced too, so "Dividend from ACME" becomes "Dividend from Fake Person 1". That is fine for sample data.

Multiplied by `--scale`: quantities and money amounts (quantity, value, fees, the DEGIRO AutoFX fee, change, balance, proceeds, commission, net cash and similar). The maths is decimal, never float. Number formatting is kept: decimal and thousands separators, quoting, line endings and any byte order mark.

- A money amount keeps the source's number of decimals, rounded half-even. If a nonzero amount would round to zero, it keeps its exact product instead, so a real amount never turns into 0.
- A quantity stays exact (rounded half-even to 6 decimals only if the product is longer), so amount = quantity x price still holds.

Left alone: the header, every column, dates and times, prices, exchange rates, ISINs, symbols, currencies. Because prices stay and amounts scale with quantities, amount = quantity x price still holds.

## When it refuses

The tool fails closed: if it is unsure about anything, it writes nothing and exits with an error. It refuses on:

- an existing output file, or an output path inside a `private` folder;
- a column it does not know for the format;
- a value in a quantity or amount column that is not a number in the format. A grouped whole number such as `1.500` or `1,500` is refused as ambiguous (it could be 1500 or 1.5); write it without the grouping or with decimals;
- a currency cell that is not an ISO 4217 code;
- more than 9 distinct IBKR account numbers in one run (a tenth refuses; only 9 fake accounts are on the fake-identifier list). Split the export;
- a later header row that holds anything other than known column names (the first header needs only two known names; a repeated one must be made of known names only);
- a row whose cell count differs from the header, malformed quoting, or a row before any recognised header.

The error names the line and the column (for example `line 12: column 'foo' is not understood ...`) but never the value. After writing, the tool also runs the fake-identifier scan on the output. If it still finds an e-mail, IBAN or account number (the scan flags U, DU, F and I account shapes), it deletes the output, names the line and the kind, and exits 1.

## When a real column is not listed

The column maps were confirmed against the owner's real samples, but a column that appears in a future export still refuses. To extend them, edit the `FORMATS` table in `backend/tools/anonymise_export.py` and add the header name to the right set of that format. Names are compared in lower case with spaces and punctuation removed (`Value EUR` becomes `valueeur`).

- `scale_columns`: quantities and money amounts (multiplied).
- `id_columns`, `account_columns`, `name_columns`: values replaced with fakes.
- `description_columns`: free text with a possible counterparty.
- `safe_columns`: dates, prices, rates, symbols and currencies (IBKR `CurrencyPrimary` and `IBCommissionCurrency` among them); kept as they are (only e-mails, IBANs and account numbers in them are replaced).

Never put a column that holds money in `safe_columns`. Run the command again with a new output name.

## Check by eye before handing over

Open the output and read it before sharing.

- Read the free-text columns by eye even though the maps were confirmed: the tool cannot know every name or reference.
- A description without a from/to/by keyword is kept as it is (after the e-mail and IBAN pass), so it can still carry a name or a reference. Read every description.
- Product names after from/to are replaced, but a name written elsewhere in a description is not.
- Check that no amount still looks like a real holding, and that no account number, name or address is left.

## Where the checked files go

Hand over only the checked output, for the matching parser task:

- `backend/tests/portfolio/fixtures/broker_exports/degiro/transactions/` (ticket 06)
- `backend/tests/portfolio/fixtures/broker_exports/degiro/account/` (ticket 07)
- `backend/tests/portfolio/fixtures/broker_exports/ibkr/flex/` (ticket 08)

A parser task with no sample in its folder raises a hard stop asking you for it.
