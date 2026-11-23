# 01: Export anonymiser the owner runs on real exports

**Spec:** docs/specs/05-broker-csv-import.md (Grill Decisions override the body)
**Plan:** docs/plans/05-broker-csv-import/plan.md

**What to build:** `backend/tools/anonymise_export.py`, run as `cd backend && uv run python -m tools.anonymise_export --format degiro-transactions|degiro-account|ibkr-flex --scale <decimal> --input <path> --output <path>`.

- It keeps the header and every column.
- It replaces account numbers, order and transaction IDs, names, descriptions with personal details, IBANs and e-mails with fake values, consistently: equal in → equal out, distinct in → distinct out.
- It multiplies quantities and money amounts by `--scale`, in decimal; prices stay unchanged (Grill Decisions 2 and 3).

It is a tool for the owner and is never imported by `src/app`. No agent runs it on real data or reads `private/`.

**Blocked by:** —

**Status:** open

- [ ] Input and output paths are arguments only. The tool names no fixed folder, and refuses an output path with a `private` path component or an output file that already exists
- [ ] Replacement values come from `backend/tests/guards/fake_identifiers.allow` or are obviously fake (`example.com` e-mails, `U0000001`-style IBKR accounts, sequential fake order and transaction IDs). The same input value maps to the same fake value within one run
- [ ] `--scale` is required and parsed as `Decimal`. It is applied to the quantity and amount columns of each format, never through float. Prices and dates are unchanged, and the input's number formatting (decimal and thousands separators, quoting) is preserved
- [ ] After writing, the tool runs the fake-identifier scan (`backend/tests/guards/fake_identifiers.py`) on the output. If anything is flagged, it exits non-zero and names the line
- [ ] Tests in `backend/tests/tools/test_anonymise_export.py` on synthetic inputs per format: IDs replaced consistently, columns and header kept, scaling exact, a `private` output path refused. Account-number-like test inputs are built at runtime or taken from the allowlist, so the test files themselves pass the fake-identifier check
- [ ] A test asserts that `private/` is git-ignored (W23)
- [ ] The manual gains a short "Preparing broker samples" page: how to export each format and run the tool, and what to check before handing the files over (doc-writer)
