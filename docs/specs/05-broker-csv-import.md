---
id: "05"
title: Broker CSV import
depends_on: ["04", "D06"]
prd_refs: [F11, F10, F33, S7, Q4, W23, A8, A12]
modules: [portfolio, marketdata]
---
# 05 — Broker CSV import

> Draft synthesised from the PRDs. Not grilled yet (W2). Status and readiness live in docs/BACKLOG.md.

## Problem Statement

The owner's transaction history is split between DEGIRO and Interactive Brokers. Typing four years of buys, fees and dividends by hand is slow and error-prone, and one wrong row makes holdings, gains and the Box 3 base wrong. The owner needs to bring each broker's export into the wallet safely: see what will be imported, resolve which listing each product is, never import the same row twice, and never end up with half an import.

## Solution

An Import screen takes a CSV export from DEGIRO or Interactive Brokers and walks through five steps: **upload → preview → match → skip duplicates → confirm**.

- The app detects which supported format the file is in. An unrecognised format fails the whole import cleanly, with the reason.
- The preview lists every parsed row as a transaction (type, date, product, quantity, price, amount, fees) and every unreadable row with its reason. If any row is unreadable, the import can't be confirmed (S7).
- Each product is matched to a symbol by ISIN + exchange. When the match is ambiguous or missing, the app asks the owner to choose an existing symbol or add the listing through the symbol search from spec 03.
- Rows already imported earlier are flagged as duplicates and skipped.
- On confirm, all new transactions are written in one transaction, with source "DEGIRO import" or "IBKR import" (F10). Holdings update the same way they do for manual entries (spec 04).

## User Stories

1. As the owner, I want to upload a DEGIRO CSV export, so that my DEGIRO history enters the wallet without typing it.
2. As the owner, I want to upload an Interactive Brokers CSV export, so that my IBKR history enters the wallet too.
3. As the owner, I want the app to detect which broker format a file is in, so that I don't have to say so and can't pick the wrong parser.
4. As the owner, I want a file in an unrecognised format to be rejected as a whole, with a clear reason, so that a changed broker format never produces wrong data.
5. As the owner, I want to see a preview of every row the file will create before anything is saved, so that I can check it against what the broker shows.
6. As the owner, I want each previewed row to show type (buy, sell, fee, dividend), date, product, quantity, price, amount and fees, so that I can spot mistakes.
7. As the owner, I want every row that can't be read listed with its line number and the reason, so that I know what is wrong with the file.
8. As the owner, I want the import blocked while any row is unreadable, so that nothing is ever half-imported.
9. As the owner, I want products matched to symbols automatically by ISIN + exchange, so that most rows need no action.
10. As the owner, I want to be asked to choose when a product matches several symbols, so that each transaction lands on the right listing.
11. As the owner, I want to be asked when a product matches no symbol, and to add the right listing from the symbol search without leaving the import, so that I can finish in one go.
12. As the owner, I want a non-EUR product to be refused with the reason, so that the wallet stays EUR-only (F6).
13. As the owner, I want my product-to-symbol choices remembered for later imports, so that I answer each question only once.
14. As the owner, I want rows imported in an earlier import to be detected and skipped, so that importing an overlapping export never doubles my holdings.
15. As the owner, I want the preview to show how many rows are new, duplicate and unreadable, so that I know what confirm will do.
16. As the owner, I want confirm to write all new rows in one step or none at all, so that a failure never leaves the wallet in between.
17. As the owner, I want each imported transaction to carry its source (DEGIRO import or IBKR import), so that I can tell where a row came from.
18. As the owner, I want holdings, cost, gains and the other wallet figures to update right after confirm, so that I see the result straight away.
19. As the owner, I want to cancel an import at any step without anything being saved, so that I can fix the file and start again.
20. As the owner, I want fees and dividends in the export imported as their own transaction types, so that fees paid and dividends received are complete (F13).
21. As the owner, I want an imported transaction to be editable and deletable like a manual one (F12), so that I can fix a single wrong row.
22. As the owner, I want my real export files kept out of the repository, so that my account numbers and amounts never leak (W23).
23. As the owner, I want the parsers tested against anonymised copies of the real formats, so that a broken parser fails the build, not my data.
24. As the owner, I want an import that holds a value shaped like a real IBAN, broker account number or e-mail address in test data to fail the build, so that real data can't slip into fixtures (Q4).
25. As the owner, I want the uploaded file discarded after the import ends, so that raw exports don't pile up in the app.

## Implementation Decisions

