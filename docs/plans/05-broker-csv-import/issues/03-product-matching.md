# 03: Match products to Symbols and remember the choices

**Spec:** docs/specs/05-broker-csv-import.md (Grill Decisions override the body)
**Plan:** docs/plans/05-broker-csv-import/plan.md ("Shared contract for tickets 02–09" is binding)

**What to build:** product matching in the import (Grill Decisions 11 and 12):

- the `SymbolLookup` port and its adapter over Market Data's published interface;
- the product mapping store;
- match states (`matched`, `ambiguous`, `missing`, `non-eur`) with candidates in the preview;
- `PUT /imports/{id}/products/{product_key}`.

**Blocked by:** 02

**Status:** open

- [ ] A product is matched automatically when a remembered mapping exists (source + ISIN + broker exchange code), or when exactly one tracked Symbol has the ISIN and the mapped exchange. Otherwise it is `ambiguous` (several candidates) or `missing` (none), with the tracked Symbols for that ISIN as candidates
- [ ] A product whose trade currency isn't EUR is `non-eur` and blocks confirm, with the reason. Setting a match on it is refused
- [ ] Setting a match validates the SymbolId through Market Data (tracked, EUR, same ISIN) and saves the product mapping at once. A later import reuses it
- [ ] `can_confirm` is false, with a reason for each unmatched or non-EUR product
- [ ] Symbol lookup is one batched call per import (an IN-list over the ISINs). If Market Data's published interface has no batch lookup by ISIN, add `find_symbols_by_isins` there (application API only, one query)
- [ ] Additive migration for the product mapping table in the `portfolio` schema
- [ ] Seam (b) tests: single, ambiguous, missing, non-EUR, remembered mapping reused, wrong-ISIN choice refused
- [ ] Seam (c) API tests, including the N+1 detector on an import with more than three products, and 401 without a session
- [ ] `make codegen` run and committed
- [ ] Glossary: Product, Product mapping. Manual updated (doc-writer)
