# 09: Each anonymised sample imported end to end with hand-typed totals

**Spec:** docs/specs/05-broker-csv-import.md (Grill Decisions override the body)
**Plan:** docs/plans/05-broker-csv-import/plan.md

**What to build:** API tests that take each committed sample through the real parsers and the whole backend (upload → match → confirm), and check holdings against totals typed by hand from the sample. Make small production changes only if the tests expose a gap.

**Blocked by:** 04, 06, 07, 08

**Status:** open

- [ ] Per sample: after confirm, the shares, fees paid and dividends received per Symbol from `GET /holdings` equal hand-typed totals in the test, computed from the sample by hand and not from parser output
- [ ] The DEGIRO Transactions and Account statement samples imported one after the other give the combined totals, with no fee counted twice
- [ ] Importing the same sample twice adds nothing. An overlapping cut of a sample (synthetic, derived from it) adds only the new rows
- [ ] Each written transaction carries the right source
- [ ] The N+1 detector passes on the largest sample
