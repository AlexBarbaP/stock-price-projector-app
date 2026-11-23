# 08: IBKR Flex Query CSV parser

**Spec:** docs/specs/05-broker-csv-import.md (Grill Decisions override the body)
**Plan:** docs/plans/05-broker-csv-import/plan.md ("Shared contract for tickets 02–09" and "Samples and hard stops" are binding)

**What to build:** the `ibkr-flex` adapter behind the `BrokerStatementParser` port, registered with the format detector. It reads:

- the Trades section: buys and sells, with IBCommission as fees, TransactionID as the fingerprint, ListingExchange mapped to Market Data's exchange identifiers, and the currency;
- the Cash Transactions section: dividends (gross, amount-only) and other fees.

Deposits, withdrawals, interest and withholding tax are ignored rows, with reasons. Repeated section headers are handled. Parsing is strict (S7). Amounts go straight from text to decimal Money.

**Blocked by:** 01, 02

**Status:** open

- [ ] First step: if `backend/tests/portfolio/fixtures/broker_exports/ibkr/flex/` holds no anonymised sample, raise a hard stop (`python3 scripts/backlog_check.py raise 05 08 --question "..."`, wording in the plan) and stop. The question asks the owner to run `backend/tools/anonymise_export.py --format ibkr-flex` on their Flex Query export and hand over the checked output. Never read `private/`
- [ ] The sample is committed in that folder and passes the fake-identifier check (IBKR account IDs anonymised)
- [ ] `detect` claims the sample and refuses the DEGIRO samples and an IBKR Activity statement header
- [ ] Seam (a) tests on the sample: parsed rows, ignored rows and row errors equal values typed by hand from the sample
- [ ] Edge cases in synthetic files: empty file, header only, bad decimal, unknown row kind, missing required column, a duplicate TransactionID within the file (row error), a non-EUR trade (parsed; blocked later at matching)
- [ ] Fingerprints are source + TransactionID (Grill Decision 6)
- [ ] The Flex Query fields the owner must select, and the accepted columns, are documented on the manual's import page (doc-writer)