- **Module.** All import logic lives in `portfolio`. Symbol lookup goes only through the published `marketdata` application interface (A6); the import never reads the Market Data schema.
- **Inbound adapter.** HTTP upload endpoint. Input size and shape checked at the adapter (A12).
- **Outbound adapters: one parser per broker format** (DEGIRO, IBKR) behind a `BrokerStatementParser` port. Each parser turns a file into a list of parsed rows or row errors, and nothing else. A format detector picks the parser; no match fails the import with "unrecognised format". Parsing is strict (S7): unknown columns, bad numbers, unknown transaction kinds and missing required fields are row errors. Amounts are parsed straight to decimal Money, never through floats (A10).
- **Import session.** An `Import` aggregate holds the parsed rows, row errors, product matches and duplicate flags between preview and confirm. It enforces: no confirm while row errors exist, while a product is unmatched, or while a product is non-EUR. Stored in the `portfolio` schema so a preview survives a page reload; it expires after a set time.
- **Product matching.** A product mapping (broker product identifier, ISIN, exchange → SymbolId) is stored in `portfolio` and reused by later imports. Missing listings are added through the symbol search from spec 03.
- **Duplicate detection.** Each imported row gets a deterministic fingerprint from the broker's own row fields (source, broker transaction ID where the format has one, otherwise date + product + type + quantity + amount). Fingerprints are stored with the transaction. Rows whose fingerprint exists are skipped.
- **Confirm.** One database transaction writes every new transaction through the same Transaction commands as spec 04. Domain events are written to the outbox in the same transaction (A7), so the holdings projection and any subscribers (Taxation, spec 07) update the same way as for manual entries. One event per import (`TransactionsImported`, listing the transaction IDs) instead of one per row, to keep the outbox small. *(Open question below.)*
- **Uploaded file.** Kept only for the life of the import session, then deleted. Never logged (A14).
- **API (under `/api/v1`).** Create an import from an uploaded file (returns the preview), read an import, set a product match, confirm, cancel. Problem details for format and validation errors (A12).
- **Screen.** Import screen (F33): upload, preview table with new / duplicate / unreadable counts, match questions, confirm. Desktop only, no business logic in the UI (A11).
- **Repository.** Real exports live in a gitignored folder. Fixtures are anonymised copies of the real formats (W23).

## Testing Decisions

A good test checks what a file turns into (transactions, row errors, duplicate counts, holdings after confirm), not how the parser walks the CSV.

- **Seam 1, parser port (proposed — confirm in grill).** For each format: sample file in → parsed rows and row errors out. Integration tests per parser against anonymised samples: every valid variant in the format, an unrecognised file (the whole import fails cleanly), and edge cases (empty file, header only, bad decimal, unknown transaction kind, partial fills, fee-only rows, dividend with withholding tax, thousands and decimal separators the format uses). Expected values are typed from the sample files by hand.
- **Seam 2, import use cases with fakes (proposed — confirm in grill).** Unit tests with in-memory fakes of the parser, symbol lookup and repositories: matching (single, ambiguous, missing, non-EUR), duplicate skipping, confirm blocked by errors or unmatched products, all-or-nothing confirm.
- **Property-based.** For any valid generated import, holdings never go negative (as the architecture PRD lists), and importing the same file twice adds nothing the second time.
- **API.** The upload → preview → match → confirm flow through the whole backend with a real database, including problem details for an unrecognised format, and the session check on every endpoint (S3).
- **Fake data.** The fake-identifier check from 00b covers the sample files.
- **No e2e journey.** Import isn't one of the three critical journeys.

## Acceptance Criteria

- [ ] A DEGIRO export and an IBKR export in each agreed format import correctly. Holdings after import match the totals typed by hand from the anonymised sample.
- [ ] A file in an unrecognised format is rejected as a whole with a reason, and nothing is stored.
- [ ] A file with any unreadable row lists every such row with line number and reason, and can't be confirmed.
- [ ] Products are matched by ISIN + exchange; ambiguous and missing products ask the owner; non-EUR products are refused with the reason.
- [ ] Product choices are remembered and reused by the next import.
- [ ] Importing an overlapping export skips the rows already imported; importing the same file twice adds nothing.
- [ ] Confirm writes all new rows in one transaction, each with the right source; a failure during confirm leaves the wallet unchanged.
- [ ] Wallet figures (spec 04) reflect the import right after confirm.
- [ ] Cancelling at any step stores nothing; the uploaded file is deleted when the session ends.
- [ ] Real exports are gitignored; every fixture passes the fake-identifier check.
- [ ] Every endpoint requires a session.

## Out of Scope

- Broker API sync (functionality PRD non-goal).
- Formats other than the agreed DEGIRO and IBKR ones. A new format is a new parser in a later change.
- Manual add, edit and delete of transactions (spec 04).
- Symbol search and adding listings (spec 03; reused here).
- Currency conversion (non-goal).

## Open Questions for the Grill

1. **Which exact export formats?** DEGIRO Transactions and/or Account statement; IBKR Activity statement or Flex Query CSV. *Recommended:* DEGIRO Transactions (buys and sells) plus Account statement (fees and dividends), and IBKR Flex Query CSV, because it has stable column names and transaction IDs. Needs the owner's anonymised samples before this spec can be planned (readiness `needs-input`).
2. **Duplicate fingerprint fields** when a format has no transaction ID. *Recommended:* source + date + ISIN + type + quantity + amount, with the order of identical rows on the same day as a tiebreaker.
3. **One event per import or per row?** *Recommended:* one `TransactionsImported` event per import, with the transaction IDs.
4. **How long does an unconfirmed import session live?** *Recommended:* 24 hours, then deleted with its file.
5. **Dividend withholding tax.** Record it as a fee, or net it into the dividend amount? *Recommended:* net dividend amount, with the withheld tax stored on the dividend row for display, because Box 3 doesn't use it.
6. **Who anonymises the samples?** *Recommended:* the owner runs a small script, kept out of the repo, that replaces account numbers and personal details with values from the fake list, and commits only the output.

## Further Notes

- Data correctness here drives the success measure "no data errors after a CSV import". The hand-typed expected totals per sample file are the main guard.
- Broker formats change. One parser per format, and the whole-file rejection, keep a change from producing wrong holdings.
