# 06: DEGIRO Transactions parser

**Spec:** docs/specs/05-broker-csv-import.md (Grill Decisions override the body)
**Plan:** docs/plans/05-broker-csv-import/plan.md ("Shared contract for tickets 02–09" and "Samples and hard stops" are binding)

**What to build:** the `degiro-transactions` adapter behind the `BrokerStatementParser` port, registered with the format detector. It reads buys and sells with each trade's fees, handling:

- partial fills (one order ID, several rows);
- the format's date, decimal and thousands separators;
- product, ISIN, reference exchange (mapped to Market Data's exchange identifiers) and trade currency.

Parsing is strict (S7): unknown columns, bad numbers, unknown row kinds and missing required fields are row errors, with line number and reason. Amounts go straight from text to decimal Money. The shared DEGIRO number and date parsing lives in one place for ticket 07 to reuse.

**Blocked by:** 01, 02

**Status:** open

- [ ] First step: if `backend/tests/portfolio/fixtures/broker_exports/degiro/transactions/` holds no anonymised sample, raise a hard stop (`python3 scripts/backlog_check.py raise 05 06 --question "..."`, wording in the plan) and stop. The question asks the owner to run `backend/tools/anonymise_export.py --format degiro-transactions` on their export and hand over the checked output. Never read `private/`; a path the owner gives under `private/` is refused
- [ ] The sample is committed in that folder and passes the fake-identifier check
- [ ] `detect` claims the sample and refuses the other formats and synthetic garbage
- [ ] Seam (a) tests on the sample: parsed rows and row errors equal values typed by hand from the sample, never copied from parser output
- [ ] Edge cases, in small synthetic files built on the sample's header: empty file, header only, bad decimal, unknown row kind, missing required field, the separators the format uses, partial fills, identical rows on the same day (fingerprint ordinal)
- [ ] Fingerprints follow Grill Decision 6 and are stable across two parses of the same file
- [ ] The accepted header and columns are documented on the manual's import page (doc-writer)
