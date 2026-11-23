# 07: DEGIRO Account statement parser

**Spec:** docs/specs/05-broker-csv-import.md (Grill Decisions override the body)
**Plan:** docs/plans/05-broker-csv-import/plan.md ("Shared contract for tickets 02–09" and "Samples and hard stops" are binding)

**What to build:** the `degiro-account` adapter behind the `BrokerStatementParser` port, registered with the format detector. It reads:

- fees not tied to a trade: account-level fees without a product, and product fees with an ISIN;
- dividends, amount-only at the gross amount.

It lists as ignored rows, with reasons, deposits, withdrawals, cash sweeps, FX conversions, interest, trade-linked rows (an order ID is present) and withholding tax (Grill Decisions 4, 5 and 13). It reuses ticket 06's DEGIRO number and date parsing. Parsing is strict (S7): a row kind the parser doesn't know is a row error.

**Blocked by:** 06

**Status:** open

- [ ] First step: if `backend/tests/portfolio/fixtures/broker_exports/degiro/account/` holds no anonymised sample, raise a hard stop (`python3 scripts/backlog_check.py raise 05 07 --question "..."`, wording in the plan) and stop. The question asks the owner to run `backend/tools/anonymise_export.py --format degiro-account` on their export and hand over the checked output. Never read `private/`
- [ ] The sample is committed in that folder and passes the fake-identifier check
- [ ] `detect` claims the sample and refuses the DEGIRO Transactions and IBKR samples
- [ ] Seam (a) tests on the sample: parsed rows, ignored rows and row errors equal values typed by hand from the sample
- [ ] Edge cases in synthetic files: empty file, header only, bad decimal, unknown row kind, fee row without a product, withholding-tax row ignored, trade-linked fee row ignored
- [ ] Fingerprints follow Grill Decision 6 (DEGIRO rule) and are stable across two parses
- [ ] The accepted header, columns and ignored row kinds are documented on the manual's import page (doc-writer)
